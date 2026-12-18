"""v3 conformance (health check 15) + link check.

Usage: python3 -I conformance.py <project>
Exit status: 0 = no violations, 1 = violations found, 2 = not a project folder.
Importable: `run(path)` returns {kind: ["file:line: message", ...]}.

Placeholder rows shipped with the kit (every filled cell is a `[Bracketed placeholder]`)
are skipped, so a freshly set-up project checks clean.
"""
import sys, re, pathlib, collections

ISO = re.compile(r"^\d{4}-\d\d-\d\d$")
PLACEHOLDER = re.compile(r"^`?\[[^\]]*\]`?$")
REQ = {"meeting": ["type", "date", "source"], "decision": ["type", "date", "made_by", "status", "changes"], "summary": ["type", "period_end", "week", "audience", "final"]}
OQ_COLS = ["ID", "Question", "Area", "Owner", "Raised", "Status", "Asked", "Blocking", "Blocks", "Notes"]


def cells(l): return [c.strip() for c in re.split(r"(?<!\\)\|", l.strip())[1:-1]]


def placeholder_row(c):
    """True for the kit's example rows: every non-empty cell apart from an ID is a [placeholder]."""
    filled = [x for x in c if x and not re.match(r"^Q-\d+$", x)]
    return bool(filled) and all(PLACEHOLDER.match(x) or x in ("`OPEN`", "`ASKED`") for x in filled)


def fm(path):
    t = path.read_text(encoding="utf-8", errors="replace")
    if not t.startswith("---\n"): return None, t
    end = t.find("\n---\n", 4)
    if end < 0: return None, t  # unterminated frontmatter counts as none
    block = t[4:end]
    keys = dict(re.findall(r"^([a-z_]+):\s*(.*)$", block, re.M))
    keys = {k: re.sub(r"\s+#.*$", "", val).strip() for k, val in keys.items()}  # drop trailing comments
    return keys, t


def declared_audiences(P):
    plan = (P / "context/plan.md").read_text()
    m = re.search(r"\*\*Summary audiences\*\* \| ([^|]+) \|", plan)
    return dict(re.findall(r"([\w-]+):\s*(internal|client)", m.group(1))) if m else {}


def run(P):
    P = pathlib.Path(P)
    V = collections.defaultdict(list)
    def v(kind, f, line, msg): V[kind].append(f"{f}:{line}: {msg}")

    declared = declared_audiences(P)
    if not declared: v("plan", "context/plan.md", "-", "Summary audiences not declared")

    for folder, kind in (("meetings", "meeting"), ("decisions", "decision"), ("weekly-summaries", "summary")):
        for f in sorted((P / folder).glob("20*.md")):
            rel = f.relative_to(P); keys, t = fm(f)
            if keys is None: v("frontmatter", rel, 1, "no frontmatter"); continue
            for k in REQ[kind]:
                if k not in keys: v("frontmatter", rel, 1, f"missing key {k}")
            for k in ("date", "period_end"):
                if k in keys and not ISO.match(keys[k].strip('"')): v("frontmatter", rel, 1, f"{k} not ISO: {keys[k]}")
            if kind == "meeting" and keys.get("date", "").strip('"') != f.name[:10] and re.match(r"\d{4}-\d\d-\d\d", f.name):
                v("frontmatter", rel, 1, f"date {keys.get('date')} != filename")
            if kind == "summary" and keys.get("audience") not in declared: v("frontmatter", rel, 1, f"audience '{keys.get('audience')}' not declared in plan.md")
            if kind == "meeting":
                lines = t.split("\n")
                for i, l in enumerate(lines):
                    if l == "## Actions":
                        j = i + 1
                        while j < len(lines) and not lines[j].startswith("|") and not lines[j].startswith("#"): j += 1
                        if j >= len(lines) or not lines[j].startswith("|"): v("actions", rel, i + 1, "Actions heading without a table"); continue
                        h = cells(lines[j])
                        # Fixed columns first, in order; extra columns may follow (_templates/README.md).
                        if h[:4] != ["Action", "Owner", "Due", "Done"]: v("actions", rel, j + 1, f"columns {h}"); continue
                        done = h.index("Done")
                        for k in range(j + 2, len(lines)):
                            if not lines[k].startswith("|"): break
                            c = cells(lines[k])
                            if placeholder_row(c) or not any(c): continue
                            if c[2] and not ISO.match(c[2]): v("actions", rel, k + 1, f"Due '{c[2]}'")
                            val = c[done] if len(c) > done else ""
                            if not re.match(r"^(\[ \]|\[x\] \d{4}-\d\d-\d\d|\[-\])$", val): v("actions", rel, k + 1, f"Done '{val}'")
                    elif re.match(r"^#{2,3} (Action items|Follow-ups)", l): v("actions", rel, i + 1, f"non-standard heading '{l}'")

    oq = (P / "context/open-questions.md").read_text().split("\n"); sec = None; ids = collections.Counter(); hdr = None
    for i, l in enumerate(oq, 1):
        if l.startswith("## "): sec = l[3:].strip(); hdr = None; continue
        if not l.startswith("|") or set(l) <= set("|- "): continue
        c = cells(l)
        if hdr is None:
            hdr = c
            if sec == "Open" and c[:10] != OQ_COLS: v("questions", "open-questions.md", i, f"header {c}")
            continue
        if placeholder_row(c) or not any(c): continue
        if re.match(r"Q-\d+$", c[0]): ids[c[0]] += 1
        elif sec in ("Open", "Answered") or (sec or "").startswith("Never resolved"): v("questions", "open-questions.md", i, f"missing or malformed ID '{c[0]}'")
        if sec == "Open":
            d = dict(zip(hdr, c))
            if d.get("Status", "").strip("`") not in ("OPEN", "ASKED"): v("questions", "open-questions.md", i, f"Status {d.get('Status')}")
            for k in ("Raised", "Asked"):
                if d.get(k) and not ISO.match(d[k]): v("questions", "open-questions.md", i, f"{k} '{d[k]}'")
            if d.get("Blocking") not in ("Y", "N"): v("questions", "open-questions.md", i, f"Blocking '{d.get('Blocking')}'")
            if len(d.get("Question", "")) > 300: v("long cells", "open-questions.md", i, f"{d['ID']} question {len(d['Question'])} chars")
    for k, n in ids.items():
        if n > 1: v("questions", "open-questions.md", "-", f"duplicate ID {k}")

    for idx in ("meetings/meeting-log.md", "decisions/README.md"):
        t = (P / idx).read_text()
        for target in re.findall(r"\]\(([^)#]+\.md)\)", t):
            if not (P / idx).parent.joinpath(target).resolve().exists(): v("links", idx, "-", f"broken link {target}")
        if "## Index" not in t: v("headings", idx, "-", "no '## Index' heading")
    return V


def main(argv):
    if len(argv) != 2: sys.exit(__doc__)
    P = pathlib.Path(argv[1])
    if not (P / "context/plan.md").exists() or not (P / "context/open-questions.md").exists():
        print(f"{P} doesn't look like a Project Log (no context/plan.md or context/open-questions.md)", file=sys.stderr)
        return 2
    V = run(P)
    total = sum(len(x) for x in V.values())
    print(f"TOTAL violations: {total}")
    for k, items in V.items():
        print(f"\n[{k}] {len(items)}"); [print("  " + s) for s in items[:8]]
        if len(items) > 8: print(f"  … {len(items) - 8} more")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
