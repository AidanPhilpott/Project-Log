# Changelog

## 3.3.0 (2026-12-18): keeping the log clean on a schedule

The health check only ran when someone remembered to ask, and it was all by hand: two Claude runs on the same folder could count differently, and nothing ran between sessions. Drift (unlogged meetings, a Status block a week behind, questions asked once and forgotten) built up quietly.

- **New `log-cleanup` skill.** The health check on a schedule: Claude applies only the safe, mechanical fixes on a branch and opens one PR that lists everything needing a person. Never merges, deletes or rewrites records. Interactive (`/log-cleanup`) or unattended (`/log-cleanup unattended`, for scheduled runs). Updates an open cleanup PR instead of stacking a second.
- **`log_check.py`** (log-health-check helper): every check except 8 (decisions drift) as standard-library Python, with `--json` and exit codes. The skill, the cleanup and CI all use it, so they agree.
- **`log_fix.py`** (log-cleanup helper): the safe fixes, each derived only from files already in the folder: Status block dates, meeting-log rows for unlogged notes, year-first date cells. Never guesses day-first vs month-first dates.
- **`.github/workflows/log-check.yml`**: free weekly check (Mondays 06:17 UTC, off the hour because GitHub delays top-of-hour runs) that keeps one "Project Log health" issue current and closes it when everything passes. In the kit repo it runs the kit tests instead.
- **`.github/workflows/log-cleanup.yml`**: the same cleanup via `anthropics/claude-code-action@v1`, off until a repository variable and secret are set. A Claude Code scheduled task (`/schedule`) is the simpler alternative.
- **Kit tests** in `_kit/tests/`: build a sample project, plant one problem per check and per fix, and confirm `kit.json` is current. CI runs them on every PR.
- **Fixes found while auditing 3.2.0:**
  - `conformance.py` always exited 0, so nothing could gate on it. It now exits 1 on violations and 2 on a non-project folder, and can be imported.
  - A freshly set-up project failed conformance: the kit's example rows in `open-questions.md` were flagged (placeholder dates, and `Q-000` counted as a duplicate ID). Placeholder rows are now skipped.
  - Unterminated frontmatter crashed `conformance.py`; it now counts as "no frontmatter".
  - Trailing `# comments` from the templates' frontmatter (`audience: internal  # must match…`) were read as part of the value.
  - An extra Actions column after Done failed conformance, though `_templates/README.md` allows extra columns at the end.
  - Open-question rows with no `Q-nnn` ID weren't flagged.
  - Opening the kit repo in Claude triggered `log-setup` on the kit itself. Setup now recognises the kit's own repository and stops unless told otherwise.
