"""Project Log safe fixes for log-cleanup. Standard library only; run with `python3 -I`.

  python3 -I log_fix.py <project> [--dry-run] [--json]

Applies only fixes derived entirely from files already in the folder:
  status   Status block End / Reporting until / Last summary / Last meeting note
  log-row  a meeting-log Index row for each meeting note that has none
  date     year-first table date cells such as 2026-1-5 or 2026/01/05 -> 2026-01-05

It never deletes or renames a file, never edits a note's body, a decision or a summary,
and never guesses day-first vs month-first dates. Prints every change; --dry-run
changes nothing. Exit status: 0 = ran (changes or not), 2 = not a set-up Project Log.
"""
import sys, re, json, pathlib, datetime, importlib.util


def load_log_check():
    path = pathlib.Path(__file__).resolve().parents[2] / "log-health-check" / "helpers" / "log_check.py"
    spec = importlib.util.spec_from_file_location("log_check", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LC = load_log_check()
LOOSE_DATE = re.compile(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$")


def facts(P):
    """Effective plan dates, audiences, latest summary per audience, latest meeting date."""
    plan_t = LC.read(P, "context/plan.md")
    glance = {re.sub(r"\*", "", r["_cells"][0]).strip(): r for r in LC.table(plan_t, "## At a glance")}
    end = LC.to_date(LC.effective(glance.get("End", {})))
    rep_cell = LC.effective(glance.get("Reporting runs until", {}))
    rep_end = LC.to_date(rep_cell) or (end if "= End" in rep_cell else None)
    audiences = list(dict(re.findall(r"([\w-]+):\s*(internal|client)", LC.effective(glance.get("Summary audiences", {})))))
    latest = {a: None for a in audiences}
    for f in (P / "weekly-summaries").glob("20*.md"):
        keys, _ = LC.frontmatter(f)
        aud = keys.get("audience") or (audiences[0] if len(audiences) == 1 else "")
        d = LC.to_date(keys.get("period_end", "")) or LC.to_date(f.name)
        if aud in latest and d and (latest[aud] is None or d > latest[aud]):
            latest[aud] = d
    meetings = []
    for f in sorted((P / "meetings").glob("20*.md")) + sorted((P / "research/interviews").glob("*.md")):
        keys, text = LC.frontmatter(f)
        d = LC.to_date(keys.get("date", "")) or LC.to_date(f.name)
        if d:
            meetings.append((d, f, keys, text))
    return dict(end=end, rep_end=rep_end, audiences=audiences, latest=latest, meetings=sorted(meetings, key=lambda m: (m[0], m[1].name)))


def fix_status(P, F, changes, dry):
    path = P / "CLAUDE.md"
    text = path.read_text()
    lines = text.split("\n")
    idx = next((i for i, l in enumerate(lines) if "`Kit:" in l), None)
    if idx is None or "closed" in LC.status_block(text).get("State", ""):
        return
    line = lines[idx]
    want = {}
    if F["end"]:
        want["End"] = F["end"].isoformat()
    if F["rep_end"]:
        want["Reporting until"] = F["rep_end"].isoformat()
    if F["meetings"]:
        want["Last meeting note"] = F["meetings"][-1][0].isoformat()
    if F["audiences"]:
        want["Last summary"] = " · ".join(f"{a} {F['latest'][a].isoformat() if F['latest'][a] else 'none'}" for a in F["audiences"])
    for key, value in want.items():
        m = re.search(rf"`{re.escape(key)}:\s*([^`]*)`", line)
        if not m or m.group(1).strip() == value:
            continue
        if key == "Last summary" and all(re.search(rf"\b{re.escape(p)}\b", m.group(1)) for p in value.split(" · ")):
            continue  # same dates, different spacing
        changes.append(dict(fix="status", file="CLAUDE.md", line=idx + 1, before=m.group(1).strip(), after=value, key=key))
        line = line[:m.start(1)] + value + line[m.end(1):]
    if line != lines[idx] and not dry:
        lines[idx] = line
        path.write_text("\n".join(lines))


def headline(keys, text):
    dec = text.split("## Decisions", 1)[1].split("\n## ", 1)[0] if "## Decisions" in text else ""
    bullets = [re.sub(r"\*\*|\s+", " ", b).strip() for b in re.findall(r"^\s*[-*] (.+)$", dec, re.M)]
    bullets = [b for b in bullets if b and not b.lower().startswith(("none", "[decision]"))]
    out = "; ".join(bullets)[:200] if bullets else "See note"
    return out.replace("|", "\\|")


def fix_log_rows(P, F, changes, dry):
    log = P / "meetings/meeting-log.md"
    if not log.exists():
        return
    text = log.read_text()
    logged = set()
    for r in LC.table(text, "## Index"):
        cell = r.get("File", "")
        for t in re.findall(r"\(([^)]+\.md)\)", cell) or re.findall(r"([\w./-]+\.md)", cell):
            logged.add((P / "meetings" / t).resolve())
    new = []
    for d, f, keys, body in F["meetings"]:
        if f.resolve() in logged:
            continue
        title = (re.search(r"^# (.+)$", body, re.M) or [None, f.stem[11:].replace("-", " ").capitalize()])[1].strip()
        att = keys.get("attendees", "")
        att = ", ".join(re.findall(r'"([^"]+)"', att)) or att.strip("[] ")
        link = pathlib.Path("..", f.relative_to(P)).as_posix() if f.parent.name != "meetings" else f.name
        row = f"| {d.isoformat()} | {title.replace('|', chr(92) + '|')} | {att.replace('|', chr(92) + '|')} | [{f.name}]({link}) | {headline(keys, body)} |"
        new.append((d, row))
        changes.append(dict(fix="log-row", file="meetings/meeting-log.md", line="", before="", after=row))
    if not new or dry:
        return
    lines = text.split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("## Index"))
    hdr = next(i for i in range(start, len(lines)) if lines[i].startswith("|"))
    end = hdr + 2
    while end < len(lines) and lines[end].startswith("|"):
        end += 1
    body = [l for l in lines[hdr + 2:end] if LC.cells(l) and any(LC.cells(l))]  # drop the blank example row
    rows = body + [r for _, r in new]
    rows.sort(key=lambda l: (LC.to_date(LC.cells(l)[0]) or datetime.date.min))
    lines[hdr + 2:end] = rows
    log.write_text("\n".join(lines))


def fix_dates(P, changes, dry):
    files = [P / "context/open-questions.md", P / "context/plan.md", P / "context/people.md", P / "meetings/meeting-log.md",
             P / "decisions/README.md"] + sorted((P / "meetings").glob("20*.md"))
    for f in files:
        if not f.exists():
            continue
        lines, touched = f.read_text().split("\n"), False
        for i, l in enumerate(lines):
            if not l.startswith("|") or set(l.strip()) <= set("|-: "):
                continue
            parts = re.split(r"(?<!\\)(\|)", l)
            for j, p in enumerate(parts):
                m = LOOSE_DATE.match(p.strip())
                if not m:
                    continue
                y, mo, d = (int(x) for x in m.groups())
                try:
                    iso = datetime.date(y, mo, d).isoformat()
                except ValueError:
                    continue
                if iso != p.strip():
                    changes.append(dict(fix="date", file=f.relative_to(P).as_posix(), line=i + 1, before=p.strip(), after=iso))
                    parts[j] = p.replace(p.strip(), iso)
                    touched = True
            lines[i] = "".join(parts)
        if touched and not dry:
            f.write_text("\n".join(lines))


def main(argv):
    args = argv[1:]
    if not args or args[0].startswith("-"):
        sys.exit(__doc__)
    P = pathlib.Path(args[0])
    dry = "--dry-run" in args
    if not (P / "CLAUDE.md").exists() or (P / ".log-setup-pending").exists() or (P / "_kit").exists():
        print("Not a set-up Project Log (or setup hasn't run): nothing to fix.", file=sys.stderr)
        return 2
    changes = []
    fix_dates(P, changes, dry)          # first, so the other fixes read clean dates
    F = facts(P)
    fix_log_rows(P, F, changes, dry)
    fix_status(P, F, changes, dry)
    if "--json" in args:
        print(json.dumps(dict(dry_run=dry, changes=changes), indent=2))
    elif not changes:
        print("No safe fixes needed.")
    else:
        print(f"{'Would apply' if dry else 'Applied'} {len(changes)} safe fix(es):")
        for c in changes:
            where = f"{c['file']}{':' + str(c['line']) if c['line'] else ''}"
            print(f"  [{c['fix']}] {where}: {c['before'] or '(new)'} → {c['after']}" if c["fix"] != "log-row" else f"  [log-row] {where}: {c['after']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
