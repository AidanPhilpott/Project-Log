---
type: decision
date: YYYY-MM-DD
made_by: []                   # who actually made the call, not who was in the room
status: decided               # decided | provisional | superseded
superseded_by:                # path, if superseded
changes: none                 # none | timeline | scope | timeline+scope
source: ""                    # meeting note path / email / conversation
---

# Decision: [Title]

## Context

[What prompted this, and the constraint that made it non-obvious. If there wasn't one, this probably doesn't need a record.]

## Options considered

| Option | For | Against |
|---|---|---|
| **[A]** | [Why it was attractive] | [What killed it, or what it cost] |
| **[B]** | | |

> "We considered X and rejected it because Y" is the most valuable line in this file. It stops someone re-proposing X in three months.

## Decision and rationale

[What was chosen, and the actual reasoning. If it was a trade-off, name what was given up; a decision where nothing was given up usually wasn't a decision.]

## Consequences

[What this commits us to and what it rules out, including the inconvenient parts.]

## Timeline or scope change steps *(only for timeline/scope decisions; see `closeout/CHECKLIST.md`)*

- [ ] `plan.md` Revised column, reporting end date and milestones updated
- [ ] `CLAUDE.md` Status block updated
- [ ] Scope table (`project-overview.md`) and MVP boundary (`future-state.md`) updated; changed rows marked `(changed YYYY-MM-DD, see this decision)`
- [ ] Success criteria and benefit claims re-checked
- [ ] Reporting confirmed to continue to the new end date, per audience
- [ ] Related `End date` / `Scope change` open questions closed
- [ ] Team told

## Revisit when

[A condition rather than a date where possible, e.g. "if volume exceeds X". Or "not expected to be revisited".]
