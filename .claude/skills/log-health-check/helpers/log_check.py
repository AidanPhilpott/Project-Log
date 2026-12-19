"""Project Log mechanical health check. Standard library only; run with `python3 -I`.

  python3 -I log_check.py <project> [--today YYYY-MM-DD] [--json | --brief] [--fail-on must|should|never]

Runs every check in the log-health-check table. Check 8 ("Decisions drift") is a
keyword heuristic here: it lists candidates for Claude to confirm, never a verdict.
Prints the report in the skill's format, JSON with --json, or with --brief only the
must/should lines (nothing at all when healthy, closed or not set up), which is what the
SessionStart hook in .claude/settings.json feeds to Claude. Read-only: never changes a file.

Exit status: 0 = nothing at or above --fail-on (default `must`), 1 = findings at or above
it, 2 = not a Project Log, or setup hasn't run yet (`.log-setup-pending`).

Used by: log-health-check (when the companion `project-log` CLI isn't installed),
log-cleanup (the recurring tidy-up) and .github/workflows/log-check.yml.
"""
import sys, re, json, pathlib, datetime, subprocess, importlib.util

LEVELS = {"must": 3, "should": 2, "info": 1, "fine": 0}
ISO = re.compile(r"\b(\d{4}-\d\d-\d\d)\b")
PLACEHOLDER_CELL = re.compile(r"^`?\[[^\]]*\]`?$")
CONFLICT_COPY = re.compile(r" \d+(\.[^./]+)?$")
KEY_FILES = ("CLAUDE.md", "README.md", "context/project-overview.md", "context/people.md",
             "context/plan.md", "context/risks-and-assumptions.md")
# [Capitalised placeholder] not followed by "(" (a markdown link) and not a task-list box.
PLACEHOLDER_TEXT = re.compile(r"(?<!\!)\[([A-Z][^\]\n]{0,80})\](?!\()")
# Words in a meeting's Decisions bullet that suggest a scope, timeline or convention change (check 8).
DRIFT_WORDS = re.compile(r"\b(extend(ed|s)?|extension|descop\w*|de-scop\w*|re-?scop\w*|scope|deadline|end date|go-live|"
                         r"launch (date|moves?|moved)|postpon\w*|delay(ed)?|push(ed)? (back|to)|moved? to (\d|jan|feb|mar|apr|may|"
                         r"jun|jul|aug|sep|oct|nov|dec|q\d|next)|slip(s|ped)?|convention|from now on|going forward)\b", re.I)
INTERVAL_DAYS = {"daily": 1, "twice weekly": 3, "twice a week": 3, "weekly": 7, "biweekly": 14,
                 "fortnightly": 14, "every two weeks": 14, "every 2 weeks": 14, "monthly": 30}


# ---------------------------------------------------------------- parsing helpers

def read(P, rel):
    p = P / rel
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def cells(line):
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def is_placeholder_row(c):
    filled = [x for x in c if x and not re.match(r"^Q-\d+$", x)]
    return not filled or all(PLACEHOLDER_CELL.match(x) or x in ("`OPEN`", "`ASKED`") for x in filled)


def table(text, heading):
    """Rows (dicts, with '_line') of the first table under a heading that starts with `heading`."""
    lines, rows, hdr, inside = text.split("\n"), [], None, False
    for i, l in enumerate(lines, 1):
        if l.startswith("#"):
            if inside and hdr is not None:
                break
            inside = l.lstrip("#").strip().startswith(heading.lstrip("#").strip())
            continue
        if not inside:
            continue
        if not l.startswith("|"):
            if hdr is not None:
                break
            continue
        if set(l.strip()) <= set("|-: "):
            continue
        c = cells(l)
        if hdr is None:
            hdr = c
            continue
        if is_placeholder_row(c):
            continue
        row = dict(zip(hdr, c))
        row["_line"] = i
        row["_cells"] = c
        rows.append(row)
    return rows


def to_date(s):
    m = ISO.search(s or "")
    if not m:
        return None
    try:
        return datetime.date.fromisoformat(m.group(1))
    except ValueError:
        return None


