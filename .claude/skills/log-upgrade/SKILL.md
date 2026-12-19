---
name: log-upgrade
description: >-
  Upgrade an existing Project Log project to the latest kit release: newer skills and
  templates, renamed files (pos-* → log-*), CLAUDE.md rule changes, and, when the file
  format has moved on, a hand-off to log-migrate. Keeps every project edit: customised
  kit files are merged with the user, never overwritten. Use when the user says "upgrade
  the kit", "update this project to the latest Project Log", "are we on the latest
  version?", "pull in the new skills", or when a project still uses pos-* skill names.
---

# Project Log upgrade

Brings a project's **kit files** up to the latest release. Project content (context, meetings, decisions, summaries, research) is never rewritten here; if the *format* of that content is behind, this skill hands off to `log-migrate`.

## How the kit tells files apart

`.claude/kit.json` lists every file in a release with a fingerprint, plus the fingerprints of earlier releases. That's how the helper knows whether a file in the project is an untouched copy (safe to replace) or has been edited (needs a person).

| Kind | Files | On upgrade |
|---|---|---|
| **Kit** | `.claude/skills/**`, `_templates/**`, `_raw/README.md`, `.claude/kit.json` | Replaced if untouched; merged with the user if edited |
| **Merged** | `CLAUDE.md`, `.gitignore` | `CLAUDE.md`: Claude merges the kit's rule changes into it (step 4). `.gitignore`: missing lines are proposed, and added once the user agrees |
| **Starting files** | `context/*`, `meetings/meeting-log.md`, `decisions/README.md`, `closeout/*`, module READMEs | Project-owned. Replaced only if still untouched; otherwise left alone and, if the kit changed them, offered as a diff to look at |
| **Kit only** | `README.md` (the kit guide), `_kit/`, `.log-setup-pending` | Never copied into a project |

Modules the project pruned at setup (no `research/`, `design/` or `experiments/` folder) stay pruned: their skills and templates aren't added back.

## 0. Safety first

- **Git project:** the working tree must be clean. Create `<owner>/log-kit-upgrade` from the latest default branch. Everything lands in one commit and a PR, which a person merges.
- **No git (e.g. iCloud):** the helper copies every file it changes or removes to a backup folder **outside** the project. Tell the user where it is. On a shared folder other people get each change immediately, so do the whole upgrade in one sitting.
- Propose-and-wait applies whatever the project's update mode: show the plan (step 2) and get a yes before step 3.

## 1. Get the latest kit and the plan

1. **Latest kit:** clone it to a scratch folder outside the project. The source is in the project's `.claude/kit.json` (`source`), or `https://github.com/AidanPhilpott/Project-Log` if the project has none yet:
   ```bash
   git clone --depth 1 <source> <scratch>/kit
   ```
   If the user has a local copy of the kit they'd rather use, use that.
2. **Helper:** copy `<scratch>/kit/.claude/skills/log-upgrade/helpers/kit_upgrade.py` to the scratch folder (always the **new** kit's copy) and run it with `python3 -I`:
   ```bash
   python3 -I <scratch>/kit_upgrade.py plan "<project>" "<scratch>/kit"
   ```
3. **Already current?** If it prints "Up to date", say so and stop.

The plan reports the release and format, then one group per action:

| Action | Meaning |
|---|---|
| `add` | Kit or starting file missing from the project. New in 3.3.0: `.github/workflows/log-check.yml` and `log-cleanup.yml`; on a project not hosted on GitHub, skip them (say why) |
| `replace` | Untouched copy of an older release |
| `rename` / `rename-marker` | Old `pos-*` name, untouched: becomes the `log-*` file |
| `remove` | Untouched file the kit no longer ships, or an old name whose new file already exists |
| `gitignore` | Lines the kit ignores that the project doesn't. Ask: a project may track some of them on purpose |
| `merge` | `CLAUDE.md`: step 4 |
| `conflict` | Kit file edited in this project: step 5 |
| `review` | Starting file the kit changed since this project's release; the project's copy has content |
| `leave` | Edited file the kit no longer ships; stays as it is |
| `old names` | Lines in `CLAUDE.md`, `README.md`, `context/` or custom skills still saying `pos-*` or "Project Operating System" (step 6) |

## 2. Propose

Summarise for the user in a few lines: from → to release, the counts per action, every `conflict` and `review` by name, and whether the format needs `log-migrate`. Say what the safe actions will do and where the backup or branch will be. Wait for a yes.

## 3. Apply the safe actions

```bash
python3 -I <scratch>/kit_upgrade.py apply "<project>" "<scratch>/kit" --backup "<outside-the-project>/kit-upgrade-backup-YYYY-MM-DD"
```

It does `add`, `replace`, `rename`, `rename-marker` and `remove`, then writes the new `.claude/kit.json`. Add `--with-gitignore` only if the user agreed to every proposed `.gitignore` line; otherwise add the agreed lines by hand. It never touches `CLAUDE.md`, conflicts or project content. For git projects the backup is still useful but optional; the branch is the real safety net.

## 4. Merge `CLAUDE.md`

Run `diff "<project>" "<scratch>/kit" CLAUDE.md`. Most of the difference is the project's own filled-in text. **Keep** every project-specific line: the project block, the caution, the Status values, "does NOT go in", precedence, update mode, team context, tone, custom routing rows and rules. **Bring in** the kit's changes to the generic parts: routing table rows (skip rows for pruned modules), Rules wording, the Events table, the Git section's fields (keep the project's values), and the Status block's format line. Keep `Kit:` at the project's current format until `log-migrate` has run. Show this file's diff on its own and get a yes; people care most about this one.

## 5. Conflicts

For each `conflict`, run `diff` and look at what the project changed compared with the kit. Then, with the user:

- **The edit was a setup-time setting** (most often a PR command or deleted git section in `log-intake`, from kits before 3.1): move the setting into `CLAUDE.md`'s Git section, then take the kit's file.
- **The edit was a real improvement:** take the kit's file, re-apply the edit, and suggest it goes back into the kit (an issue or PR on the kit repo), so the next upgrade doesn't hit it again.
- **The kit's version is fine:** take it.
- **Unsure:** keep the project's file. Re-running the upgrade will list it again.

For an old `pos-*` file that was edited, the new `log-*` file is what Claude Code loads, so merge into the new file and delete the old folder once the user agrees.

## 6. Old names

For each `old names` line, change `pos-<skill>` to `log-<skill>`, `<owner>/pos-` to `<owner>/log-`, and "Project Operating System" to "Project Log". Leave meeting notes, decisions, summaries, research and `_migration/` as they are: they're records of what was written at the time. A glossary entry for "POS" can stay, with a note that it's now Project Log.

Unmerged git branches named `<owner>/pos-*` still work. Mention them so the user can merge or close them.

## 7. Format

If the plan said the format is behind (for example v2 → v3), run `log-migrate` now, with `<scratch>/kit` as its kit source. It works on a copy or a clean checkpoint, and it has its own approval step. After it finishes, `Kit:` in the Status block becomes the new format.

## 8. Verify and report

- Run `plan` again. Only `leave` and any `conflict` the user chose to keep should remain.
- Run `log-health-check` (or at least check 15 on v3 projects).
- Check that the skills load: `.claude/skills/` should hold `log-*` folders, and no `pos-*` folders unless the user chose to keep one.
- **Report:** from → to release, files changed by action, conflicts and how each was resolved, anything still flagged, and where the backup, commit or PR is. Delete the scratch kit clone.