- **Session check as a hook.** `.claude/settings.json` runs `log_check.py --brief` at SessionStart, so the drift check before your first message is computed, not done in Claude's head, and matches the weekly check. It prints nothing when all is well, never fails a session, and `CLAUDE.md` keeps a one-line fallback for tools without hooks.
- **Check 8 (decisions drift) heuristic** in `log_check.py`: Decisions bullets from the last 90 days that mention dates, scope, extensions, delays or conventions, with no decision record citing that meeting, are listed as candidates for Claude to confirm.
- **"Kit update available"** in the weekly issue: the workflow compares the project's `kit.json` version with the kit repo's latest `vX.Y.Z` tag (silent if the kit repo isn't reachable).
- **`.github/workflows/kit-release.yml`** (kit repo only): when a merge changes the version, it re-runs the tests, tags `vX.Y.Z` and publishes a release with that changelog section. Setup deletes it in projects; upgrades never copy it.
- **`CLAUDE.md` trimmed** from 8.6 KB to 8.0 KB (context-file routing rows grouped, the session check and Rule 9 shortened). It's loaded on every session and every scheduled run.
- `_kit/tests/fixture.py <dest>` builds the sample project on its own, as a shared fixture for the companion app's `project-log check`.
- `log-setup` keeps `.github/` on GitHub (deletes it elsewhere) and offers to schedule the cleanup. `kit_upgrade.py` treats the two workflows as kit-owned, so upgrades replace them.

## 3.2.0 (2026-12-11): closing and bagging projects

Finished projects kept reading as live: the Status block still pointed at past dates, and the session check kept flagging overdue summaries. There was also no help with "project bagging": keeping what's worth keeping for case studies and the studio's records.

- **New `log-closeout` skill** with four optional parts: **A** a project summary for future reference; **B** an asset register (the "bag"): every asset worth keeping, its rights under the agreement, the archived copy, and export and deletion deadlines; **C** case-study leads: three to five candidate stories ranked by what the studio is looking for, each with linked evidence, illustrating assets and what's missing; **D** closing the project. It checks the agreement first (keeping copies, case-study rights, deletion duties) and runs B and C in their most cautious form when that's unknown. It never copies or deletes client files itself.
- **New templates:** `project-summary.md`, `asset-register.md`, `case-study-leads.md`.
- **`State: active | closed YYYY-MM-DD` in the Status block.** When closed, the session-start drift check and weekly summaries stop, intake asks before filing new material, and the health check reports **Closed** with only close-out gaps. The key is additive: v3 format readers ignore it, and `log-upgrade` adds it when it merges `CLAUDE.md`.
- `closeout/README.md`, `CHECKLIST.md`, the routing table, the Events table and both READMEs point at the new skill.


## 3.1.0 (2026-12-04): upgrades for existing projects

Releases now have a version number (`3.1.0`) alongside the file format (`Kit: v3`). The format only changes when content has to be migrated; releases can change skills and templates any time.

- **New `log-upgrade` skill.** Brings an existing project up to the latest release: fetches the kit from GitHub, replaces kit files the project hasn't edited, renames `pos-*` skills to `log-*`, proposes missing `.gitignore` lines, merges the kit's `CLAUDE.md` changes with the user, and shows edited kit files as diffs to decide on. If the format is behind, it hands off to `log-migrate`. Tested on copies of v1, v2 and v3 kits and two live projects.
- **`.claude/kit.json`**: the release number, the kit source, the optional modules, and a fingerprint of every file in this and every earlier release (v1 onwards). That's how an untouched copy is told apart from an edited one. `kit_upgrade.py build` refreshes it at release time.
- **Setup no longer edits skill files.** The PR command, host and protected branch now live in `CLAUDE.md`'s Git section, and `log-intake` reads them from there; non-git projects just lose that section. Kit files stay identical to the release, so upgrades can replace them safely.
- **`log-migrate` is for format changes only**; "upgrade" phrasings go to `log-upgrade`.
- README: a "Keeping projects up to date" section and release steps under "Maintaining the kit".


## v2 → v3 (2026-11-19): a stricter, machine-readable format

v3 keeps everything in v2 and makes the files reliably machine-readable, so health checks, migration scripts and any companion app can parse them without guessing. The app itself lives in its own repo; this kit is the format it reads.

- **YAML frontmatter** on meetings, decisions and summaries, replacing the bold metadata lines (`_templates/`).
- **Question IDs** (`Q-nnn`), Status restricted to `OPEN`/`ASKED`, a new **Notes** column for commentary.
- **Strict dates** in every table date cell (`YYYY-MM-DD` or blank), and fixed action **Done** values: `[ ]`, `[x] YYYY-MM-DD`, `[-]`.
- **`Kit: v3`** in the Status block, whose format is now fixed. **Audiences declared** in `plan.md` as `name: internal|client`; the `plan.md` columns are Planned / Revised.
- **Fixed headings and columns** listed in `_templates/README.md`, plus a ~300-character cell limit (CLAUDE.md Rule 9).
- **Health checks 14 (sync conflict copies and iCloud placeholders) and 15 (format conformance).** Intake checks its own output against the format before finishing.
- **New `log-migrate` skill** with tested helpers. First run: a local duplicate of a large live project (138 meetings, 55 decisions, 9 summaries, 187 open questions). Result: zero conformance violations, zero unexpected lost words, nothing deleted, original untouched. Fixes found during that run are built into the skill: decision statuses like "working plan, not confirmed" become `provisional`; heading qualifiers are kept; answered questions keep their Blocks text; the checker must catch planted errors before its zero is trusted; question Areas are judged by Claude, not keyword-matched (147 of 185 corrected on that project).
- **`Scope change` replaces `Scope` as the special Area** for a floated scope change; `Scope` is now an ordinary Area. Found while building the companion app's reader: the test project had 34 ordinary scope questions, which the app would otherwise have pinned as must-fix.
- **Two new question Areas:** `Design` (how something should look or behave) and `People` (who someone is, who owns what). On the test project, 71 of 185 open questions were design questions with no good home in the v2 list.

## Project Log rename (2026-12-04)

- **Renamed from "Project Operating System" to Project Log.** Skills are now `log-setup`, `log-intake`, `log-weekly-summary`, `log-health-check` and `log-migrate`; the setup marker is `.log-setup-pending`; git branches are `<owner>/log-<topic>`; the companion CLI is `project-log`. Projects set up on an older kit keep working, but their `CLAUDE.md` and `.claude/skills/` still use the old names until upgraded.
- **The Nov 22 README work (section 8 below) is carried into v3**: the root README is the kit guide, and the project README template lives in `_kit/project-README.md`.
- **The app's architecture plan was moved out** to the app's own repo. Client and project names were removed from examples and this changelog.

---

# v1 → v2

*Reviewed 2026-11-19 against v1, plus how it was actually used on two live projects.*

## Headline numbers

| | v1 | v2 | |
|---|---|---|---|
| `CLAUDE.md` (loaded **every session**) | 13.9 KB | 7.0 KB | **−49%**, now including a live Status block |
| `context/` templates | 22.1 KB | 12.4 KB | −44% |
| All markdown | 136 KB | 102 KB | −25%, while adding 3 new skills |
| Skills Claude can discover automatically | 0 of 7 | 10 of 10 | |

---

## 1. Efficiency: less context loaded, fewer files read

- **The setup interview moved out of `CLAUDE.md` into the `log-setup` skill.** In v1, about 5 KB of interview instructions loaded in every session for the life of the project, long after setup had finished. Now `CLAUDE.md` carries a two-line trigger, and the interview loads only when it's needed.
- **One routing table instead of three.** v1 had "What goes where" and "Key reference points" in CLAUDE.md, a third copy in the intake skill, and a folder map in three files. v2 keeps one routing table (in CLAUDE.md) and one folder map (in README).
- **"Read on demand" instruction.** CLAUDE.md now tells Claude not to preload the whole `context/` folder and to use the routing table to fetch only what's relevant.
- **Single source of truth per fact.** Duplicated sections were removed and replaced with one-line pointers:
  - MVP / priority stack: was in both `project-overview` and `future-state` → now only `future-state`
  - Org structure: was in both `people` and `users-and-stakeholders` → now only `users-and-stakeholders`
  - "Open questions" sections in five context files (each saying "keep these in sync") → now only `open-questions.md`
  - The current-vs-future table in `users-and-stakeholders` (duplicated `current-state` / `future-state`) → removed
  - "Risks to delivery timing" in `plan` (duplicated the risks file) → removed
  - Timeline-change guidance, written out in full in four files → kept once in `closeout/CHECKLIST.md`, pointed to from the others
  - The decision template existed twice with different fields → one template
- **Tables instead of repeated sections.** Open questions went from 5 identical tables to one table with an `Area` column. The glossary went from 6 tables to one with a `Type` column. Risks and assumptions moved from bullet sub-sections to tables with a `Status` column. They're easier to append to, search and scan.
- **Repeated placeholder blocks collapsed.** Research stages 1 and 3 repeated identical blocks 3–5 times ("Insight 1… Insight 5"). Each now has one block marked "repeat for each".

## 2. Fixes: things that were broken in v1

- **Skills weren't discoverable.** `_shared/skills/` and `experiments/SKILL.md` aren't locations Claude looks in for skills. All skills now live in `.claude/skills/<name>/SKILL.md`.
- **The experiments skill pointed at folders that don't exist:** `experiment-tracker/`, `context/ai-planning.md` (UC-XX), `research/ai/time-savings-log.md`, plus the Cowork-only tool `mcp__cowork__present_files`. All fixed or removed.
- **Research stage 5 saved to `/mnt/user-data/outputs/`** (a claude.ai sandbox path) using `present_files`. It now saves to `research/outputs/` in the project.
- **The research README pointed at `../findings/`**, a folder that didn't exist. The research folder structure is now consistent: `interviews/ → analysis/ → synthesis/ → outputs/`.
- **Stages 1 and 3 had no skill frontmatter,** although the README said all five did. All five are now real skills (`research-1` … `research-5`), with the stage 1 and 3 output templates kept beside their skills.
- **Inconsistent status markers.** The intake skill used `[TBD]` / `[ASKED]`, while `open-questions.md` used `[OPEN]` / `[ASKED]` / `[BLOCKING]`. Now it's `OPEN` / `ASKED` everywhere, with blocking as a separate Y/N column (see §6) and `TBD` reserved for unknown field values.
- **The close-out checklist referenced a `communications/` folder** that didn't exist. It's now `closeout/communications/`.
- **The setup module choice couldn't express "research + design"** without also adding experiments. It's now a multi-select.
- **The experiment template's example model** ("Claude Sonnet 4.6") was replaced with a generic placeholder.

## 3. Structural tweaks, from how v1 was used in practice

- **Templates moved to `_templates/`.** On one project, `meetings/YYYY-MM-DD_meeting-name.md` and `decisions/YYYY-MM-DD_decision-name.md` were still sitting among the real files. Placeholder files in working folders pollute searches and meeting-log checks.
- **New `_raw/` folder (git-ignored)** for original transcripts, PDFs and exports. It gives the "markdown-first, don't commit raw binaries" rule a concrete home, and intake knows to look there.
- **`.gitignore` extended:** Office lock files (`~$*`), `_raw/`, and `.claude/settings.local.json`.
- **`_kit/` folder for kit-only docs** (this changelog and, originally, SETUP.md). Setup deletes it, so it never clutters a live project.
- **Room for custom modules.** One project added a `distilled/` folder with its own template. `_templates/README.md` now documents how to add a module: template, folder, and a routing row.
- **`CLOSEOUT-CHECKLIST.md` renamed to `CHECKLIST.md`.**

## 4. New capabilities

- **`log-weekly-summary` skill.** Drafts the summary from that period's meetings, decisions and question changes; detects missed periods and writes labelled reconstructions; marks the last one FINAL. This directly addresses the cadence drift that v1 identifies as its most common failure.
- **`log-health-check` skill.** A 10-point drift audit: `ASKED` questions older than 14 days, missing summaries, a **reporting end date earlier than the project end date** (the extended-project failure), meeting files missing from the log, decisions not recorded, stale milestones, leftover placeholders, glossary backlog, and close-out readiness. It's read-only and proposes fixes.
- **Setup can start from documents.** Step 0 of `log-setup` reads a brief or SOW first and asks only about the gaps.
- **Setup verifies itself.** It searches for leftover `[` placeholders at the end and lists them.
- **`plan.md` has an explicit "Reporting runs until" field,** shown alongside the end date with a "must move whenever End moves" note. It also has Planned vs Actual columns, so stale metadata gets corrected without overwriting history.
- **Beat 4 answers have dedicated homes:** benefit claims → a table in `project-overview.md`; tool dependencies → a table in `risks-and-assumptions.md`; "how this ends" → a section in `plan.md`.
- **Meeting template has a `Source:` line** (transcript / notes / reconstructed), which enforces the "label reconstructions" rule at the point of writing.
- **Intake processes multiple documents oldest-first** and presents one combined plan instead of one per document.

## 5. Fixes from a full test run (2026-11-19)

v2 was run end to end on a fictional client project (SOW in `_raw/`, research + experiments, no git): setup → intake of a sprint-review transcript → health check. Everything worked. All 10 skills' frontmatter parses, setup filled CLAUDE.md and README with no leftovers, and the health check caught every piece of seeded drift (6 missing summaries, a stale milestone, a 20-day meeting gap, an overdue `ASKED` question). Four tweaks came out of it:

- **Guidance vs blanks.** Six guidance lines used `[brackets]` like fill-in blanks, so they tripped setup's leftover check after the section was filled. They're now `>` notes, and `[ ]` means "fill this in".
- **Floated vs agreed timeline changes.** Intake used to trigger the full extension checklist on a rumour ("Dana's floated January"). Now floated changes become an open question that names what they'd block; only agreed ones touch the plan.
- **Unraised questions.** The health check now flags `OPEN` questions older than 7 days (never raised with anyone), not only `ASKED` ones older than 14 days.
- **Placeholder noise.** The health check now treats placeholders in not-yet-started context files as "not started", not as faults. Only the setup-filled files are must-fix. Intake also deletes a table's example row once real rows are added.

## 6. Fixes from an independent Fable 5.2 review (2026-11-19)

Claude Fable 5.2 was given the kit (without this changelog) and asked to break it by simulating a messy 16-week engagement. All 12 findings were checked against the files and applied.

1. **Drift checks were all passive.** Nothing ran unless someone asked, which is the failure the kit exists to prevent. Added a **Status block** to `CLAUDE.md` (End, Reporting until, Cadence, Audiences, Last summary, Last meeting note), kept current by the skills. **Every session** now compares it with today's date and flags an overdue summary, a meeting-note gap, an end date within 14 days, being past the reporting end date, or an open end-date question.
2. **Unresolved conflicts lived only in chat.** They now become `ASKED` open questions owned by the lead, listing the files left un-updated.
3. **Contradiction and FINAL risk.** CLAUDE.md said to act when a change is "mentioned"; intake said only when it's "agreed". Now both say *agreed*, and floated changes become `End date` / `Scope` questions. No summary can be marked FINAL while one is open, or without asking "is work actually stopping?"
4. **The header held a second copy of dates and team.** Dates now live only in `plan.md` (mirrored in the Status block); the header and README point to `plan.md` and `people.md`.
5. **Unmerged git work was invisible.** CLAUDE.md now has a Git section covering all writes: at session start, list unmerged `log-*` branches and open PRs and work on top of them. The health check flags them (check 13).
6. **Team changes and actions.** `people.md` has Since / Until (replaced by) columns, and there's a new events row for joiners and leavers (reassign their questions and actions). Meeting actions have a Done column; weekly summaries and the health check (check 7) report overdue ones.
7. **Setup safety.** Setup never deletes a module folder with content in it, every `TBD` gets an open-question row, the health check searches for `TBD`, and "skip setup" renames the marker to `.log-setup-skipped` instead of asking every session.
8. **Timeline steps were single-use and date-only.** The checklist section is now numbered steps, ticked in each decision record (a new block in `_templates/decision.md`), so a second extension starts from a clean list. It covers re-scopes too (scope table, MVP boundary, success criteria). Checks use "effective date = Revised if filled, else Planned". The close-out readiness check judges by files that exist, not checkboxes.
9. **Who can agree a change was undefined.** `people.md` has a "Can agree scope/dates?" column. Rule 1 now says a more recent statement doesn't automatically win between two people, and only someone marked `Y` makes a change agreed.
10. **Two audiences.** The health check counts summaries per audience, and the cadence has an effective date. Meeting notes have an **Internal only** section that never goes into client drafts.
11. **Trigger collisions.** Intake now routes research interviews to `research/interviews/` and offers stage 1. Experiment-capture no longer triggers on "write this up". Research stage 5 no longer triggers on "client deliverable" or "jobs to be done". Weekly-summary now triggers on "client update", "steering report" and "status report".
12. **Missing history.** Open questions have an Asked date (the 14-day clock) and a separate Blocking flag. Plan changes in summaries come from `decisions/`, not a diff. A `_raw/` file counts as new if no `Source:` line cites it.

## 7. Fixes from re-testing the Fable changes (2026-11-19)

The full simulation was re-run on the updated kit. Setup, intake and the health check covered an extension floated by someone without authority, a conflict between two stakeholders, a designer leaving mid-sprint, an "Internal only" remark, a research interview, and summaries missing for one audience. Every new safeguard fired, and nothing from "Internal only" reached a client summary. Three small gaps were fixed:

- **The Status block now records the meeting rhythm** (`Meetings:`). The session-start check couldn't judge a meeting gap without opening the log.
- **`Last summary` holds one date per audience.** A single date hid the fact that the client summaries were further behind than the internal ones.
- **Related TBDs can share one open-question row**, which keeps setup from producing a row per contact detail.

## 8. Kit README and usage guide (2026-11-22)

- **The root `README.md` is now the kit guide**, so the repo's landing page explains the vault: starting a project, the day-to-day loop, and every skill with example phrasings. It absorbs the old `_kit/SETUP.md`, which is removed.
- **The project README template moved to `_kit/project-README.md`.** `log-setup` copies it over the root README, then deletes `_kit/` as before.
- **The project README gained a "Working in this folder" table** (what to say, which skill runs), so teammates keep the usage guidance after setup.

## Unchanged, deliberately

The philosophy and hard-won rules are intact: propose before executing, flag every conflict, the precedence rule, one file per meeting, the 14-day escalation, `closeout/` from day one, honest losses in experiments, and the stage 4/5 research prompts (integrity rules and visual system kept verbatim). The changes are about delivery, not doctrine.