def frontmatter(path):
    t = path.read_text(encoding="utf-8", errors="replace")
    if not t.startswith("---\n"):
        return {}, t
    end = t.find("\n---\n", 4)
    if end < 0:
        return {}, t
    keys = dict(re.findall(r"^([a-z_]+):\s*(.*)$", t[4:end], re.M))
    return {k: re.sub(r"\s+#.*$", "", v).strip().strip('"') for k, v in keys.items()}, t


def status_block(claude):
    for line in claude.split("\n"):
        if "`Kit:" in line:
            return dict((k.strip(), v.strip()) for k, v in re.findall(r"`([A-Za-z ]+):\s*([^`]*)`", line))
    return {}


def interval(text):
    t = (text or "").lower()
    for word, days in sorted(INTERVAL_DAYS.items(), key=lambda kv: -len(kv[0])):
        if word in t:
            return days
    m = re.search(r"every (\d+) days", t)
    return int(m.group(1)) if m else None


def effective(row):
    rev = row.get("Revised", "")
    if rev and not rev.startswith("←") and not PLACEHOLDER_CELL.match(rev.split(",")[0].strip()):
        return rev
    return row.get("Planned", "")


def load_conformance():
    here = pathlib.Path(__file__).resolve()
    path = here.parents[2] / "log-migrate" / "helpers" / "conformance.py"
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location("log_conformance", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- the checks

class Report:
    def __init__(self):
        self.items = []

    def add(self, check, level, msg, file="", line="", fix="", autofix=False):
        self.items.append(dict(check=check, level=level, msg=msg, file=str(file), line=line, fix=fix, autofix=autofix))


def run(P, today):
    P = pathlib.Path(P)
    R = Report()
    claude, plan_t = read(P, "CLAUDE.md"), read(P, "context/plan.md")
    st = status_block(claude)
    closed = st.get("State", "").startswith("closed")
    fmt_v3 = st.get("Kit", "") == "v3"

    # Plan: effective dates, cadence, audiences
    glance = {re.sub(r"\*", "", r["_cells"][0]).strip(): r for r in table(plan_t, "## At a glance")}
    start = to_date(effective(glance.get("Start", {})))
    end_cell = effective(glance.get("End", {}))
    end = to_date(end_cell)
    rep_cell = effective(glance.get("Reporting runs until", {}))
    rep_end = to_date(rep_cell) or (end if "= End" in rep_cell or "=End" in rep_cell else None)
    cad_cell = effective(glance.get("Reporting cadence", {}))
    cadence = interval(cad_cell)
    cad_from = to_date(cad_cell) or start
    aud_cell = effective(glance.get("Summary audiences", {}))
    audiences = dict(re.findall(r"([\w-]+):\s*(internal|client)", aud_cell))
    meet_every = interval(st.get("Meetings", ""))
    if "TBD" in end_cell or "TBD" in rep_cell or "TBD" in st.get("End", "") or "TBD" in st.get("Reporting until", ""):
        R.add(10, "must", "A date is TBD in plan.md or the Status block, which switches off the cadence and end-date checks",
              "context/plan.md", fix="Pin the date, or make sure its open question is being chased")

    # Meetings and summaries on disk
    meetings = []
    for f in sorted((P / "meetings").glob("20*.md")) + sorted((P / "research/interviews").glob("*.md")):
        keys, text = frontmatter(f)
        d = to_date(keys.get("date", "")) or to_date(f.name)
        meetings.append(dict(path=f.relative_to(P).as_posix(), date=d, text=text))
    summaries = []
    for f in sorted((P / "weekly-summaries").glob("20*.md")):
        keys, _ = frontmatter(f)
        summaries.append(dict(path=f.relative_to(P).as_posix(), end=to_date(keys.get("period_end", "")) or to_date(f.name),
                              audience=keys.get("audience") or (next(iter(audiences)) if len(audiences) == 1 else "")))
    meet_dates = sorted(m["date"] for m in meetings if m["date"])
    last_meeting = meet_dates[-1] if meet_dates else None

    # 5 Meeting log integrity
    log_t = read(P, "meetings/meeting-log.md")
    logged = set()
    for r in table(log_t, "## Index"):
        cell = r.get("File", "")
        targets = re.findall(r"\(([^)]+\.md)\)", cell) or re.findall(r"([\w./-]+\.md)", cell)
        for t in targets:
            resolved = (P / "meetings" / t).resolve()
            logged.add(resolved)
            if not resolved.exists():
                R.add(5, "must", f"Meeting log row points at a missing file: {t}", "meetings/meeting-log.md", r["_line"],
                      fix="Restore the note, or fix the row's link")
    for m in meetings:
        if (P / m["path"]).resolve() not in logged:
            R.add(5, "should", f"{m['path']} has no row in the meeting log", "meetings/meeting-log.md",
                  fix="Add an Index row from the note's frontmatter and headline outcomes", autofix=True)

    # 14 Sync conflicts and iCloud placeholders (all phases)
    for f in P.rglob("*"):
        name = f.name
        if f.is_file() and name.endswith(".icloud") and name.startswith("."):
            R.add(14, "should", f"iCloud placeholder {f.relative_to(P)}: counts may be wrong until it downloads")
        elif CONFLICT_COPY.search(name) and not f.is_dir():
            orig = f.with_name(CONFLICT_COPY.sub(lambda m: m.group(1) or "", name))
            R.add(14, "must", f"Sync conflict copy {f.relative_to(P)} (original: {orig.relative_to(P)})",
                  fix="Compare the two, merge anything only in the copy, then delete the copy (a person decides)")

    # 10 Placeholders and TBDs
    open_rows = table(read(P, "context/open-questions.md"), "## Open")
    for rel in KEY_FILES:
        hits = []
        for i, l in enumerate(read(P, rel).split("\n"), 1):
            if l.lstrip().startswith(("- [ ]", "- [x]", "* [ ]")):
                continue
            for m in PLACEHOLDER_TEXT.finditer(l):
                hits.append((i, m.group(0)))
        if hits:
            sample = ", ".join(f"{h[1]} (line {h[0]})" for h in hits[:3])
            R.add(10, "must", f"{len(hits)} unfilled placeholder(s) in {rel}: {sample}{' …' if len(hits) > 3 else ''}", rel,
                  fix="Fill these in (the caution in CLAUDE.md first), or run log-setup")
    for f in sorted((P / "context").glob("*.md")):
        rel = f.relative_to(P).as_posix()
        if rel in KEY_FILES:
            continue
        n = len(PLACEHOLDER_TEXT.findall(read(P, rel)))
        if n:
            R.add(10, "info", f"{rel}: not started yet ({n} placeholders)", rel)
    tracked = " ".join(r.get("Blocks", "") + " " + r.get("Question", "") + " " + r.get("Notes", "") for r in open_rows)
    for f in [P / "CLAUDE.md"] + sorted((P / "context").glob("*.md")):
        rel = f.relative_to(P).as_posix()
        if rel == "context/open-questions.md" or not f.exists():
            continue
        for i, l in enumerate(read(P, rel).split("\n"), 1):
            if re.search(r"\bTBD\b", l) and not re.search(r"Q-\d+", l) and f.name not in tracked \
                    and "TBD` values" not in l and "TBD: agree" not in l:
                R.add(10, "must", f"TBD with no matching open question: {l.strip()[:90]}", rel, i,
                      fix="Add a row to open-questions.md (or put its Q-id next to the TBD)")

    # 15 Format conformance (all phases)
    conf = load_conformance()
    if not fmt_v3:
        R.add(15, "should", "Pre-v3 format: run `log-migrate`", "CLAUDE.md")
    elif conf is None:
        R.add(15, "info", "conformance.py not found (log-migrate helpers missing), format not checked")
    else:
        for kind, items in conf.run(P).items():
            for s in items:
                R.add(15, "should", f"[{kind}] {s}")

    # 12 Close-out readiness
    closeout = [p.name for p in (P / "closeout").glob("20*.md")]
    if closed:
        if not any("project-summary" in n for n in closeout):
            R.add(12, "should", "Project is closed but has no project summary in closeout/", "closeout/",
                  fix="Run log-closeout part A")
        return R, dict(verdict="Closed", today=today.isoformat(), status=st)

    if end and 0 <= (end - today).days <= 14:
        missing = [k for k in ("retrospective", "deliverables-index") if not any(k in n for n in closeout)]
        if missing:
            R.add(12, "should", f"End date {end} is {(end - today).days} day(s) away and closeout/ has no {' or '.join(missing)}",
                  "closeout/", fix="Work through closeout/CHECKLIST.md (two weeks out)")

    # 1 Open questions
    for r in table(read(P, "context/open-questions.md"), "## Open"):
        qid, owner = r.get("ID", "?"), r.get("Owner", "") or "no owner"
        status, area = r.get("Status", "").strip("`"), r.get("Area", "")
        raised, asked = to_date(r.get("Raised")), to_date(r.get("Asked"))
        if r.get("Blocking") == "Y":
            R.add(1, "should", f"{qid} is blocking: {r.get('Question', '')[:80]}", "context/open-questions.md", r["_line"],
                  fix=f"Chase {owner} directly")
        if area in ("End date", "Scope change"):
            R.add(1, "must", f"{qid} is an open {area} question: nothing can be marked FINAL until it's settled",
                  "context/open-questions.md", r["_line"], fix=f"Get an answer from {owner}")
        if status == "ASKED" and asked and (today - asked).days > 14:
            R.add(1, "should", f"{qid} ASKED {(today - asked).days} days ago with no answer", "context/open-questions.md", r["_line"],
                  fix=f"Have a direct conversation with {owner}, not another reminder")
        if status == "OPEN" and raised and (today - raised).days > 7:
            R.add(1, "should", f"{qid} raised {(today - raised).days} days ago and never put to anyone", "context/open-questions.md",
                  r["_line"], fix=f"Ask {owner}, then set Status ASKED with today's date")

    # 2 Reporting cadence, per audience
    stop = min(today, rep_end) if rep_end else today
    if cadence and cad_from and audiences:
        for aud in audiences:
            ends = sorted(s["end"] for s in summaries if s["audience"] == aud and s["end"])
            missing, k = [], 0
            while True:
                w_start = cad_from + datetime.timedelta(days=k * cadence)
                w_end = w_start + datetime.timedelta(days=cadence - 1)
                if w_end + datetime.timedelta(days=3) > stop:  # 3 days' grace to write it up
                    break
                # A summary covers the period it ends in, or up to 3 days late; each counts once.
                hit = next((e for e in ends if w_start <= e <= w_end + datetime.timedelta(days=3)), None)
                if hit:
                    ends.remove(hit)
                else:
                    missing.append(w_end)
                k += 1
            if missing:
                R.add(2, "should", f"{len(missing)} missing {aud} summar{'y' if len(missing) == 1 else 'ies'} "
                      f"(periods ending {', '.join(d.isoformat() for d in missing[:4])}{' …' if len(missing) > 4 else ''})",
                      "weekly-summaries/", fix="Run log-weekly-summary; past periods become labelled reconstructions")
    elif not cadence and cad_cell and "none" not in cad_cell.lower():
        R.add(2, "info", f"Reporting cadence '{cad_cell}' isn't a fixed interval, so missing summaries weren't counted", "context/plan.md")

    # 3 Cadence vs timeline
    if rep_end and end and rep_end < end:
        R.add(3, "must", f"Reporting runs until {rep_end} but the project ends {end}", "context/plan.md",
              fix="Move Reporting runs until (Revised) to the end date")
    if rep_end and last_meeting and last_meeting > rep_end:
        R.add(3, "must", f"Meetings continue ({last_meeting}) after reporting stopped ({rep_end})", "context/plan.md",
              fix="Confirm the new end date and extend reporting")

    # 4 Status block
    def mismatch(key, want):
        have = st.get(key, "")
        if want and want not in have:
            R.add(4, "should", f"Status block {key} is '{have}', expected '{want}'", "CLAUDE.md", fix="Update the Status block",
                  autofix=True)
    if end:
        mismatch("End", end.isoformat())
    if rep_end:
        mismatch("Reporting until", rep_end.isoformat())
    if last_meeting:
        mismatch("Last meeting note", last_meeting.isoformat())
    for aud in audiences:
        ends = sorted(s["end"] for s in summaries if s["audience"] == aud and s["end"])
        if ends and not re.search(rf"\b{re.escape(aud)}\s+{ends[-1].isoformat()}", st.get("Last summary", "")):
            R.add(4, "should", f"Status block Last summary for {aud} should be {ends[-1]} (it says '{st.get('Last summary', '')}')",
                  "CLAUDE.md", fix="Update the Status block", autofix=True)

    # 6 Meeting gaps
    if meet_every and meet_dates:
        limit = 2 * meet_every
        for a, b in zip(meet_dates, meet_dates[1:]):
            if (b - a).days > limit:
                R.add(6, "should", f"{(b - a).days}-day gap between meeting notes ({a} → {b})", "meetings/",
                      fix="No meetings, or no notes? Add notes via log-intake if they happened")
        if (today - meet_dates[-1]).days > limit and (not end or today <= end):
            R.add(6, "should", f"No meeting note for {(today - meet_dates[-1]).days} days (last {meet_dates[-1]})", "meetings/",
                  fix="No meetings, or no notes? Add notes via log-intake if they happened")

    # 7 Overdue actions
    leavers = {}
    for r in table(read(P, "context/people.md"), "## Our team"):
        until = to_date(r.get("Until (replaced by)", ""))
        if until and until < today:
            leavers[r.get("Name", "")] = until
    for m in meetings:
        for r in table(m["text"], "## Actions"):
            due, done = to_date(r.get("Due")), r.get("Done", "")
            if due and due < today and done.startswith("[ ]"):
                owner = r.get("Owner", "")
                gone = next((n for n in leavers if n and n in owner), None)
                R.add(7, "must" if gone else "should",
                      f"Overdue since {due}: {r.get('Action', '')[:70]} ({owner or 'no owner'}{', who left ' + leavers[gone].isoformat() if gone else ''})",
                      m["path"], r["_line"], fix="Reassign it" if gone else "Mark done, re-date, or chase")

    # 9 Plan freshness
    for r in table(plan_t, "## Timeline and milestones"):
        target = to_date(r.get("End / target", ""))
        status = r.get("Status", "").strip().lower()
        if target and target < today and status in ("", "planned", "in progress"):
            R.add(9, "should", f"Milestone '{r['_cells'][0][:50]}' was due {target} and is still '{r.get('Status', '') or 'blank'}'",
                  "context/plan.md", r["_line"], fix="Mark it Done or Slipped (and log a decision if it moved)")
    if end and end < today:
        R.add(9, "should", f"The end date ({end}) has passed but the project isn't closed", "CLAUDE.md",
              fix="Run log-closeout, or record the extension (closeout/CHECKLIST.md)")

    # 8 Decisions drift (heuristic: candidates for Claude to confirm)
    recorded = " ".join(read(P, f.relative_to(P).as_posix()) for f in (P / "decisions").glob("20*.md"))
    for m in meetings:
        if not m["date"] or (today - m["date"]).days > 90 or m["path"].split("/")[-1] in recorded:
            continue
        dec = m["text"].split("## Decisions", 1)[1].split("\n## ", 1)[0] if "## Decisions" in m["text"] else ""
        for i, b in enumerate(re.findall(r"^\s*[-*] (.+)$", dec, re.M)):
            if DRIFT_WORDS.search(b) and not b.lower().lstrip("*").startswith(("none", "[decision]")):
                R.add(8, "should", f"Possible unrecorded scope/timeline decision: {re.sub(r'[*]', '', b)[:90]}", m["path"],
                      fix="Confirm; if it changes scope, dates or a convention, write a decision record (log-intake)")

    # 11 Glossary backlog
    gl = read(P, "context/glossary.md")
    if "## Heard but not yet defined" in gl:
        for i, l in enumerate(gl.split("## Heard but not yet defined", 1)[1].split("\n"), 1):
            d = to_date(l)
            if l.lstrip().startswith("-") and d and (today - d).days > 14:
                R.add(11, "should", f"Glossary term waiting {(today - d).days} days: {l.strip('- ').strip()[:70]}", "context/glossary.md",
                      fix="Define it, or ask the person named")

    # 13 Unmerged work (git)
    if (P / ".git").exists():
        try:
            out = subprocess.run(["git", "-C", str(P), "for-each-ref", "--format=%(refname:short) %(committerdate:short)",
                                  "refs/remotes/origin/", "refs/heads/"], capture_output=True, text=True, timeout=20).stdout
            merged = subprocess.run(["git", "-C", str(P), "branch", "-a", "--merged", "HEAD", "--format=%(refname:short)"],
                                    capture_output=True, text=True, timeout=20).stdout.split()
            for line in out.splitlines():
                ref, _, d = line.partition(" ")
                if re.search(r"(^|/)[^/]+/(log|pos)-", ref) and ref not in merged and to_date(d) and (today - to_date(d)).days > 3:
                    R.add(13, "should", f"Branch {ref} is unmerged, last commit {d}", fix="Review and merge its PR, or close it")
        except (OSError, subprocess.SubprocessError):
            R.add(13, "info", "git not available, unmerged branches not checked")

    worst = max((LEVELS[i["level"]] for i in R.items), default=0)
    stalled = (meet_every and last_meeting and (today - last_meeting).days > 2 * meet_every and (not end or today <= end))
    verdict = "Stalled" if stalled else ("Drifting" if worst >= LEVELS["should"] else "Healthy")
    return R, dict(verdict=verdict, today=today.isoformat(), status=st)


# ---------------------------------------------------------------- output

CHECK_NAMES = {1: "Questions", 2: "Reporting cadence", 3: "Cadence vs timeline", 4: "Status block", 5: "Meeting log integrity",
               6: "Meeting gaps", 8: "Decisions drift", 7: "Overdue actions", 9: "Plan freshness", 10: "Placeholders and TBDs", 11: "Glossary backlog",
               12: "Close-out readiness", 13: "Unmerged work", 14: "Sync conflicts", 15: "Format conformance"}


def render(R, meta):
    out = [f"**{meta['verdict']}** (checked {meta['today']}; check 8 lists candidates only, so confirm those)", ""]
    icon = {"must": "🔴 Must fix:  ", "should": "🟡 Should fix:", "info": "⚪ Info:      "}
    order = sorted(R.items, key=lambda i: (-LEVELS[i["level"]], i["check"]))
    for i in order:
        where = f" [{i['file']}{':' + str(i['line']) if i['line'] else ''}]" if i["file"] else ""
        fix = f" → {i['fix']}" if i["fix"] else ""
        out.append(f"{icon[i['level']]} {CHECK_NAMES.get(i['check'], i['check'])}: {i['msg']}{where}{fix}")
    flagged = {i["check"] for i in R.items if i["level"] in ("must", "should")}
    fine = [n for c, n in CHECK_NAMES.items() if c not in flagged]
    if fine:
        out.append(f"🟢 Fine:        {', '.join(fine)}")
    return "\n".join(out)


def render_brief(R, meta, limit=12):
    """One short block for the SessionStart hook; empty when there's nothing to say."""
    items = sorted((i for i in R.items if i["level"] in ("must", "should")), key=lambda i: (-LEVELS[i["level"]], i["check"]))
    if not items or meta["verdict"] == "Closed":
        return ""
    out = [f"Project Log session check ({meta['today']}, log_check.py): {meta['verdict']}. "
           "Mention this in one line before the user's request and offer log-health-check (or log-cleanup)."]
    for i in items[:limit]:
        out.append(f"- {'MUST' if i['level'] == 'must' else 'should'}: {CHECK_NAMES.get(i['check'], i['check'])}: {i['msg']}")
    if len(items) > limit:
        out.append(f"- …and {len(items) - limit} more")
    return "\n".join(out)


def main(argv):
    args = argv[1:]
    if not args or args[0].startswith("-"):
        sys.exit(__doc__)
    P = pathlib.Path(args[0])
    today = datetime.date.fromisoformat(args[args.index("--today") + 1]) if "--today" in args else datetime.date.today()
    fail_on = args[args.index("--fail-on") + 1] if "--fail-on" in args else "must"
    if not (P / "context/plan.md").exists() or not (P / "CLAUDE.md").exists():
        print(f"{P} doesn't look like a Project Log (no CLAUDE.md or context/plan.md).", file=sys.stderr)
        return 2
    if (P / ".log-setup-pending").exists() or (P / "_kit").exists():
        msg = "Setup hasn't run yet (.log-setup-pending or _kit/ is present): nothing to check."
        if "--brief" not in args:
            print(json.dumps(dict(verdict="Not set up", items=[], message=msg)) if "--json" in args else msg)
        return 2
    R, meta = run(P, today)
    if "--json" in args:
        print(json.dumps(dict(meta, items=R.items), indent=2, default=str))
    elif "--brief" in args:
        brief = render_brief(R, meta)
        if brief:
            print(brief)
    else:
        print(render(R, meta))
    threshold = {"must": 3, "should": 2, "never": 99}[fail_on]
    return 1 if any(LEVELS[i["level"]] >= threshold for i in R.items) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
