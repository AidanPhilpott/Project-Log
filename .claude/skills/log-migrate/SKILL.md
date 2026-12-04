---
name: log-migrate
description: >-
  Convert an existing Project Log project (v1 or v2 kit) to the v3 format
  that the companion app and the v3 skills read: YAML frontmatter on meetings, decisions and
  summaries; Q-nnn IDs and strict Status values on open questions; ISO dates and Done
  values in action tables; declared summary audiences; the Kit: v3 Status block; v3
  skills and templates. One reviewable change set, nothing deleted. Use when the user says
  "migrate this project to v3", "run log-migrate", when log-upgrade hands off because the
  format is behind, or when the health check reports "pre-v3 format". For newer skills and
  templates without a format change, use log-upgrade instead.
---

# Project Log migrate (v1/v2 → v3)

Converts the **format**, never the meaning. Every fact, quote, date and caveat that was in a file before is still in a file afterwards. Only where it sits changes.

## 0. Safety first (don't skip)

- **Work on a copy, or on a clean checkpoint.** Confirm one of these before touching anything:
  - the folder is a duplicate made for this purpose, or
  - it's a git repo with no uncommitted changes, and the user agrees to a `log-migrate` commit they can revert.

  If neither is true, stop and offer to make a duplicate. On an iCloud-shared folder, **always** use a duplicate first: other people's machines sync every write immediately.
- **Never delete a file.** Stray template files move to `_templates/_from-old-kit/`. Anything you can't place goes to `_migration/unplaced/` with a note.
- Propose-and-wait applies however the project is configured. This touches everything, so the user approves the plan in step 2.
- Need the v3 kit as a source for templates and skills. Ask for its path if it's not obvious.

## 1. Survey

Count, per area, what doesn't meet the v3 format (health check 15 is the spec; the fixed headings and values are in the v3 kit's `_templates/README.md`):

- meetings, decisions and summaries without frontmatter, and how many have dates that aren't plain `YYYY-MM-DD`
- action sections: their heading variants, tables vs bullets, how many Due cells aren't ISO dates, whether a Done column exists
- open questions: the ID column (`#`?), every status marker in use and how often (including invented ones like `PAUSED`), cells over ~300 characters, answered items still under Open
- summary filename suffixes (audience names in use)
- template files in working folders (`YYYY-MM-DD_*.md`, `*-template.md`), and skills outside `.claude/skills/` (e.g. `_shared/skills/`)
- custom folders the kit doesn't know (leave them alone, and list them)
- `.git` state and conflict copies (`* 2`), reported, not fixed

## 2. Propose, and get the decisions only the user can make

Present the counts and the plan as one change set. Ask (one `AskUserQuestion` call if you can):

1. **Action cut-off date:** actions due (or from meetings held) before this date get Done = `[-]` ("not tracked before migration"), so the overdue list starts clean. Default: the date of the latest weekly summary.
2. **Audience names and tags:** map each summary suffix found to a declared audience, `internal` or `client`. When unsure, it's `internal` (fail closed).
3. **Status mapping** for any marker that isn't `OPEN` / `ASKED` (e.g. `BLOCKING` → status + Blocking `Y`; `PAUSED` → `OPEN` + Note "paused"; `ANSWERED` → move to Answered).
4. **Area** for open questions: **judge** one per row yourself from the question and what it blocks, then show the counts and the rows that changed for review. Don't ask row by row, and don't use keyword matching: on a large live project it put 83 of 185 questions in Logistics because their notes mentioned a meeting or a file. Design projects have many `Design` questions; that's normal.

## 3. Transform, in this order

> For large projects (dozens of files), use the tested helpers in this skill's `helpers/` folder: `log_migrate_v3.py` (steps c–f; edit its `AUDIENCE` map first) and `conformance.py` (the step 4 check). Copy them **to a scratch location outside the project** and run them with `python3 -I`. They were proven on a 136-meeting v1 project (zero violations, zero lost words), but every project drifts differently, so still review the flags. Run it on 5 representative files, show the user the diffs, then run it on the rest. Steps f–h need judgement; do them by hand.

