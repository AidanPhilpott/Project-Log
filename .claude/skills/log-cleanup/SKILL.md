---
name: log-cleanup
description: >-
  Recurring tidy-up of this Project Log: run the health check, apply only the safe
  mechanical fixes (Status block dates, missing meeting-log rows, unambiguous date
  formats) on a branch, and open one pull request whose description lists everything
  else that needs a person. Use when the user asks to "clean up the log", "tidy the
  project folder", "weekly cleanup", "keep the log clean", "fix the drift", when a
  scheduled task or workflow runs `/log-cleanup`, or to set up a recurring cleanup.
  Never merges, never deletes files, never rewrites records.
---

# Project Log cleanup

`log-health-check` finds drift and asks before fixing. This skill is the same check **on a schedule**, with the boring fixes already done for you in a pull request, so the record stays current without anyone remembering to look.

**Modes.** `/log-cleanup` is interactive: show the plan and wait for a yes before committing (CLAUDE.md Rule 2). `/log-cleanup unattended` (what schedules run) asks nothing: it applies only the safe fixes below on a branch and puts every question in the PR description, because the PR **is** the proposal and a person reviews it before anything reaches the default branch.

## 1. Preconditions

- `.log-setup-pending` or `_kit/` present: setup hasn't run. Say so and stop. (In the kit's own repository, this is correct: there's no project to clean.)
- `State: closed …` in the Status block: run the checker, report, change nothing. Closed projects are kept for reference.
- Git: if `CLAUDE.md` has a Git section, fetch and start from the default branch. If an open PR from an earlier cleanup is still unmerged, **update that branch instead of opening another** (merge the default branch into it, or rebase if it's only cleanup commits), and say in the PR that the earlier fixes are still waiting. Two cleanup PRs in flight is how fixes conflict.
- No git: work in place, interactive mode only. Unattended mode without git would change files with no review step, so report only.

## 2. Check

Run the mechanical checks:

```
python3 -I .claude/skills/log-health-check/helpers/log_check.py . --json
```

(If the companion `project-log` CLI is installed, `project-log check . --json` instead.) Then confirm **check 8** (decisions drift): the checker lists candidate Decisions bullets from the last 90 days that sound like a scope, timeline or convention change and have no record citing that meeting. Drop false alarms, add any it missed in notes since the last cleanup, and only list them; writing a decision record is a judgement call.

## 3. Safe fixes (the only changes this skill makes)

Each is derived from files already in the folder, is reversible, and invents nothing. The helper applies all of them and prints every change (run it with `--dry-run` first in interactive mode, and show the output):

```
python3 -I .claude/skills/log-cleanup/helpers/log_fix.py .
```

Without Python, make the same changes by hand, only where the checker flagged them (`autofix: true`) or the rule is unambiguous.

| Fix | Source of truth | Rule |
|---|---|---|
| Status block `End`, `Reporting until` | `context/plan.md` effective values (Revised, else Planned) | Copy the date. Keep the fixed format (one `Key: value` per code span). |
| Status block `Last summary` | Latest `period_end` per audience in `weekly-summaries/` | One date per declared audience, `none` if it has none. |
| Status block `Last meeting note` | Latest meeting file date | Copy the date. |
| Meeting-log row for an unlogged note | The note's frontmatter and H1 | Date, title, attendees, link, and Headline outcomes taken from its Decisions bullets (or "See note"). Insert in date order. |
| Date cells like `2026-1-5` or `2026/01/05` | The cell itself | Only year-first dates. Never guess between day-first and month-first (`03/04/2026`): list those for a person. |

**Never**, even if it looks obvious: delete or rename a file (sync conflict copies included: name both files and let a person merge), edit a meeting note's content (date formats in its Actions table are the only exception), a decision or a summary, mark an action done, answer or close a question, change a plan date, write a reconstruction, or touch `_raw/`. Those all go in the report.

After fixing, run the checker again. The fixed items should be gone and nothing new should appear; if the conformance count went **up**, undo your last change and report it.

## 4. Report and PR

Commit with a message like `Log cleanup YYYY-MM-DD: status block, 2 meeting-log rows`. Branch: `<owner>/log-cleanup-YYYY-MM-DD` per the Git section, unless the environment requires its own prefix (scheduled Claude runs push to `claude/…` branches; that's fine). Open the PR with the **PR command** from the Git section, and never merge it.

PR description, in this order:

```
**Verdict: Drifting** (log-check, YYYY-MM-DD)

Fixed in this PR
- Status block: Last meeting note 2026-12-08 → 2026-12-15
- Meeting log: added rows for 2026-12-16_client-call.md

Needs a person
🔴 Q-014 is an open End date question (owner: Pat Kim): nothing can be marked FINAL until it's settled
🟡 2 missing internal summaries (periods ending 2026-11-22, 2026-11-29) → run log-weekly-summary
🟡 Decision in 2026-12-08_weekly-sync.md moves the launch date but has no record → log-intake can write it

Fine: Questions, Meeting gaps, Sync conflicts, …
```

- **Nothing to fix and nothing flagged:** no branch, no PR. Say "Healthy" in one line (unattended: that's the run's output).
- **Findings but no safe fixes:** no PR. If `gh` works, comment the report on the open "Project Log health" issue (the weekly workflow keeps it), or open it. Otherwise just report.
- Interactive mode: show the same report and the diff, and commit only on a yes.

## 5. Run it on a schedule

Pick one. Set either up on request: write the files or walk the user through the settings, then confirm the first run worked.

| Option | Cost | What it does | Set up |
|---|---|---|---|
| **A. Free weekly check** (on by default on GitHub) | Free | `.github/workflows/log-check.yml` runs the mechanical checks every Monday and keeps one "Project Log health" issue current. No fixes. | Nothing: it ships with the kit. Delete it to opt out. |
| **B. Claude scheduled task** (recommended for fixes) | Your Claude plan | A cloud session runs `/log-cleanup unattended` and opens the PR, even with your laptop closed. | `/schedule` in Claude Code, or claude.ai/code/routines. Prompt: `Run /log-cleanup unattended in this repository.` Weekly, a few minutes past the hour (on-the-hour runs start late). Remove connectors it doesn't need. |
| **C. GitHub Actions + Claude** | API key or plan token, plus Actions minutes | `.github/workflows/log-cleanup.yml`, same as B but inside GitHub. | Off by default: follow the three steps at the top of that file. |

Schedule notes worth telling the user: GitHub runs cron workflows only from the default branch, can start them hours late under load, and **disables them in public repositories after 60 days with no repository activity** (private repos aren't affected). A Claude scheduled task skips runs while the GitHub connection is expired and turns itself off after 72 hours, so a silent week means "check the task", not "all clean".

Good rhythm: cleanup runs the morning **before** the weekly status meeting, so the summary is drafted from a clean record.
