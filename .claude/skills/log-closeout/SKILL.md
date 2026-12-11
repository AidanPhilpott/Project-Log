---
name: log-closeout
description: >-
  Close out a finished project and "bag" it: write a project summary for future
  reference, build an asset register of everything worth keeping (checked against
  what the agreement allows) and archive it, find candidate case-study stories with
  their evidence, and mark the project closed so it stops reading as live. Each part
  is optional. Use when the user says the project is done, finished or wrapped up,
  "close out the project", "project bagging", "bag this project", "write the project
  summary", "find case-study angles", "what assets do we keep?", or when the health
  check finds the end date has passed with no close-out.
---

# Project Log close-out

A project that ends without a close-out keeps reading as live: overdue summaries, stale questions, a Status block pointing at dates that passed months ago. This skill ends it on purpose, and keeps what's worth keeping.

It has four parts. **Run any of them, in any combination.** Not every project is bagged: it depends on the agreement.

| Part | Produces | Typical when |
|---|---|---|
| **A. Summary** | `closeout/YYYY-MM-DD_project-summary.md`: the one page someone reads first a year from now | Every project |
| **B. Assets** | `closeout/YYYY-MM-DD_asset-register.md`: everything worth keeping, its rights, and where the kept copy went | When the agreement lets us keep work |
| **C. Case-study leads** | `closeout/YYYY-MM-DD_case-study-leads.md`: candidate stories with evidence and illustrating assets | When the work may become a case study, pitch material or internal learning |
| **D. Close** | Status block `State: closed YYYY-MM-DD`, README banner, open threads settled | Every project, once the work has stopped |

"Project bagging" usually means B and C, plus A as the context they need.

`closeout/CHECKLIST.md` and its templates (retrospective, feedback and outcomes, deliverables index) still apply. This skill reads them as inputs and offers to fill the gaps; it doesn't replace them.

## 0. Before starting

