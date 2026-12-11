# _templates

Blank templates. **Copy one, never edit it in place.** Keeping templates out of the working folders stops placeholder files from showing up as real meetings or decisions when anyone (or Claude) searches the project.

| Template | Copy to |
|---|---|
| `meeting.md` | `meetings/YYYY-MM-DD_short-name.md` |
| `decision.md` | `decisions/YYYY-MM-DD_short-name.md` |
| `weekly-summary.md` | `weekly-summaries/YYYY-MM-DD_week-N.md` |
| `experiment.md` | `experiments/YYYY-MM-DD_short-name.md` |
| `retrospective.md` | `closeout/YYYY-MM-DD_retrospective.md` |
| `feedback-and-outcomes.md` | `closeout/YYYY-MM-DD_feedback-and-outcomes.md` |
| `deliverables-index.md` | `closeout/YYYY-MM-DD_deliverables-index.md` |
| `project-summary.md` | `closeout/YYYY-MM-DD_project-summary.md` (via `log-closeout`) |
| `asset-register.md` | `closeout/YYYY-MM-DD_asset-register.md` (via `log-closeout`) |
| `case-study-leads.md` | `closeout/YYYY-MM-DD_case-study-leads.md` (via `log-closeout`) |

The research stage templates live inside their skills (`.claude/skills/research-*`).

**Adding your own:** if a project needs a new output type (e.g. one-pagers for sharing ideas with a wider team), put its template here, give it its own folder, and add a row to the routing table in `CLAUDE.md`.

## Fixed headings and columns (v3)

The companion app and the health check read these by **name**, so keep them exactly as written. Headings match by their start, so a qualifier is allowed (`## Our team (Acme Studio)` counts as `## Our team`). You can add columns at the end and add other sections. Don't rename, reorder or remove these.

| File | Fixed headings | Fixed table columns |
|---|---|---|
| `meetings/YYYY-MM-DD_*.md` | `## Decisions`, `## Actions`, `## Internal only`, `## What this changes` | Actions: `Action`, `Owner`, `Due`, `Done` |
| `meetings/meeting-log.md` | `## Index`, `## Themes across meetings` | Index: `Date`, `Meeting`, `Attendees`, `File`, `Headline outcomes` |
| `decisions/README.md` | `## Index` | `Date`, `Decision`, `Made by`, `Status`, `File` |
| `context/open-questions.md` | `## Open`, `## Answered`, `## Never resolved` | Open: `ID`, `Question`, `Area`, `Owner`, `Raised`, `Status`, `Asked`, `Blocking`, `Blocks`, `Notes` |
| `context/plan.md` | `## At a glance`, `## Timeline and milestones` | At a glance: label, `Planned`, `Revised`. Milestones: `Period / milestone`, `Start`, `End / target`, `Status`, `Notes` |
| `context/people.md` | `## Our team`, `## Counterparts and stakeholders` | must include `Name`, `Role`, `Can agree scope/dates?`, `Since`, `Until (replaced by)` / `Since / Until` |

**Frontmatter** (meetings, decisions, summaries) follows the templates above. Required keys: meeting `type, date, source`; decision `type, date, made_by, status, changes`; summary `type, period_end, week, audience, final`.

**Cell values the app relies on:** dates `YYYY-MM-DD` or blank · question Status `OPEN` / `ASKED` · Blocking `Y` / `N` · action Done `[ ]` / `[x] YYYY-MM-DD` / `[-]`. Keep cells under ~300 characters and escape `|` as `\|`.
