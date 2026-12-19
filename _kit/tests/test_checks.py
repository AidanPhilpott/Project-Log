"""Kit tests for the mechanical checkers. Run from the kit root:

    python3 -m unittest discover -s _kit/tests -v

Each test builds a healthy sample project (fixture.py), plants one problem, and checks
that log_check.py reports it at the right level. Standard library only.
"""
import json, pathlib, re, subprocess, sys, tempfile, unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import fixture  # noqa: E402

KIT = fixture.KIT
CHECK = KIT / ".claude/skills/log-health-check/helpers/log_check.py"
CONFORMANCE = KIT / ".claude/skills/log-migrate/helpers/conformance.py"


def run(project, *extra, today=fixture.TODAY):
    p = subprocess.run([sys.executable, "-I", str(CHECK), str(project), "--json", "--today", today, *extra],
                       capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout) if p.stdout.strip().startswith("{") else p.stdout


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.P = fixture.build(pathlib.Path(self.tmp.name) / "proj")

    def tearDown(self):
        self.tmp.cleanup()

    def edit(self, rel, old, new):
        f = self.P / rel
        t = f.read_text()
        self.assertIn(old, t, f"fixture changed: {old!r} not in {rel}")
        f.write_text(t.replace(old, new, 1))

    def findings(self, check=None, level=None, **kw):
        code, out = run(self.P, **kw)
        items = [i for i in out["items"] if (check is None or i["check"] == check) and (level is None or i["level"] == level)]
        return code, out, items


class TestHealthy(Base):
    def test_baseline_is_healthy(self):
        code, out, items = self.findings()
        self.assertEqual(out["verdict"], "Healthy", items)
        self.assertEqual(code, 0)
        self.assertFalse([i for i in items if i["level"] in ("must", "should")], items)

    def test_conformance_clean_and_exit_zero(self):
        p = subprocess.run([sys.executable, "-I", str(CONFORMANCE), str(self.P)], capture_output=True, text=True)
        self.assertIn("TOTAL violations: 0", p.stdout)
        self.assertEqual(p.returncode, 0)

    def test_kit_itself_is_not_checked(self):
        code, out = run(KIT)
        self.assertEqual(code, 2)