1. **Read** `CLAUDE.md` (Status block, the caution, "does NOT go in"), `context/project-overview.md`, `context/plan.md` and `closeout/`. Note what close-out files already exist.
2. **Has the work actually stopped?** Check for an agreed end (a decision record, a final meeting, a FINAL summary) and for open `End date` / `Scope change` questions. If an extension is still floating, say so: closing now would hide live work. Part A and C can still run as a mid-project snapshot; don't run D.
3. **Ask, in one `AskUserQuestion` call where you can:**
   - **Which parts?** (multi-select A–D; default all four)
   - **The agreement:** can we keep copies of the work (yes / internal records only / no)? Can it be a case study (named / anonymised / internal only / no)? Must client data be deleted, and by when? Check `context/`, decision records and `_raw/` (an SOW or MSA) first and offer what you found, with the source; only ask about what's still unknown. Unknown is a valid answer: it becomes an open question with an owner, and B and C run in their most cautious form.
   - **For B:** where do archived copies go (the studio's bagging folder, a shared drive path)?
   - **For C:** what kinds of case study is the studio looking for right now, and for what (website, pitches, awards, internal learning)? If the studio has a lens or framework for its stories and a skill for it is available (for example a happiness or impact lens), use it in C.
4. **Git projects:** work on `<owner>/log-closeout` and end in a PR. Propose-and-wait applies whatever the update mode: show what you'll write before writing it.

## A. Summary

Use `_templates/project-summary.md`. Build it from the record, not from memory:

- **Sources, in this order:** `project-overview.md` and `future-state.md` (intent), `plan.md` (planned vs actual dates), `decisions/` (turning points), weekly summaries (the narrative as it happened, especially the FINAL one), the retrospective and feedback-and-outcomes if they exist, then meeting notes for anything still missing.
- **Phases, not meetings.** Group the timeline into the 3–6 stretches that actually happened, each with its key records linked.
- **Outcomes need evidence.** Every outcome row has a quote, number or observed behaviour, with its source. Restate each benefit claim from `project-overview.md` as evidenced, partly evidenced or unevidenced.
- **"Left open at close"** comes from `open-questions.md` and unfinished actions. Each row gets a named owner or "nobody".
- List every file used in the frontmatter `sources`. Where the record is thin (missing summaries, a quiet stretch), say so in the summary rather than smoothing it over.

## B. Assets (the bag)

Use `_templates/asset-register.md`. Fill the frontmatter from step 0 (`archive`, `keep_copies`, `case_study`, `delete_by`).

1. **Find the assets.** Sweep the record for things that were made or delivered: the deliverables index if it exists, meeting notes' links and attachments, decision records, `design/`, `research/`, `experiments/`, weekly summaries' "delivered" lines, and the wrap-up messages in `closeout/communications/`. If connectors for the tools the team used are available (file storage, design tools), list what's there, **read-only**. Ask the user about anything that only lives in someone's head ("the final prototype video").
2. **Classify each asset:** type, where it lives, owner, and **Rights** from the agreement (`keep` / `internal` / `client-only` / `delete` / `ask`). When the agreement is unknown, everything is `ask`.
3. **Pick the showcase:** the handful of assets that best show the work. These are what part C will lean on.
4. **Archive, with a person.** Moving files into the archive is a human step unless the user explicitly asks you to do it and the tools allow it. For each asset with Rights `keep` or `internal`, list the export to do (format, where it goes) under "Still to do", and fill **Archived copy** as each is confirmed done. Never copy `client-only`, `delete` or `ask` assets anywhere, and never put client material into this project folder to "archive" it: `_raw/` and the tracked folders are not the archive.
5. **Access ending:** for every client or partner system the team will lose, say what has to be exported before then, and by when. That deadline usually comes before the close date, so flag it first.
6. **Deletion duties:** if the agreement requires deleting client data, list what and where under "Still to do" with `delete_by`, and remind the user in the report. Don't delete anything yourself.

## C. Case-study leads

Use `_templates/case-study-leads.md`. Copy `case_study` from the asset register (or step 0), and record what the studio is looking for in `looking_for`.

- **Read for tension, not chronology.** The strongest stories have a before and after, a turning point, or a method that changed what was possible. Look in decision records, the retrospective's "what worked" and "judgment calls", feedback-and-outcomes (verbatim quotes and validation signals), meeting notes where the direction shifted, and experiments.
- **Angles to check for:** a transformation (problem → outcome with evidence) · a turning point (a sceptical stakeholder won over, a pivot that paid off) · a method (a new way of working, tooling or AI use worth repeating) · scale (a system adopted beyond its first use) · partnership (the client came back, or adopted our practices) · impact (a measurable result) · a lesson (what went wrong and what we'd change; for internal learning).
- **Three to five leads, ranked by fit** with what the studio is looking for, then by strength of evidence. Better three strong leads than eight thin ones; thin ones go under "Light touches".
- **Every lead names its evidence with links** and the showcase assets that would illustrate it (by their row in the register). Say plainly what's missing and who could supply it.
- **Respect the agreement.** `anonymised`: no client name, product names or identifying details in the leads. `internal-only` / `none`: say at the top that these are not for publication. Unknown: write them as internal, and list "confirm case-study rights" as missing on each.
- Put tempting threads that don't hold up under "Not a story (and why)".

## D. Close the project

Only once the work has stopped (step 0.2) and the user confirms.

1. **Status block** in `CLAUDE.md`: set `State: closed YYYY-MM-DD` (add the key after `Kit:` if it's missing). Bring `Last summary` and `Last meeting note` up to date. Leave the other values as they were: they're the record.
2. **README.md:** add a line under the title: `> **Closed YYYY-MM-DD.** Start with [the project summary](closeout/…) .` (or the close-out folder, if A wasn't run).
3. **Open questions:** each one still open is answered from the record, handed to a named owner, or moved to `## Never resolved` with who was asked and what it cost. Ask the user to confirm the moves as one list.
4. **Actions:** unfinished ones in recent meeting notes get Done `[-]` with a note in the summary's "Left open at close", or a named owner.
5. **Final summary:** if the last weekly summary isn't marked FINAL, offer `log-weekly-summary` for a FINAL one (`final: true`) per audience.
6. **Checklist:** tick what's been done in `closeout/CHECKLIST.md`; list what hasn't in the report rather than ticking it.

Once closed, the session-start drift check stops (see `CLAUDE.md`), weekly summaries stop, and the health check only reports close-out gaps. New material can still be filed; intake asks first whether it belongs to the closed project.

## Report

A short summary: which parts ran and the files written; the agreement terms used (and which were unknown, now open questions); assets by status, with export and deletion deadlines first; the case-study leads by title and strength; and what's left on the checklist. In git, give the branch and PR. If the project is closed, say so in the first line.
