"""Builds a small, healthy, set-up Project Log from this kit checkout, for the kit's tests.

Today is pinned to 2026-12-18 in the tests. The project started 2026-11-02, reports weekly
to one internal audience, meets weekly, and ends 2027-02-26. Every check passes on it, so
each test plants exactly one problem and looks for it.
"""
import pathlib, shutil, textwrap

KIT = pathlib.Path(__file__).resolve().parents[2]
TODAY = "2026-12-18"
MEETINGS = ["2026-11-03", "2026-11-10", "2026-11-17", "2026-11-24", "2026-12-01", "2026-12-08", "2026-12-15"]
SUMMARIES = ["2026-11-08", "2026-11-15", "2026-11-22", "2026-11-29", "2026-12-06", "2026-12-13"]


def w(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text).lstrip("\n"))


def status_line(last_summary="internal 2026-12-13", last_meeting="2026-12-15", end="2027-02-26", state="active"):
    return (f"`Kit: v3` · `State: {state}` · `End: {end}` · `Reporting until: {end}` · `Cadence: weekly` · "
            f"`Meetings: weekly` · `Last summary: {last_summary}` · `Last meeting note: {last_meeting}`")


def build(dest):
    dest = pathlib.Path(dest)
    ignore = shutil.ignore_patterns(".git", "_kit", ".log-setup-pending", "__pycache__")
    shutil.copytree(KIT, dest, ignore=ignore)
    w(dest / "CLAUDE.md", f"""
        # CLAUDE.md

        ## This project

        **Sample Project** · none · Lead: **Sam Lee**

        A test project.

        ### ⚠️ The one important caution

        The client calls the pilot "phase 0".

        ### Status

        {status_line()}
        """)
    w(dest / "README.md", "# Sample Project\n\nA project log.\n")
    w(dest / "context/project-overview.md", "# Project overview\n\nBuild the thing.\n")
    w(dest / "context/risks-and-assumptions.md", "# Risks and assumptions\n\nNone yet.\n")
    w(dest / "context/people.md", """
        # People

        ## Our team

        | Role | Name | Responsibility | Allocation | Can agree scope/dates? | Since | Until (replaced by) | Contact |
        |---|---|---|---|---|---|---|---|
        | **Project lead** | Sam Lee | Delivery | 100% | Y | 2026-11-02 | | sam@example.com |
        | **Designer** | Ana Ruiz | Design | 50% | N | 2026-11-02 | | ana@example.com |

        ## Counterparts and stakeholders

        | Role | Name | What they do / why they matter | Can agree scope/dates? | Since / Until | Contact |
        |---|---|---|---|---|---|
        | **Sponsor** | Pat Kim | Owner | Y | | pat@example.com |
        """)
    w(dest / "context/plan.md", """
        # Plan

        ## At a glance

        | | Planned | Revised |
        |---|---|---|
        | **Start** | 2026-11-02 | |
        | **End** | 2027-02-26 | |
        | **Reporting cadence** | weekly, from 2026-11-02 | |
        | **Reporting runs until** | 2027-02-26 | |
        | **Summary audiences** | internal: internal | |

        ## Timeline and milestones

        | Period / milestone | Start | End / target | Status | Notes |
        |---|---|---|---|---|
        | Discovery | 2026-11-02 | 2026-11-27 | Done | |
        | Build | 2026-11-30 | 2027-02-19 | Planned | |
        """)
    w(dest / "context/open-questions.md", """
        # Open Questions

        ## Open

        | ID | Question | Area | Owner | Raised | Status | Asked | Blocking | Blocks | Notes |
        |---|---|---|---|---|---|---|---|---|---|
        | Q-001 | Which CMS do they use? | Technical | Pat Kim | 2026-12-10 | `ASKED` | 2026-12-11 | N | nothing yet | |

        ## Answered

        | ID | Question | Answer | Source, date | Documented in |
        |---|---|---|---|---|

        ## Never resolved *(fill in at close-out)*

        | ID | Question | Asked of | Why it didn't land | What it cost |
        |---|---|---|---|---|
        """)
    rows = []
    for d in MEETINGS:
        name = f"{d}_weekly-sync.md"
        rows.append(f"| {d} | Weekly sync | Sam Lee, Pat Kim | [{name}]({name}) | Progress reviewed |")
        w(dest / "meetings" / name, f"""
            ---
            type: meeting
            date: {d}
            source: notes
            attendees: ["Sam Lee", "Pat Kim"]
            ---

            # Weekly sync

            ## Decisions

            - None.

            ## Actions

            | Action | Owner | Due | Done |
            |---|---|---|---|
            | Send the agenda | Sam Lee | {d} | [x] {d} |

            ## Internal only

            Nothing.

            ## What this changes

            Nothing.
            """)
    w(dest / "meetings/meeting-log.md", "# Meeting Log\n\n## Index\n\n| Date | Meeting | Attendees | File | Headline outcomes |\n"
      "|---|---|---|---|---|\n" + "\n".join(rows) + "\n\n## Themes across meetings\n\n- None yet.\n")
    for n, d in enumerate(SUMMARIES, 1):
        w(dest / "weekly-summaries" / f"{d}_week-{n}.md", f"""
            ---
            type: summary
            period_end: {d}
            week: {n}
            audience: internal
            final: false
            ---

            # Week {n} update

            Quiet week.
            """)
    return dest


if __name__ == "__main__":
    # `python3 _kit/tests/fixture.py <dest>`: build the sample project, e.g. to test the companion
    # app's `project-log check` against the same fixture as log_check.py (it should say Healthy
    # when checked with today = 2026-12-18).
    import sys
    if len(sys.argv) != 2 or pathlib.Path(sys.argv[1]).exists():
        sys.exit("usage: python3 _kit/tests/fixture.py <new-folder>")
    print(build(sys.argv[1]))