class TestPlanted(Base):
    def test_1_open_question_never_asked(self):
        self.edit("context/open-questions.md", "| 2026-12-10 | `ASKED` | 2026-12-11 |", "| 2026-12-01 | `OPEN` | |")
        _, _, items = self.findings(1, "should")
        self.assertTrue(any("never put to anyone" in i["msg"] for i in items), items)

    def test_1_asked_too_long(self):
        self.edit("context/open-questions.md", "| 2026-12-10 | `ASKED` | 2026-12-11 |", "| 2026-11-01 | `ASKED` | 2026-11-02 |")
        _, _, items = self.findings(1, "should")
        self.assertTrue(any("direct conversation" in i["fix"] for i in items), items)

    def test_1_end_date_question_is_must(self):
        self.edit("context/open-questions.md", "| Technical |", "| End date |")
        code, _, items = self.findings(1, "must")
        self.assertTrue(items)
        self.assertEqual(code, 1)

    def test_2_missing_summary(self):
        (self.P / "weekly-summaries/2026-11-22_week-3.md").unlink()
        _, _, items = self.findings(2, "should")
        self.assertTrue(any("1 missing internal summary" in i["msg"] and "2026-11-22" in i["msg"] for i in items), items)

    def test_3_reporting_ends_before_project(self):
        self.edit("context/plan.md", "| **Reporting runs until** | 2027-02-26 |", "| **Reporting runs until** | 2027-01-29 |")
        _, _, items = self.findings(3, "must")
        self.assertTrue(items)

    def test_4_status_block_stale(self):
        self.edit("CLAUDE.md", "`Last meeting note: 2026-12-15`", "`Last meeting note: 2026-12-08`")
        _, _, items = self.findings(4, "should")
        self.assertTrue(items and items[0]["autofix"], items)

    def test_5_meeting_missing_from_log(self):
        (self.P / "meetings/2026-12-16_client-call.md").write_text(
            "---\ntype: meeting\ndate: 2026-12-16\nsource: notes\n---\n\n# Call\n")
        _, _, items = self.findings(5, "should")
        self.assertTrue(any("2026-12-16_client-call.md" in i["msg"] for i in items), items)

    def test_5_log_row_without_file(self):
        (self.P / "meetings/2026-11-17_weekly-sync.md").unlink()
        _, _, items = self.findings(5, "must")
        self.assertTrue(items)

    def test_6_meeting_gap(self):
        for d in ("2026-11-17", "2026-11-24", "2026-12-01"):
            (self.P / f"meetings/{d}_weekly-sync.md").unlink()
            self.edit("meetings/meeting-log.md", f"| {d} | Weekly sync | Sam Lee, Pat Kim | [{d}_weekly-sync.md]({d}_weekly-sync.md) | Progress reviewed |\n", "")
        _, _, items = self.findings(6, "should")
        self.assertTrue(any("28-day gap" in i["msg"] for i in items), items)

    def test_6_stalled(self):
        _, out, _ = self.findings(today="2027-01-10")
        self.assertEqual(out["verdict"], "Stalled")

    def test_7_overdue_action_owned_by_leaver(self):
        self.edit("meetings/2026-12-08_weekly-sync.md", "| Send the agenda | Sam Lee | 2026-12-08 | [x] 2026-12-08 |",
                  "| Send the agenda | Ana Ruiz | 2026-12-10 | [ ] |")
        self.edit("context/people.md", "| ana@example.com |", "| ana@example.com |")
        self.edit("context/people.md", "| 50% | N | 2026-11-02 | |", "| 50% | N | 2026-11-02 | 2026-12-12 (Lee Chan) |")
        _, _, items = self.findings(7, "must")
        self.assertTrue(any("who left" in i["msg"] for i in items), items)

    def test_9_milestone_past_due(self):
        self.edit("context/plan.md", "| 2026-11-27 | Done |", "| 2026-11-27 | Planned |")
        _, _, items = self.findings(9, "should")
        self.assertTrue(items)

    def test_10_placeholder_in_key_file(self):
        self.edit("context/project-overview.md", "Build the thing.", "Build the thing for [Client name].")
        _, _, items = self.findings(10, "must")
        self.assertTrue(any("[Client name]" in i["msg"] for i in items), items)

    def test_10_markdown_link_is_not_a_placeholder(self):
        self.edit("context/project-overview.md", "Build the thing.", "See [Plan](plan.md).")
        _, _, items = self.findings(10, "must")
        self.assertFalse(items, items)

    def test_10_untracked_tbd(self):
        self.edit("context/risks-and-assumptions.md", "None yet.", "Hosting: TBD")
        _, _, items = self.findings(10, "must")
        self.assertTrue(any("TBD" in i["msg"] for i in items), items)

    def test_10_tbd_with_question_id_is_fine(self):
        self.edit("context/risks-and-assumptions.md", "None yet.", "Hosting: TBD (Q-001)")
        _, _, items = self.findings(10, "must")
        self.assertFalse(items, items)

    def test_11_glossary_backlog(self):
        f = self.P / "context/glossary.md"
        f.write_text(f.read_text() + "- PDQ: heard in weekly sync, 2026-11-10, ask Pat Kim\n")
        _, _, items = self.findings(11, "should")
        self.assertTrue(items)

    def test_12_close_out_not_started(self):
        for rel in ("CLAUDE.md", "context/plan.md"):
            f = self.P / rel
            f.write_text(f.read_text().replace("2027-02-26", "2026-12-24"))
        _, _, items = self.findings(12, "should")
        self.assertTrue(items)

    def test_14_sync_conflict_copy(self):
        (self.P / "context/plan 2.md").write_text("copy")
        _, _, items = self.findings(14, "must")
        self.assertTrue(any("plan 2.md" in i["msg"] for i in items), items)

    def test_15_missing_frontmatter_key(self):
        self.edit("weekly-summaries/2026-11-15_week-2.md", "audience: internal\n", "")
        _, _, items = self.findings(15)
        self.assertTrue(any("missing key audience" in i["msg"] for i in items), items)

    def test_15_conformance_exits_nonzero(self):
        self.edit("context/open-questions.md", "`ASKED`", "`PARTLY ANSWERED`")
        p = subprocess.run([sys.executable, "-I", str(CONFORMANCE), str(self.P)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1, p.stdout)

    def test_15_extra_action_column_is_allowed(self):
        f = self.P / "meetings/2026-12-15_weekly-sync.md"
        f.write_text(f.read_text().replace("| Action | Owner | Due | Done |\n|---|---|---|---|", "| Action | Owner | Due | Done | Link |\n|---|---|---|---|---|")
                     .replace("| [x] 2026-12-15 |", "| [x] 2026-12-15 | #12 |"))
        _, _, items = self.findings(15)
        self.assertFalse(items, items)

    def test_unterminated_frontmatter_does_not_crash(self):
        (self.P / "decisions/2026-12-01_broken.md").write_text("---\ntype: decision\n\n# Oops\n")
        code, out, items = self.findings(15)
        self.assertTrue(any("no frontmatter" in i["msg"] for i in items), items)

    def test_closed_project(self):
        self.edit("CLAUDE.md", "`State: active`", "`State: closed 2026-12-17`")
        _, out, items = self.findings()
        self.assertEqual(out["verdict"], "Closed")
        self.assertTrue(any(i["check"] == 12 and "project summary" in i["msg"] for i in items), items)


class TestDecisionsDrift(Base):
    def test_8_unrecorded_timeline_decision(self):
        self.edit("meetings/2026-12-08_weekly-sync.md", "## Decisions\n\n- None.",
                  "## Decisions\n\n- **Launch moves to March:** decided by Pat Kim.")
        _, _, items = self.findings(8, "should")
        self.assertTrue(any("Launch moves to March" in i["msg"] for i in items), items)

    def test_8_recorded_decision_not_flagged(self):
        self.edit("meetings/2026-12-08_weekly-sync.md", "## Decisions\n\n- None.",
                  "## Decisions\n\n- **Launch moves to March:** decided by Pat Kim.")
        (self.P / "decisions/2026-12-08_launch-date.md").write_text(
            "---\ntype: decision\ndate: 2026-12-08\nmade_by: [Pat Kim]\nstatus: decided\nchanges: timeline\n"
            "source: meetings/2026-12-08_weekly-sync.md\n---\n\n# Decision: launch date\n")
        _, _, items = self.findings(8)
        self.assertFalse(items, items)

    def test_8_ordinary_decision_not_flagged(self):
        self.edit("meetings/2026-12-08_weekly-sync.md", "## Decisions\n\n- None.",
                  "## Decisions\n\n- **Use the blue palette:** decided by Ana Ruiz.")
        _, _, items = self.findings(8)
        self.assertFalse(items, items)


class TestSessionHook(Base):
    def hook(self):
        settings = json.loads((self.P / ".claude/settings.json").read_text())
        cmd = settings["hooks"]["SessionStart"][0]["hooks"][0]["command"]
        env = {"CLAUDE_PROJECT_DIR": str(self.P), "PATH": "/usr/bin:/bin:/usr/local/bin"}
        return subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, env=env)

    def test_silent_when_healthy(self):
        # The fixture is healthy for 2026-12-18; the hook uses the real date, so only check it
        # never fails and prints the session-check header or nothing.
        p = self.hook()
        self.assertEqual(p.returncode, 0)
        self.assertTrue(p.stdout == "" or p.stdout.startswith("Project Log session check"), p.stdout)

    def test_brief_reports_drift_in_one_block(self):
        self.edit("CLAUDE.md", "`Last meeting note: 2026-12-15`", "`Last meeting note: 2026-12-01`")
        p = subprocess.run([sys.executable, "-I", str(CHECK), str(self.P), "--brief", "--today", fixture.TODAY],
                           capture_output=True, text=True)
        self.assertTrue(p.stdout.startswith("Project Log session check (2026-12-18"), p.stdout)
        self.assertIn("Last meeting note", p.stdout)

    def test_brief_silent_when_healthy_or_closed(self):
        p = subprocess.run([sys.executable, "-I", str(CHECK), str(self.P), "--brief", "--today", fixture.TODAY],
                           capture_output=True, text=True)
        self.assertEqual(p.stdout, "")
        self.edit("CLAUDE.md", "`State: active`", "`State: closed 2026-12-17`")
        p = subprocess.run([sys.executable, "-I", str(CHECK), str(self.P), "--brief", "--today", fixture.TODAY],
                           capture_output=True, text=True)
        self.assertEqual(p.stdout, "")

    def test_hook_never_fails_on_broken_project(self):
        (self.P / "context/plan.md").unlink()
        p = self.hook()
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stdout, "")


