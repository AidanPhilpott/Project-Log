---
name: log-setup
description: >-
  First-run setup interview for this Project Log. Run it when a
  `.log-setup-pending` file exists in the project root (or `.log-setup-skipped` and the user asks to resume), or when the user asks to
  "set up", "configure", "re-run setup" or "kick off" the project log.
  Interviews the user (or extracts answers from kickoff docs they provide), then
  fills in CLAUDE.md, README.md and the first context files, and prunes unused modules.
---

# Project Log setup interview

Turn the `[bracketed placeholders]` into a configured project in one focused conversation, not twenty questions spread over two weeks. The interview *is* the permission to write files: don't ask before each write, and show the result at the end.

## Before anything: is this the kit itself?

If `_kit/CHANGELOG.md` exists **and** `git remote get-url origin` matches `source` in `.claude/kit.json`, this folder is the Project Log kit's own repository, not a project. Setup would turn the kit into a project. Say so and stop unless the user confirms they really want this copy set up as a project (they usually wanted a fresh copy: see "Start a new project" in `README.md`). Don't rename the marker either way.

## Step 0: Start from documents if there are any

Ask once: *"Do you have a brief, SOW, proposal or kickoff deck I can read first? I'll pull what I can from it and only ask about the gaps."* If yes, read it (or look in `_raw/`), pre-fill answers, and **only ask what's still missing** in the beats below. Confirm anything you inferred instead of asking it fresh.

## Beat 1: Basics (one plain message)

- Project name, plus any job code, engagement number or ticket
- Relationship: external client, internal cross-team, or solo/small team
- What it's trying to achieve and what it produces (1–2 sentences)
- Lead, plus team names and roles. Who can actually agree a change to scope or dates (on both sides, if there's a client)?
- Start date, expected end (or "ongoing"), and the phase/sprint structure if there is one

## Beat 2: Structural choices (one `AskUserQuestion` call)

1. **Optional modules** (multiSelect): `research/` · `design/` · `experiments/` · none. The core folders (context, meetings, decisions, weekly-summaries, closeout) are always kept.
2. **Context updates:** *Propose and wait for a go-ahead* (Recommended: prevents silent drift) / *Update, then flag what changed*
3. **When sources disagree:** *Live conversations win* (Recommended) / *Written docs and contracts win* / *No default, always ask*
4. **Version control:** *Existing git repo* / *New git repo, help me set it up* / *Local folder, no git*

## Beat 3: Logistics (one message)

- If git: which host (GitHub, Azure DevOps, GitLab…)? Is the default branch protected, so changes go through a PR?
- Reporting cadence (weekly, biweekly, sprint-end, none), and who gets the summaries? Name each audience and whether it's internal or client-facing (e.g. `team: internal`, `acme-steering: client`).
- What must **never** be written into this folder? There's always something (confidential data, NDA material, PII, live client data). Push gently if the first answer is "nothing."
- Any tone preference for docs (default: direct, plain language)

## Beat 4: The four questions that earn their keep

Each one comes from a real post-mortem. Don't skip them, even if the user is eager to move on.

1. **"What's the one thing about this project that's easy to get wrong or forget if it isn't written down?"** → the caution in `CLAUDE.md`
2. **"What tools does this depend on, and what happens if one is unavailable for a week?"** → the Tool dependencies table in `context/risks-and-assumptions.md`
3. **"Is this project claiming a benefit someone will want evidenced later?"** If yes: how will it be measured, and can you see historical data or only a rolling window? → the Benefit claims section in `context/project-overview.md`
4. **"How will you know this is ending, and who needs what when it does? How likely is an extension or a reshape?"** → the "How this ends" section in `context/plan.md`

## Step 5: Write it up

1. **`CLAUDE.md`:** fill every placeholder (project block, caution, "does NOT go in", precedence rule, update mode, tone) and the **Status block** (keep `Kit: v3` and `State: active`; End, Reporting until = End, Cadence, usual Meetings rhythm, Last summary with one date per audience, all `none` to start, and Last meeting note = `none`). In the routing table, delete rows for modules that weren't chosen.
2. **`README.md`:** the root README is the kit guide. Replace it with `_kit/project-README.md` (if `_kit/` is already gone on a re-run, edit the existing README instead), fill the header and summary, and remove unchosen modules from the folder map and the skills table.
3. **`context/`:** fill `project-overview.md`, `people.md` (including **Can agree scope/dates?** for each person and Since = start date), `plan.md` (including **reporting end date = project end date**, and Summary audiences as `name: internal|client` pairs) and `risks-and-assumptions.md` from the answers. Leave the rest as templates; they fill in through real work. Delete sections that clearly don't apply (e.g. invoicing on an internal project, the counterpart section on a solo project).
4. **Prune unchosen modules:**
   - no research → delete `research/` and `.claude/skills/research-*`, and the research row in the `CLAUDE.md` routing table
   - no design → delete `design/`
   - no experiments → delete `experiments/`, `.claude/skills/experiment-capture/` and `_templates/experiment.md`
   - **never delete `closeout/`**
   - **Never delete a module folder that contains anything except its README** (this matters when setup is re-run). List what's in it and ask.
5. **Git:**
   - If git was chosen: confirm the repo, or offer `git init`. In the Git section of `CLAUDE.md`, fill in the host, the exact PR command (`gh pr create`, `az repos pr create`, `glab mr create`) and note whether the branch is protected.
   - If no git: delete the "Git" section from `CLAUDE.md`. Skills check for it, so leave the skills alone.
   - **`.github/workflows/`** holds the weekly health check (`log-check.yml`, free) and the opt-in Claude cleanup (`log-cleanup.yml`, off until configured). Keep both on GitHub. On any other host, or with no git, delete `.github/`.
   - Ask once: *"Want the log tidied automatically every week? I can schedule a cleanup that opens a PR with the safe fixes."* If yes, follow "Run it on a schedule" in `.claude/skills/log-cleanup/SKILL.md` once the first commit is pushed.
   - **Never edit files in `.claude/skills/` or `_templates/` during setup** (pruning whole modules is fine). They're kit files: `log-upgrade` replaces them with newer versions, and an edited copy can't be upgraded automatically. Project-specific settings go in `CLAUDE.md`.
6. **Clean up:** delete `.log-setup-pending` (or `.log-setup-skipped`), the `_kit/` folder and `.github/workflows/kit-release.yml` (it releases the kit, not projects).
7. **Verify:** search `CLAUDE.md`, `README.md` and the four filled context files for leftover `[placeholders]` (ignore markdown links). Replace each with a real answer or `TBD: ask <person>`. **Every `TBD` also gets a row in `open-questions.md`** (owner = that person), so the health check can see it. Related TBDs can share one row (e.g. "Acme contact details"). Delete example table rows once real rows are in. `>` guidance notes stay.
8. **Report back** in a few lines: what was filled in, what's still TBD, and the next step (usually: "drop your kickoff materials into `_raw/` and I'll run `log-intake`").

To re-run setup later, recreate an empty `.log-setup-pending` (or rename `.log-setup-skipped` back) and start a new session. A re-run updates the existing files rather than starting from blank templates.
