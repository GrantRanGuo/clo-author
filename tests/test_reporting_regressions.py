"""B1. Check the public report formats on synthetic data, including previously reproduced failures."""
import contextlib
import io
import json
from pathlib import Path
import re
import sys
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "framework/skills/review/templates"
sys.path.insert(0, str(ROOT / "scripts"))
import generate_dashboard as dashboard
import generate_html_report as reports
from test_quality_gate import bind


def rendered_data(html):
    return json.loads(html.split('id="report-data">', 1)[1].split("</script>", 1)[0])


def badges(html):
    return [(text, style) for style, text in re.findall(
        r'<span class="pill ([^"]+)">([^<]*)</span>', html
    )]


def strategy(verdict):
    text = "# Strategy Review: Fixture\n## Summary\n"
    if verdict:
        text += f"- **Overall assessment:** {verdict}\n"
    return reports.build_strategy_review_html(reports.parse_strategy_review(text))


def gate(request, aggregate, rows):
    text = (
        "# Quality Gate Summary\n"
        f"**Gate requested:** {request}\n## Weighted Aggregate: {aggregate}/100\n"
        "## Gate Result: PASSED\n"
        "| Component | Weight | Agent | Score | Status | Evidence |\n"
        "|---|---|---|---|---|---|\n"
    )
    for name, weight, score in rows:
        text += f"| {name} | {weight} | Reviewer | {score}/100 | passed | {name}.md |\n"
    return dashboard.gate_status(dashboard.parse_quality_gate(text))


class ReviewStatusTests(unittest.TestCase):
    COMPLETE = [
        ("Literature", 10, 100), ("Data", 10, 100), ("Identification / strategy", 25, 100),
        ("Formal theory", 20, 100), ("Code", 15, 100), ("Domain review", 12.5, 100),
        ("Methods review", 12.5, 100), ("Manuscript", 10, 100), ("Replication / verification", 5, 100),
    ]

    def test_known_strategy_verdict_controls(self):
        self.assertIn(("SOUND", "pill-pass"), badges(strategy("SOUND")))
        self.assertIn(("MAJOR ISSUES", "pill-reject"), badges(strategy("MAJOR ISSUES")))

    def test_critical_strategy_is_rejected(self):
        self.assertIn(("CRITICAL ERRORS", "pill-reject"), badges(strategy("CRITICAL ERRORS")))

    def test_pending_strategy_is_not_green(self):
        self.assertNotIn(("PENDING", "pill-pass"), badges(strategy("PENDING")))

    def test_absent_strategy_verdict_is_not_green(self):
        self.assertNotIn("pill-pass", [style for _, style in badges(strategy(None))])

    def test_unknown_strategy_verdict_is_not_green(self):
        self.assertNotIn(("UNRATED", "pill-pass"), badges(strategy("UNRATED")))

    def test_gate_controls(self):
        self.assertEqual("PENDING", gate("Submission", 100, self.COMPLETE))  # No original referee evidence
        self.assertEqual("PASSED", gate("PR", 92.5, [("Code", 15, 90), ("Verification", 5, 100)]))
        self.assertEqual("BLOCKED", gate("Submission", 99, [("Code", 15, 79)]))

    def test_submission_with_only_verification_missing_is_incomplete(self):
        self.assertNotEqual("PASSED", gate("Submission", 100, self.COMPLETE[:-1]))

    def test_self_reported_submission_without_verifier_is_incomplete(self):
        self.assertNotEqual("PASSED", gate("Submission", 99, [("Manuscript", 10, 82)]))

    def test_pr_applies_component_floor_even_with_high_aggregate(self):
        rows = [("Code", 15, 86), ("Manuscript", 10, 100), ("Verification", 5, 100)]
        self.assertEqual("BLOCKED", gate("PR", 93, rows))


class TemplateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use the shipped headings and table, including its three-column layout.
        code = (TEMPLATES / "code-review-16-categories.md").read_text()
        body = code.split("# Code Audit -- ", 1)[1].split("```", 1)[0]
        body = body.replace("[XX/100, or provisional if required checks are pending]", "98/100 (provisional)")
        body = body.replace("[MATCH/DEVIATION]", "DEVIATION")
        body = body.replace("passed/failed/pending/N/A", "pending").replace("[details]", "Missing log")
        body = body.replace("Final: XX/100", "Provisional: 98/100")
        cls.code = reports.parse_code_audit("# Code Audit -- " + body)
        cls.html = reports.build_code_audit_html(cls.code)
        referee = (TEMPLATES / "referee-report-template.md").read_text().split("## R&R Mode")[0]
        referee = referee.replace("[XX/100]", "84/100")
        referee = referee.replace("[Accept / Minor Revisions / Major Revisions / Reject]", "Minor Revisions")
        referee = referee.replace("[Issue title]", "Coverage", 1).replace("[Issue title]", "Timing", 1)
        cls.referee = reports.parse_methods_referee(referee)
        cls.body, cls.source = body, referee

    def test_template_inputs_and_numeric_score_control(self):
        self.assertEqual(12, self.body.count("| pending | Missing log |"))
        self.assertIn("## Code-Strategy Alignment: DEVIATION", self.body)
        self.assertIn("98/100 (provisional)", self.body)
        self.assertEqual(98, self.code["score"])
        self.assertIn("## Score: 84/100", self.source)
        self.assertIn("## Recommendation: Minor Revisions", self.source)
        self.assertIn("1. **Coverage**", self.source)
        self.assertIn("2. **Timing**", self.source)

    def test_all_pending_categories_survive(self):
        rows = self.code["quality_matrix"]
        self.assertEqual(["pending"] * 12, [r["status"].lower() for r in rows])
        self.assertEqual(12, self.html.count("Missing log"))

    def test_inline_alignment_survives(self):
        self.assertIn(("DEVIATION", "pill-fail"), badges(self.html))

    def test_provisional_score_has_visible_qualification(self):
        self.assertNotIn(("98/100", "pill-accept"), badges(self.html))
        self.assertIn("provisional", self.html.lower().split("<header")[-1].split("</header>")[0])

    def test_dashboard_keeps_provisional_qualification(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "quality_reports/code_review.md"
            path.parent.mkdir()
            path.write_text("# Code Audit -- " + self.body)
            history = dashboard.build_history_panel(dashboard.scan_quality_reports(root)[0])
            self.assertNotIn(("98", "pill-accept"), badges(history))
            self.assertIn("provisional", history.lower())

    def test_referee_heading_fields_survive(self):
        self.assertEqual((84, "Minor Revisions"), (self.referee["score"], self.referee["recommendation"]))

    def test_both_major_issues_survive(self):
        self.assertEqual(["Coverage", "Timing"], [c["title"] for c in self.referee["major_comments"]])

    def test_role_format_preserves_first_numbered_comment(self):
        text = "## Major Comments\n1. **Coverage**\n\n2. **Timing**\n"
        self.assertEqual(2, len(reports.parse_methods_referee(text)["major_comments"]))

    def test_plain_comment_preserves_evidence_needed(self):
        text = "## Major Comments\n1. Data linkage\n   - **What would change my mind:** explicit paths\n"
        item, = reports.parse_domain_referee(text)["major_comments"]
        self.assertEqual(("Data linkage", "explicit paths"), (item["title"], item["cwcm"]))

    def test_missing_score_differs_from_reported_zero(self):
        self.assertEqual(0, reports.parse_methods_referee("**Overall Score:** 0/100")["score"])
        self.assertIsNone(reports.parse_methods_referee("# Methods Referee Report")["score"])


class DetailReportTests(unittest.TestCase):
    ENTRY = ("### Author (2025) — Fixture\n- **Journal:** Example\n"
             "- **Proximity:** 1 — Direct competitor\n- **Main contribution:** Measurement\n")

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.methods = self.root / "methods.md"
        self.methods.write_text("# Methods Referee Report\n**Recommendation:** Accept\n**Overall Score:** 95/100\n")

    def peer(self, *additional):
        args = SimpleNamespace(files=[self.methods, *additional], output=None)
        with contextlib.redirect_stdout(io.StringIO()):
            return rendered_data(reports.cmd_peer_review(args).read_text())

    def test_editor_decides_and_category_format_parses(self):
        editorial = self.root / "editorial.md"
        editorial.write_text("# Editorial Decision\n**Decision:** Major Revisions\n")
        data = self.peer(editorial)
        self.assertEqual("Major Revisions", data["decision"])
        self.assertEqual(95, data["methods_score"])
        papers = reports.parse_literature("## Directly Related\n" + self.ENTRY)["papers"]
        self.assertEqual([1], [p["proximity"] for p in papers])

    def test_methods_recommendation_is_not_an_editorial_decision(self):
        self.assertFalse(self.peer()["decision"])

    def test_report_role_wins_over_keywords_in_the_paper_title(self):
        domain = self.root / "domain.md"
        domain.write_text("# Domain Referee Report — New Methods in Finance\n**Overall Score:** 0/100\n")
        editor = self.root / "outcome.md"
        editor.write_text("# Decision\n**Decision:** Reject\n")
        data = self.peer(domain, editor)
        self.assertEqual(("Reject", 0, 47.5), (data["decision"], data["domain_score"], data["avg_score"]))
        with self.assertRaises(ValueError):
            self.peer(domain, domain)

    def test_reported_zero_contributes_to_average(self):
        self.methods.write_text("# Methods Referee Report\n**Overall Score:** 0/100\n")
        domain = self.root / "domain.md"
        domain.write_text("# Domain Referee Report\n**Overall Score:** 100/100\n")
        data = self.peer(domain)
        self.assertEqual((0, 100), (data["methods_score"], data["domain_score"]))
        self.assertEqual(50, data["avg_score"])

    def test_only_reported_score_can_be_zero(self):
        self.methods.write_text("# Methods Referee Report\n**Overall Score:** 0/100\n")
        self.assertEqual(0, self.peer()["avg_score"])

    def test_entry_without_category_counts_once(self):
        self.assertEqual(1, len(reports.parse_literature(self.ENTRY)["papers"]))

    def test_category_heading_is_not_an_extra_paper(self):
        path = self.root / "quality_reports/literature/test/annotated_bibliography.md"
        path.parent.mkdir(parents=True)
        path.write_text("## Directly Related\n" + self.ENTRY)
        self.assertEqual(1, dashboard.scan_literature(self.root)["count"])

    def test_existing_peer_html_is_preserved(self):
        original = self.root / "peer_review.html"
        original.write_text("Handwritten notes")
        self.peer()
        self.assertEqual("Handwritten notes", original.read_text())

    def check_detail_preserved(self, command, content):
        source = self.root / "review.md"
        source.write_text(content)
        output = source.with_suffix(".html")
        output.write_text("Handwritten notes")
        with contextlib.redirect_stdout(io.StringIO()):
            command(SimpleNamespace(file=source, output=None))
        self.assertEqual("Handwritten notes", output.read_text())

    def test_existing_code_html_is_preserved(self):
        self.check_detail_preserved(reports.cmd_code_audit, "# Code Audit -- Fixture\n**Score:** 87/100\n")

    def test_existing_strategy_html_is_preserved(self):
        self.check_detail_preserved(reports.cmd_strategy_review, "# Strategy Review: Fixture\n")

    def test_existing_bibliography_html_is_preserved(self):
        self.check_detail_preserved(reports.cmd_literature, "## Directly Related\n" + self.ENTRY)

    def test_literature_can_create_nested_output_but_never_through_a_link(self):
        source = self.root / "review.md"
        source.write_text(self.ENTRY)
        args = SimpleNamespace(file=source, output=self.root / "nested/deep/out.html")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(args.output.resolve(), reports.cmd_literature(args))
        (self.root / "alias").symlink_to(self.root / "nested", target_is_directory=True)
        args.output = self.root / "alias/no/out.html"
        with self.assertRaises((ValueError, OSError)):
            reports.cmd_literature(args)
        self.assertFalse((self.root / "nested/no").exists())


class ReviewRecordTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def filled_record(self, referee_score="100"):
        template = (ROOT / "templates/quality-report.md").read_text()
        body = template.split("```markdown\n", 1)[1].split("```", 1)[0]
        body = (body.replace("[work covered by the reviews]", "Submission review")
                .replace("[specific version or hash under review]", "rev-3")
                .replace("[Commit, PR or Submission]", "Submission")
                .replace("[final or provisional]", "final")
                .replace("[score/100 if available]", "100/100")
                .replace("[PASSED, PENDING, BLOCKED or FAILED]", "PASSED")
                .replace("[List unresolved dependencies and blocking findings, or write None.]", "None."))
        row = next(line for line in body.splitlines() if line.startswith("| [component]"))
        rows = []
        for name, weight, points in ReviewStatusTests.COMPLETE:
            rows.append(f"| {name} | {weight} | Reader | rev-3 | run log | passed | {points} | final | passed | run.md | |")
        return bind(body.replace(row, "\n".join(rows)), self.root, "rev-3", referee_score, referee_score)

    def test_shipped_gate_round_trip_and_pending_evidence(self):
        template = self.filled_record()
        for original, replacement, state in [
            ("rev-3", "rev-3", "PASSED"),
            ("**Score status:** final", "**Score status:** provisional", "PENDING"),
            ("**Record version:** 2", "**Record version:** 3", "UNKNOWN"),
            ("**Record version:** 2", "**Record version:** 2\n**Record version:** 1", "UNKNOWN"),
            ("| run.md |", "| — |", "PENDING"),
            ("| run.md |", "| not reviewed |", "PENDING"),
            ("| final | passed |", "| provisional | passed |", "PENDING"),
            ("| rev-3 |", "| rev-2 |", "PENDING"),
            ("| passed | 100 |", "| FAIL | 100 |", "BLOCKED"),
            ("| passed | 100 |", "| STALE | 100 |", "STALE"),
            ("| passed | 100 |", "| PENDING | 100 |", "PENDING"),
            ("| passed | 100 |", "| [original verdict] | 100 |", "PENDING"),
            ("## Blocking issues\nNone.", "## Blocking issues: Replication failed", "BLOCKED"),
            ("| passed | 100 |", "| CRITICAL ERRORS | 100 |", "BLOCKED"),
            ("| 100 | final | passed |", "| 100 | final | stale |", "STALE"),
            ("| Literature |", "| Code |", "UNKNOWN"),
            ("| 10 | Reader", "| 99 | Reader", "UNKNOWN"),
        ]:
            with self.subTest(change=replacement):
                body = template.replace(original, replacement, 1)
                gate_record = dashboard.parse_quality_gate(body, root=self.root)
                self.assertEqual(state, dashboard.gate_status(gate_record))
                detail = rendered_data(reports.build_quality_gate_html(reports.parse_quality_gate(body, root=self.root)))
                self.assertEqual((state, "PASSED"), (detail["result"], detail["recorded_result"]))
                self.assertEqual(gate_record["components"], detail["review_record"]["components"])
                self.assertEqual("rev-3", detail["review_record"]["revision"])

    def test_exclusions_require_reasons_and_normalize_only_applicable_weights(self):
        body = self.filled_record()
        theory = next(line for line in body.splitlines() if line.startswith("| Formal theory |"))
        excluded = "| Formal theory | 20 | | | | | | | not_applicable | | Descriptive paper |"
        record = body.replace(theory, excluded)
        self.assertEqual("PASSED", dashboard.gate_status(dashboard.parse_quality_gate(record, root=self.root)))
        for invalid in [record.replace("Descriptive paper", "—"), body.replace(theory, ""),
                        record.replace("Replication / verification", "Other")]:
            self.assertNotEqual("PASSED", dashboard.gate_status(dashboard.parse_quality_gate(invalid, root=self.root)))

    def test_conflicting_columns_and_unavailable_reviews_never_validate(self):
        body = self.filled_record()
        conflicting = body.replace("**Record version:** 2", "**Score status:** provisional")
        self.assertEqual("PENDING", dashboard.gate_status(dashboard.parse_quality_gate(conflicting, root=self.root)))
        for name in ("Domain review", "Methods review", "Manuscript", "Code"):
            row = next(line for line in body.splitlines() if line.startswith(f"| {name} |"))
            invalid = body.replace(row, f"| {name} | | | | | | | | not_applicable | | No report available |")
            self.assertNotEqual("PASSED", dashboard.gate_status(dashboard.parse_quality_gate(invalid, root=self.root)))
        for column in ("Status", "State"):
            invalid = body.replace("| State |", f"| State | {column} |").replace(
                "| final | passed |", "| final | failed | passed |")
            self.assertEqual("UNKNOWN", dashboard.gate_status(dashboard.parse_quality_gate(invalid, root=self.root)))

    def test_strategy_score_must_match_categorical_verdict(self):
        body = self.filled_record("94").replace("run log | passed | 100", "run log | passed | 94")
        for name in ("Identification / strategy", "Replication / verification"):
            row = next(line for line in body.splitlines() if line.startswith(f"| {name} |"))
            body = body.replace(row, row.replace("94", "100"))
        body = body.replace("Aggregate: 100", "Aggregate: 95.5")
        self.assertEqual("PASSED", dashboard.gate_status(dashboard.parse_quality_gate(body, root=self.root)))
        row = next(line for line in body.splitlines() if line.startswith("| Identification / strategy |"))
        invalid = body.replace(row, row.replace("passed | 100", "MINOR ISSUES | 100"))
        self.assertEqual("BLOCKED", dashboard.gate_status(dashboard.parse_quality_gate(invalid, root=self.root)))

    def test_self_reported_aggregate_cannot_override_recalculation(self):
        low = [(n, w, 100 if n.startswith("Replication") else 90)
               for n, w, _ in ReviewStatusTests.COMPLETE]
        self.assertEqual("BLOCKED", gate("Submission", 99, low))
        self.assertEqual("PENDING", gate("PR", 100, [("Code", 15, 100)]))

    def test_warning_evidence_remains_visible_even_when_score_claims_final(self):
        body = ("# Code Audit -- Test\n**Score:** 97.5/100\n**Scope:** Full\n"
                "## Sanity Checks: PENDING\nW1 missing join log\n"
                "## Code Quality (12 categories)\n| Category | Status | Issues |\n"
                "|---|---|---|\n| Layout | passed | |\n| Inputs | pending | a \\| b |\n")
        data = reports.parse_code_audit(body)
        self.assertEqual((97.5, True), (data["score"], data["provisional"]))
        self.assertEqual(["", "a | b"], [row["issues"] for row in data["quality_matrix"]])
        html = reports.build_code_audit_html(data)
        self.assertIn("W1 missing join log", html)
        self.assertIn("97.5/100 (provisional)", html)
        self.assertNotIn(("PENDING", "pill-pass"), badges(html))

    def test_incomplete_checks_qualify_legacy_code_scores_and_strategy_history(self):
        for detail in ("## Sanity Checks\n- Units: FAIL — uncleaned",
                       "## Completion and Escalation\nPENDING lab data",
                       "## Numerical Discipline: FAIL\nNumerical flag W4"):
            body = "# Code Audit -- Test\n**Score:** 98/100\n" + detail
            html = reports.build_code_audit_html(reports.parse_code_audit(body))
            self.assertIn("98/100 (provisional)", html)
            self.assertIn(detail.splitlines()[-1], html)
        body = ("# Strategy Review: Test\n**Pending or N/A:** Replication log pending\n"
                "**Coverage and evidence:** strategy.md\n## Summary\n- **Overall assessment:** SOUND")
        html = reports.build_strategy_review_html(reports.parse_strategy_review(body))
        self.assertIn("Replication log pending", html)
        self.assertIn("strategy.md", html)
        self.assertNotIn("pill-pass", [style for _, style in badges(html)])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "quality_reports/strategy_review.md"
            path.parent.mkdir()
            path.write_text(body)
            self.assertIn("SOUND (provisional)", dashboard.build_history_panel(dashboard.scan_quality_reports(root)[0]))

    def test_explicit_failure_and_missing_required_work_override_positive_styling(self):
        code = reports.parse_code_audit("# Code Audit -- Test\n**Status:** FAILED\n**Score:** 98/100\n")
        html = reports.build_code_audit_html(code)
        self.assertEqual("FAILED", rendered_data(html)["status"])
        self.assertIn("98/100 (provisional)", html)
        body = ("# Strategy Review: Test\n**Pending or N/A:** Missing required data\n"
                "## Summary\n- **Overall assessment:** SOUND")
        data = reports.parse_strategy_review(body)
        self.assertTrue(data["provisional"])
        self.assertIn("Missing required data", reports.build_strategy_review_html(data))

    def test_fenced_examples_and_unknown_legacy_proximity(self):
        entry = DetailReportTests.ENTRY
        body = "```markdown\n" + entry + "```\n" + entry.replace("1 — Direct competitor", "5")
        parsed = reports.parse_literature(body)
        self.assertEqual(1, parsed["total"])
        self.assertIsNone(parsed["papers"][0]["proximity"])
        self.assertIn("5 (rank unresolved)", reports.build_literature_html(parsed))
        sample = "```\n- **Overall assessment:** SOUND\n```"
        rendered = reports.build_strategy_review_html(reports.parse_strategy_review(sample))
        self.assertNotIn("pill-pass", [style for _, style in badges(rendered)])

    def test_domain_only_and_explicit_output_collision(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            domain = root / "domain.md"
            domain.write_text("# Domain Referee Report\n## Recommendation: Accept\n")
            args = SimpleNamespace(files=[domain], output=root / "peer.html")
            with contextlib.redirect_stdout(io.StringIO()):
                page = reports.cmd_peer_review(args)
                self.assertEqual(page, reports.cmd_peer_review(args))
                data = rendered_data(page.read_text())
                self.assertFalse(data["decision"])
                self.assertIsNone(data["avg_score"])
                page.write_text("author notes")
                with self.assertRaises(ValueError):
                    reports.cmd_peer_review(args)
                self.assertEqual("author notes", page.read_text())
