"""Mechanical v1/v2 -> v3 conversion for Project Log projects (steps c-f of log-migrate).
Usage: python3 -I log_migrate_v3.py <project_dir> <cutoff YYYY-MM-DD> [--only file1,file2]
Lossless by design: anything it can't place stays in the body. Prints a report."""
import sys, re, json, pathlib

ISO = r"\d{4}-\d\d-\d\d"
P = pathlib.Path(sys.argv[1]); CUTOFF = sys.argv[2]
ONLY = set(sys.argv[sys.argv.index("--only") + 1].split(",")) if "--only" in sys.argv else None
AUDIENCE = {"client": "client", "internal": "internal", "": "internal"}  # edit per project: filename suffix -> declared audience
report = {"meetings": 0, "decisions": 0, "summaries": 0, "flags": []}

def q(s): return json.dumps(s, ensure_ascii=False)
def flag(msg): report["flags"].append(msg)

def split_cells(line):
    cells = re.split(r"(?<!\\)\|", line.strip())
    return [c.strip() for c in cells[1:-1]]
def join_cells(cells): return "| " + " | ".join(c.replace("\n", " ") for c in cells).replace("|  |", "| |") + " |"
SEP = lambda n: "|" + "---|" * n

def header_block(lines):
    """Index range after the H1 up to the first '## ' heading or '---'."""
    start = next((i for i, l in enumerate(lines) if l.startswith("# ")), -1) + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ") or lines[i].strip() == "---"), len(lines))
    return start, end

def take_field(lines, s, e, key):
    for i in range(s, e):
        m = re.match(rf"^\*\*{re.escape(key)}:\*\*\s*(.*)$", lines[i])
        if m: return i, m.group(1).strip()
    return None, None

# ---------------- meetings ----------------
def source_kind(text):
    t = text.lower()
    if "reconstruct" in t: return "reconstructed"
    if any(k in t for k in ("no transcript", "summary only", "notes only")): return "summary" if "summary" in t else "notes"
    if any(k in t for k in ("transcript", "vtt", "recording")): return "transcript"
    if any(k in t for k in ("summary", "granola", "ai notes", "zoom notes", "notes pasted")): return "summary"
    return "notes"

def fix_actions(lines, mdate, path):
    out, i, n_rows = [], 0, 0
    while i < len(lines):
        l = lines[i]
        mh = re.match(r"^## (Action items|Actions|Follow-ups)\s*(.*?)\s*$", l)
        if mh:
            out.append("## Actions"); i += 1
            if mh.group(2): out += ["", f"> {mh.group(1)} {mh.group(2)}"]
            # copy blank lines
            while i < len(lines) and not lines[i].strip(): out.append(lines[i]); i += 1
            if i < len(lines) and lines[i].startswith("|"):
                hdr = split_cells(lines[i]); cols = [c.lower() for c in hdr]
                if cols[:2] != ["action", "owner"]:
                    flag(f"{path}: action table header {hdr} left as is"); continue
                di = next((k for k, c in enumerate(cols) if c in ("due", "when")), None)
                hdr = ["Action", "Owner", "Due"] + [h for k, h in enumerate(hdr) if k > 1 and k != di] + ["Done"]
                out.append(join_cells(hdr)); out.append(SEP(len(hdr))); i += 2
                while i < len(lines) and lines[i].startswith("|"):
                    c = split_cells(lines[i]); due_raw = c[di] if di is not None and di < len(c) else ""
                    action = c[0]; extra = [x for k, x in enumerate(c) if k > 1 and k != di]
                    m = re.match(rf"^({ISO})(.*)$", due_raw)
                    if m:
                        due = m.group(1); rest = m.group(2).strip()
                        if rest: action += f" (due: {due_raw})"
                    else:
                        due = ""
                        if due_raw and due_raw.lower() not in ("—", "-", "–", "not set", "tbd", "n/a", "none", ""): action += f" (due: {due_raw})"
                    done = "[-]" if mdate < CUTOFF else "[ ]"
                    md = re.search(rf"\bDone ({ISO})", action)
                    if md: done = f"[x] {md.group(1)}"  # the note already says it's done
                    out.append(join_cells([action, c[1] if len(c) > 1 else "", due] + extra + [done])); n_rows += 1; i += 1
            elif i < len(lines) and re.match(r"^\s*[-*] ", lines[i]):
                out += ["| Action | Owner | Due | Done |", "|---|---|---|---|"]
                done = "[-]" if mdate < CUTOFF else "[ ]"
                while i < len(lines) and (re.match(r"^\s*[-*] ", lines[i]) or (lines[i].startswith("  ") and lines[i].strip())):
                    txt = re.sub(r"^\s*[-*] ", "", lines[i]).strip()
                    if lines[i].startswith("  ") and not re.match(r"^\s*[-*] ", lines[i]) and out[-1].startswith("|"):
                        out[-1] = out[-1][:out[-1].rindex(" | ")]  # rare continuation: append to previous
                    out.append(join_cells([txt.replace("|", "\\|"), "", "", done])); n_rows += 1; i += 1
                flag(f"{path}: bullet actions converted to a table (owners blank)")
            continue
        out.append(l); i += 1
    return out, n_rows