**a. Kit files.** Copy the v3 `_templates/` and any missing `.claude/skills/*` in. **Merge, never overwrite**: if a skill or template of the same name exists and differs, put the v3 one beside it as `*.v3.md` and flag it. Move skills from `_shared/skills/` into `.claude/skills/` (same merge rule). Move stray template files out of working folders into `_templates/_from-old-kit/`.

**b. `CLAUDE.md`.** Keep every project-specific line (name, caution, precedence, team context, custom rules). Replace the generic sections with their v3 versions (Status block, routing table, Rules, Events, Tone), and add the Status block with `Kit: v3`, filled from `plan.md` and the latest files. Show this file's diff on its own. It's the one people will care most about.

**c. Meetings.** Add frontmatter built from the bold metadata lines, then remove the lines that moved.
- `date` = the ISO date. If the original was approximate or annotated ("2026-09-14 or 2026-09-15 (approximate…)", "Thursday, 07:00 PT"), use the filename date and keep the original wording in `date_note:`.
- Time, duration and format go to their keys. Anything that doesn't fit goes to `note:`. Nothing is dropped.
- Attendees become a YAML list, keeping org labels.
- `source`: `transcript` / `notes` / `summary` / `reconstructed`, judged from the original Source line or wording. Use `notes` if it's unclear, and say so.
- Actions: rename any action heading ("Action items", "Next steps", "Follow-ups") to `## Actions`, and convert bullet lists to the Action / Owner / Due / Done table.
  - A Due that isn't `YYYY-MM-DD` moves into the Action text as "(due: …)", and Due is left blank.
  - Done is `[-]` before the cut-off and `[ ]` after, unless the notes already say it's done (`[x]` + date if known).

**d. Decisions.** Frontmatter from the bold metadata: `made_by` as a list; `status` normalised to decided / provisional / superseded; `changes: timeline|scope` if the decision moved dates or scope, otherwise `none`.

**e. Summaries.** Frontmatter from the filename and header. `week` comes from the filename; `audience` uses the mapping from step 2; `final: true` only if the file says FINAL; `reconstructed` if it has a reconstruction banner. Keep filenames, so existing links don't break.

**f. Open questions.** Rebuild the tables to the v3 columns.
- ID: keep the existing numbers as `Q-<n>`. Rows without one get the next free number.
- Status: only `OPEN` / `ASKED`. Everything else (`(partly answered)`, `Ask Thu Nov 19`, `PAUSED`…) moves into Notes, word for word.
- Asked: for existing `ASKED` rows with no date, use Raised, and add the Note "Asked date assumed = raised (migration)".
- Over ~300 characters: keep the question's first sentence in Question and move the rest to Notes. If it's still too long, list it for the user. Don't cut anything.
- Answered rows still under Open move to Answered, keeping their ID.

**g. `plan.md`.** Rename the second column to `Revised`, and fill it from any dated update log, keeping the log itself. Declare Summary audiences from step 2.

**h. `people.md`.** Add `Can agree scope/dates?`, `Since` and `Until (replaced by)` columns. Fill what the files make clear; leave the rest blank and add one open question ("Confirm who can agree scope/dates") rather than guessing.

## 4. Verify before reporting

- **Nothing lost:** for each changed file, check that every word from before still appears somewhere in the file afterwards (frontmatter included, ignoring case). List any exceptions individually. Expected exceptions: the bold labels that moved into frontmatter, "Not set" in Due cells, and the old first-run section of `CLAUDE.md`.
- **Test the checker:** if you wrote your own conformance check, plant three deliberate errors in a scratch copy and confirm it catches them. A new checker reporting zero is not evidence on its own. Delete the scratch copy afterwards; it holds client data.
- **Nothing deleted:** the file list after = before + new kit files + moved templates.
- **Conformance:** run health check 15 on the result. The aim is zero violations. List anything left with file and line, with why it couldn't be converted automatically.
- **Links:** meeting-log and decisions-index links all still resolve.

## 5. Report

One short summary: files changed by type, the decisions applied from step 2, anything in `_migration/unplaced/` or flagged for review, the remaining conformance issues, and where the diff is (the git commit, or the comparison against the original folder). In git, commit to a `<owner>/log-migrate` branch (never the protected branch) and offer the PR. Remind the user to review the `CLAUDE.md` diff and the open-questions table first.