FIX = KIT / ".claude/skills/log-cleanup/helpers/log_fix.py"


class TestSafeFixes(Base):
    def fix(self, *extra):
        p = subprocess.run([sys.executable, "-I", str(FIX), str(self.P), "--json", *extra], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)["changes"]

    def test_healthy_project_needs_no_fixes(self):
        self.assertEqual(self.fix(), [])

    def test_fixes_stale_status_block_and_check_passes(self):
        self.edit("CLAUDE.md", "`Last meeting note: 2026-12-15`", "`Last meeting note: 2026-12-08`")
        self.edit("CLAUDE.md", "`Last summary: internal 2026-12-13`", "`Last summary: internal 2026-12-06`")
        changes = self.fix()
        self.assertEqual({c["key"] for c in changes}, {"Last meeting note", "Last summary"})
        self.assertIn("`Last meeting note: 2026-12-15`", (self.P / "CLAUDE.md").read_text())
        _, _, items = self.findings(4)
        self.assertFalse(items, items)

    def test_adds_meeting_log_row_in_date_order(self):
        (self.P / "meetings/2026-11-12_client-call.md").write_text(
            '---\ntype: meeting\ndate: 2026-11-12\nsource: notes\nattendees: ["Sam Lee", "Pat Kim"]\n---\n\n'
            "# Client call\n\n## Decisions\n\n- **Launch moves to March:** decided by Pat Kim.\n")
        changes = self.fix()
        self.assertEqual([c["fix"] for c in changes], ["log-row"])
        log = (self.P / "meetings/meeting-log.md").read_text()
        rows = [l for l in log.split("\n") if l.startswith("| 2026-")]
        self.assertEqual([r[2:12] for r in rows], sorted(r[2:12] for r in rows))
        self.assertIn("| Client call | Sam Lee, Pat Kim | [2026-11-12_client-call.md](2026-11-12_client-call.md) | Launch moves to March", log)
        _, _, items = self.findings(5)
        self.assertFalse(items, items)

    def test_normalises_year_first_dates_only(self):
        self.edit("context/open-questions.md", "| 2026-12-10 | `ASKED` | 2026-12-11 |", "| 2026/12/10 | `ASKED` | 2026-12-11 |")
        self.edit("context/plan.md", "| Discovery | 2026-11-02 |", "| Discovery | 03/11/2026 |")
        changes = self.fix()
        self.assertEqual([(c["before"], c["after"]) for c in changes], [("2026/12/10", "2026-12-10")])
        self.assertIn("03/11/2026", (self.P / "context/plan.md").read_text())

    def test_dry_run_changes_nothing(self):
        self.edit("CLAUDE.md", "`Last meeting note: 2026-12-15`", "`Last meeting note: 2026-12-08`")
        before = (self.P / "CLAUDE.md").read_text()
        self.assertTrue(self.fix("--dry-run"))
        self.assertEqual((self.P / "CLAUDE.md").read_text(), before)

    def test_never_deletes_files(self):
        (self.P / "context/plan 2.md").write_text("copy")
        self.edit("CLAUDE.md", "`Last meeting note: 2026-12-15`", "`Last meeting note: 2026-12-08`")
        before = sorted(p.relative_to(self.P) for p in self.P.rglob("*"))
        self.fix()
        self.assertEqual(sorted(p.relative_to(self.P) for p in self.P.rglob("*")), before)

    def test_closed_project_status_untouched(self):
        self.edit("CLAUDE.md", "`State: active`", "`State: closed 2026-12-17`")
        self.edit("CLAUDE.md", "`Last meeting note: 2026-12-15`", "`Last meeting note: 2026-12-08`")
        self.assertEqual(self.fix(), [])


class TestKitManifest(unittest.TestCase):
    def test_kit_json_is_current(self):
        p = subprocess.run([sys.executable, "-I", str(KIT / ".claude/skills/log-upgrade/helpers/kit_upgrade.py"), "check", str(KIT)],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout)


if __name__ == "__main__":
    unittest.main()