def migrate_meeting(path):
    t = path.read_text(); lines = t.split("\n")
    if t.startswith("---\n"): return
    s, e = header_block(lines)
    fm = {"type": "meeting"}; drop = set()
    i, v = take_field(lines, s, e, "Date")
    fname_date = re.match(rf"({ISO})", path.name)
    dm = re.search(ISO, v or "")
    fm["date"] = dm.group(0) if dm else (fname_date.group(1) if fname_date else "")
    if not fm["date"]: flag(f"{path}: no ISO date found")
    if v is not None:
        drop.add(i)
        if v.strip() != fm["date"]: fm["date_note"] = v
    for key, fk in (("Time", "time"), ("Duration", "duration")):
        i, v = take_field(lines, s, e, key)
        if v is not None: drop.add(i); fm[fk] = v
    i, v = take_field(lines, s, e, "Format")
    if v is not None:
        drop.add(i); lv = v.lower()
        fm["format"] = "in-person" if "in person" in lv or "in-person" in lv else "hybrid" if "hybrid" in lv else "video"
        fm["format_note"] = v
    i, v = take_field(lines, s, e, "Source")
    if v:
        drop.add(i); fm["source"] = source_kind(v); fm["source_note"] = v
    else:
        blk = "\n".join(lines[s:e]); fm["source"] = source_kind(blk) if "**Sources:**" in blk else "notes"
        if "**Sources:**" not in blk: flag(f"{path}: no Source line; source set to 'notes'")
    for key in ("Attendees", "Participants"):
        i, v = take_field(lines, s, e, key)
        if v is None: continue
        drop.add(i); att = []
        if v: att = [v]
        j = i + 1
        while j < e and (not lines[j].strip() or re.match(r"^\s*[-*] ", lines[j])):
            if lines[j].strip(): att.append(re.sub(r"^\s*[-*] ", "", lines[j]).strip()); drop.add(j)
            elif att and j + 1 < e and not re.match(r"^\s*[-*] ", lines[j + 1]): break
            j += 1
        fm["attendees"] = att; break
    body = [l for k, l in enumerate(lines) if k not in drop]
    # collapse runs of blank lines left behind in the header
    s2, e2 = header_block(body); hdr = body[s2:e2]
    clean = []
    for l in hdr:
        if not l.strip() and clean and not clean[-1].strip(): continue
        clean.append(l)
    body = body[:s2] + clean + body[e2:]
    body, n = fix_actions(body, fm["date"] or "0000", path.relative_to(P))
    order = ["type", "date", "date_note", "time", "duration", "format", "format_note", "source", "source_note", "attendees"]
    y = ["---"] + [f"{k}: {q(fm[k]) if k != 'type' else fm[k]}" for k in order if k in fm and k != "attendees"]
    if "attendees" in fm: y += ["attendees:"] + [f"  - {q(a)}" for a in fm["attendees"]]
    y += ["---", "", ""]
    path.write_text("\n".join(y) + "\n".join(body).lstrip("\n")); report["meetings"] += 1

# ---------------- decisions ----------------
def migrate_decision(path):
    t = path.read_text(); lines = t.split("\n")
    if t.startswith("---\n"): return
    s, e = header_block(lines); fm = {"type": "decision"}; drop = set(); keep_notes = []
    i, v = take_field(lines, s, e, "Date"); dm = re.search(ISO, v or "")
    fm["date"] = dm.group(0) if dm else path.name[:10]
    if v is not None:
        drop.add(i)
        if v.strip() != fm["date"]: fm["date_note"] = v
    i, v = take_field(lines, s, e, "Made by")
    if v is not None: drop.add(i); fm["made_by"] = [v]
    i, v = take_field(lines, s, e, "Status")
    if v is not None:
        drop.add(i); first = re.match(r"^\**\s*(\w+)", v); w = (first.group(1) if first else "").lower()
        lv = v.lower()
        PROV = ("not confirmed", "working plan", "provisional", "leaning", "not yet", "pending", "tentative", "hasn't seen", "not written", "not recorded", "not questioned")
        fm["status"] = "superseded" if w.startswith("supersed") else "provisional" if (w.startswith("provision") or any(k in lv for k in PROV)) else "decided"
        if v.strip().strip("*").strip().rstrip(".").lower() not in ("decided", "provisional", "superseded"):
            keep_notes.append(f"**Status notes:** {v}")
        if not w.startswith(("decid", "provision", "supersed")): flag(f"{path.relative_to(P)}: status -> {fm['status']} from '{v[:50]}'")
    txt = (path.stem.replace("-", " ") + " " + lines[0]).lower()
    ch = [c for c, keys in (("timeline", ("timeline", "extension", "end date", "deadline", "dates", "sprint to")), ("scope", ("scope", "descop", "ends at", "paused"))) if any(k in txt for k in keys)]
    fm["changes"] = "+".join(ch) if ch else "none"
    if ch: flag(f"{path.relative_to(P)}: changes={fm['changes']} (keyword match, please confirm)")
    body = [l for k, l in enumerate(lines) if k not in drop]
    if keep_notes:
        s2, _ = header_block(body); body = body[:s2] + [""] + keep_notes + body[s2:]
    y = ["---", "type: decision", f"date: {q(fm['date'])}"] + ([f"date_note: {q(fm['date_note'])}"] if "date_note" in fm else [])
    y += ["made_by:"] + [f"  - {q(m)}" for m in fm.get("made_by", [])] + [f"status: {fm.get('status', 'decided')}", f"changes: {fm['changes']}", "---", "", ""]
    out = "\n".join(body); out = re.sub(r"\n{3,}", "\n\n", out, count=1)
    path.write_text("\n".join(y) + out.lstrip("\n")); report["decisions"] += 1

# ---------------- summaries ----------------
def migrate_summary(path):
    t = path.read_text()
    if t.startswith("---\n"): return
    m = re.match(rf"^({ISO})_week-(\d+)(?:_(.+))?\.md$", path.name)
    if not m: flag(f"{path.relative_to(P)}: filename not recognised, skipped"); return
    aud = AUDIENCE.get(m.group(3) or "", None)
    if aud is None: aud = "internal"; flag(f"{path.relative_to(P)}: unknown audience '{m.group(3)}' -> internal")
    rec = re.search(rf"\*Reconstructed\s+({ISO})", t)
    final = bool(re.search(r"\bFINAL\b", t))
    y = ["---", "type: summary", f"period_end: {q(m.group(1))}", f"week: {int(m.group(2))}", f"audience: {aud}",
         f"final: {'true' if final else 'false'}", f"reconstructed: {q(rec.group(1)) if rec else 'false'}", 'prepared_by: ""', "---", "", ""]
    path.write_text("\n".join(y) + t); report["summaries"] += 1

# ---------------- open questions ----------------
AREAS = [("End date", ("extension", "end date", "extend the", "timeline extension")),
         ("Scope", ("scope", "sow", "deliverable", "mvp", "phase ", "in-scope", "handoff", "hand-off")),
         ("Logistics", ("access", "figma", "who is", "contact", "invite", "meeting", "schedule", "license", "share", "file", "folder", "teams channel")),
         ("Users", ("user", "associate", "persona", "research", "interview", "customer", "store manager", "worker")),
         ("Technical", ("device", "cloud", "api", "sdk", "model", "on-device", "data", "integration", "backend", "llm", "voice", "camera", "barcode", "workbench", "fabric", "mcp")),
         ("Future state", ("should feel", "vision", "roadmap", "future", "north star")),
         ("Current state", ("today", "currently", "existing", "current "))]
def area_for(text):
    # Deliberately blank: Claude judges Areas in log-migrate step 2 (keyword matching proved unreliable on a large live project).
    return ""

def first_sentence(text):
    m = None
    for mm in re.finditer(r"(\?\**|\.\**)(\s|$)", text):
        # skip abbreviations like e.g. / i.e. / vs.
        if re.search(r"\b(e\.g|i\.e|vs|etc|approx|incl)\.\**$", text[:mm.end(1)], re.I): continue
        m = mm; break
    if not m: return text, ""
    head, rest = text[:m.end(1)].strip(), text[m.end(1):].strip()
    if head.count("**") % 2: head += "**"; rest = "**" + rest
    if head.count("[") != head.count("]") or head.count("(") > head.count(")"): return text, ""
    return head, rest

def migrate_open_questions():
    f = P / "context/open-questions.md"; t = f.read_text(); lines = t.split("\n"); out = []; moved = []
    stats = {"rows": 0, "split": 0, "still_long": 0, "asked": 0, "blocking": 0, "moved": 0}
    section = None; i = 0
    while i < len(lines):
        l = lines[i]
        if l.startswith("## "): section = l[3:].strip()
        if section == "Active" and l.startswith("| #"):
            out.append("## Open") if out and out[-1] == "## Active" else None
            if out[-3:] and "## Active" in out: out[out.index("## Active")] = "## Open"
            out += ["| ID | Question | Area | Owner | Raised | Status | Asked | Blocking | Blocks | Notes |", "|---|---|---|---|---|---|---|---|---|---|"]
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                c = split_cells(lines[i])
                if len(c) != 6: flag(f"open-questions.md line {i+1}: {len(c)} cells, left unchanged"); out.append(lines[i]); i += 1; continue
                num, qtext, owner, raised, status, blocks = c; stats["rows"] += 1
                st = status.strip("`").strip()
                base = re.match(r"^`?\[([A-Z ]+)\]`?\s*(.*)$", status)
                word = base.group(1).strip() if base else ""; qual = base.group(2).strip() if base else status
                notes = []
                if word == "ANSWERED":
                    moved.append((num, qtext, owner, raised, blocks, qual)); stats["moved"] += 1; i += 1; continue
                new_status = "ASKED" if word == "ASKED" else "OPEN"
                blocking = "Y" if word == "BLOCKING" else "N"
                if blocking == "Y": stats["blocking"] += 1
                if word not in ("OPEN", "ASKED"): notes.append(f"Was {word.lower()}" + (f" {qual}" if qual else "") + " (migration).")
                elif qual: notes.append(f"Status note: {qual}")
                asked = ""
                if new_status == "ASKED":
                    asked = raised if re.fullmatch(ISO, raised) else ""; stats["asked"] += 1
                    notes.append("Asked date assumed = raised (migration).")
                m_r = re.search(ISO, raised)
                raised_iso = m_r.group(0) if m_r else ("PROJECT_START" if "kickoff" in raised.lower() else "")  # replace PROJECT_START per project
                if raised and not raised_iso: notes.append(f"Raised: {raised}")
                head, rest = (qtext, "")
                if len(qtext) > 300:
                    head, rest = first_sentence(qtext)
                    if rest: stats["split"] += 1
                    if len(head) > 300: stats["still_long"] += 1
                note_txt = " ".join(([rest] if rest else []) + notes)
                out.append(join_cells([f"Q-{num}", head, area_for(qtext), owner, raised_iso, f"`{new_status}`", asked, blocking, blocks, note_txt]))
                i += 1
            continue
        if section == "Answered" and l.startswith("| #"):
            out += ["| ID | Question | Answer | Source, date | Documented in |", "|---|---|---|---|---|"]
            for num, qtext, owner, raised, blocks, qual in moved:
                extra = " ".join(x for x in (f"Status note: {qual}" if qual else "", f"Blocked: {blocks}" if blocks else "") if x)
                out.append(join_cells([f"Q-{num}", qtext, ("See question text (marked answered before migration). " + extra).strip(), f"{owner}, {raised}", ""]))
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                c = split_cells(lines[i])
                if len(c) == 5:
                    num, qt, ans, src, date = c
                    out.append(join_cells([f"Q-{num}" if re.fullmatch(r"\d+", num) else num, qt, ans, f"{src}, {date}".strip(", "), ""]))
                else:
                    flag(f"open-questions.md line {i+1}: answered row with {len(c)} cells, left unchanged"); out.append(lines[i])
                i += 1
            continue
        out.append(l); i += 1
    f.write_text("\n".join(out)); report["open_questions"] = stats

files = []
for p in sorted((P / "meetings").glob("*.md")):
    if p.name in ("meeting-log.md",) or p.name.startswith("YYYY"): continue
    files.append(("m", p))
for p in sorted((P / "decisions").glob("*.md")):
    if p.name == "README.md" or p.name.startswith("YYYY"): continue
    files.append(("d", p))
for p in sorted((P / "weekly-summaries").glob("*.md")):
    if p.name == "README.md" or p.name.startswith("YYYY"): continue
    files.append(("s", p))
for kind, p in files:
    if ONLY and p.name not in ONLY: continue
    {"m": migrate_meeting, "d": migrate_decision, "s": migrate_summary}[kind](p)
if not ONLY or "open-questions.md" in ONLY: migrate_open_questions()
print(json.dumps(report, indent=1, ensure_ascii=False))
