"""S3 exercises both generated pages, including the machine-readable records."""

import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from test_referee_handoff import report, REVISION
from scripts import generate_dashboard as dashboard, generate_html_report as peer


def embedded(page):
    return json.loads(page.split('id="report-data">', 1)[1].split("</script>", 1)[0])


def visible(page):
    return re.sub(r"<[^>]*>", "", page.split("</script>", 1)[1].split("<script", 1)[0])


def legacy(headline="15", subtotal="13.5", notes=False):
    lines = ["# Methods Referee Report", "**Paper type / design:** Reduced-form, DiD",
             "**Recommendation:** Reject", f"**Overall Score:** {headline}/100 (final)",
             "## Dimension scores", "| Dimension | Weight | Score |", "|---|---|---|",
             "| Identification | 35% | 10 |", "| Estimation | 25% | 15 |",
             "| Inference | 20% | 5 |", "| Robustness | 15% | 5 |", "| Replication | 5% | 90 |",
             f"| **Weighted** | 100% | **{subtotal}** |"]
    if notes:
        lines[5] += " Notes |"
        lines[6] += "---|"
        for i in range(7, len(lines)):
            lines[i] += r" A \| B |"
    return "\n".join(lines)


class ReaderTests(unittest.TestCase):
    def both(self, text, role="methods"):
        reader = getattr(peer, "parse_" + role + "_referee")
        record = reader(text)
        reviews = {s: record if role == s else None for s in ("domain", "methods")}
        page = peer.build_peer_review_html(**reviews, editorial=peer.parse_editorial_decision(""))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = "quality_reports/reviews/round.md"
            (root / path).parent.mkdir(parents=True)
            (root / path).write_text(text)
            history = dashboard.build_dashboard(root)
            self.assertEqual((root / path).read_text(), text)
        audit = record["score_audit"]
        self.assertEqual(embedded(page)["referee_scores"][role], audit)
        self.assertEqual(embedded(history)["referee_scores"][path], audit)
        self.assertIsNone(embedded(history)["gate_result"])
        self.assertFalse(embedded(page)["decision"])
        for view in (page, history):
            if audit["calculated_score"] is not None:
                self.assertIn(audit["calculated_score"], visible(view))
            if audit["reconciliation_required"]:
                self.assertIn("Reconciliation required", visible(view))
        return audit, page, history

    def test_current_reports_all_rubrics_and_no_peer_average(self):
        for paper in ("reduced-form", "structural", "theory-only", "theory-empirics", "descriptive"):
            for role in ("domain", "methods"):
                with self.subTest(paper=paper, role=role):
                    audit, page, history = self.both(report(role, paper), role)
                    self.assertEqual(audit["state"], "calculated")
                    self.assertEqual(audit["dimensions"][0]["score"], "77.5")
                    self.assertEqual(audit["score"], audit["calculated_score"])
                    self.assertIn("77.5", visible(page))
                    self.assertIn("A | B", visible(page))
                    self.assertIn(REVISION, visible(history))
                    self.assertIsNone(embedded(page)["avg_score"])
                    self.assertNotIn("Mean of reported scores", visible(page))

    def test_correct_with_warning_unless_consequential(self):
        doc = report("methods")
        for printed, final in (("77", "79.125"), ("80", None)):
            text = doc + f"\n**Overall Score:** {printed}/100"
            audit, page, history = self.both(text)
            self.assertEqual(audit["score"], final)
            self.assertEqual(audit["recommendation"], "Major Revisions")
            self.assertEqual(audit["comparisons"]["reported"]["difference"],
                             "0.875" if final is None else "-2.125")
            for view in (page, history):
                self.assertIn("arithmetic mismatch", visible(view))
                self.assertIn(printed, visible(view))
            if final is None:
                self.assertIsNone(embedded(page)["methods_score"])

    def test_rounded_boundary_and_subtotal_both_survive(self):
        doc = report("methods").replace("77.5", "79.75").replace(" 80 |", " 79.75 |")
        doc = doc.replace("## Major Issues", "| **Weighted** | 100% | 79.75 | |\n\n## Major Issues")
        audit, page, history = self.both(doc + "\n## Score: 80/100")
        self.assertEqual(audit["calculated_score"], "79.75")
        self.assertIsNone(audit["score"])
        self.assertEqual(audit["comparisons"]["reported"]["kind"], "rounded")
        self.assertEqual(audit["comparisons"]["subtotal"]["value"], "79.75")
        for view in (page, history):
            self.assertIn("Subtotal", visible(view))
            self.assertIn("0.25", visible(view))

    def test_zero_missing_and_invalid_do_not_converge(self):
        doc = report("domain").replace(" 80 |", " 0 |").replace("77.5", "0")
        audit, page, _ = self.both(doc, "domain")
        self.assertEqual(audit["score"], "0")
        self.assertEqual(embedded(page)["domain_score"], 0)
        for replacement in ("", "-1", "100.1", "99 trailing text"):
            audit, _, _ = self.both(doc.replace(" 0 |", f" {replacement} |", 1), "domain")
            self.assertIsNone(audit["calculated_score"])
            self.assertIsNone(audit["score"])
            self.assertTrue(audit["reconciliation_required"])

    def test_provisional_failed_and_stale_never_show_usable_numbers(self):
        doc = report("methods")
        for old, new, state in [("final", "stale", "stale"), ("final", "provisional", "provisional"),
                                ("checks:** None", "checks:** Need logs", "pending"),
                                ("findings:** None", "findings:** Confounded", "failed")]:
            audit, page, history = self.both(doc.replace(old, new))
            self.assertEqual(audit["state"], state)
            self.assertIsNone(audit["score"])
            self.assertEqual(audit["calculated_score"], "79.125")
            for view in (page, history):
                self.assertIn("withheld", visible(view).lower())
                self.assertIn(state, visible(view).lower())
                if "None" in old:
                    self.assertIn(new.split("** ")[1], visible(view))

    def test_no_fallback_from_damaged_current_reports(self):
        doc = report("methods")
        for changed in (doc.replace("version:** 1", "version:** 2"), doc.replace("35%", "36%"),
                        doc.replace("inference |", "estimation |"), doc.split("## Major Issues")[0],
                        doc + "\n- **Recommendation:** Accept", doc + "\n**Score:** 93/100"):
            audit, _, _ = self.both(changed + "\n**Score:** 95/100")
            self.assertIsNone(audit["score"])
            self.assertTrue(audit["reconciliation_required"])

    def test_legacy_three_and_four_columns_and_extra_table(self):
        for notes in (False, True):
            doc = legacy(notes=notes) + "\n\n## Results\n| North | 5% | 55 | Other |"
            audit, page, history = self.both(doc)
            self.assertEqual(audit["calculated_score"], "13.5")
            self.assertEqual(audit["comparisons"]["reported"]["kind"], "mismatch")
            self.assertEqual(audit["comparisons"]["subtotal"]["kind"], "exact")
            self.assertIsNone(audit["score"])
            self.assertEqual(len(audit["dimensions"]), 5)
            for view in (page, history):
                self.assertIn("Legacy", visible(view))
                self.assertIn("15", visible(view))

    def test_legacy_variants_and_unambiguous_inline_rows(self):
        doc = legacy().split("**Overall Score:")[0]
        inline = ("**Score:** 19/100, final (identification 10, estimation 20, inference 5, "
                  "robustness 5, replication 80)")
        audit, _, _ = self.both(doc + inline)
        self.assertEqual(audit["calculated_score"], "14.25")
        self.assertTrue(any("weight" in w.lower() for w in audit["warnings"]))
        across = ("**Recommendation:** Reject | **Score:** 11/100 (final)\n"
                  "| Identification 35% | Estimation 25% | Inference 20% | Robustness 15% | Replication 5% |\n"
                  "|---|---|---|---|---|\n| 10 | 15 | 5 | 0 | 60 |\n"
                  "**Score arithmetic:** weighted sum = 11.25, reported as 11.")
        audit, _, _ = self.both(doc.split("**Recommendation")[0] + across)
        self.assertEqual(audit["calculated_score"], "11.25")
        self.assertEqual(audit["comparisons"]["subtotal"]["kind"], "exact")
        text = doc.split("**Recommendation")[0] + across
        for sep in ("\t", "\u00a0"):
            audit, _, _ = self.both(text.replace("Identification 35%", "Identification" + sep + "35%"))
            self.assertEqual(audit["calculated_score"], "11.25")
        for bad in (text.replace("|---|---|---|---|---|", "|---|"),
                    text.replace("60 |\n", "60 |\n| 100 | 100 | 100 | 100 | 100 |\n"),
                    text.replace("60 |\n", "60 |\n100 | 100 | 100 | 100 | 100\n")):
            audit, _, _ = self.both(bad)
            self.assertTrue(audit["reconciliation_required"])
            self.assertIsNone(audit["calculated_score"])

    def test_legacy_conflicts_cannot_supply_a_score(self):
        for bad in [legacy() + "\n**Score:** 90/100", legacy().replace("35%", "30%"),
                    legacy().replace("Inference |", "Estimation |"), legacy().replace("Reduced-form", "Unknown"),
                    legacy().replace(" 10 |", " |"), legacy().replace(" 10 |", " -10 |")]:
            audit, _, _ = self.both(bad)
            self.assertIsNone(audit["score"])
            self.assertTrue(audit["reconciliation_required"])

    def test_extra_status_flags_cannot_restore_a_final_score(self):
        for flag in ("**Status:** stale", "**Status:** Failed", "**Pending or N/A:** unresolved estimates",
                     "**Provisional:** True"):
            audit, _, _ = self.both(report("methods") + "\n" + flag)
            self.assertTrue(audit["reconciliation_required"])
            self.assertIsNone(audit["score"])
            self.assertEqual(audit["calculated_score"], "79.125")

    def test_additional_claims_and_malformed_tables_never_become_final(self):
        doc = report("methods")
        for text in (doc + "\n**Score arithmetic:** weighted sum = 99, reported as 99.",
                     doc.replace("bank cells.", "bank cells. | **Score:** 99/100"),
                     legacy("95").split("| **Weighted**")[0].replace(" 10 |", " 10 | EXTRA |")):
            audit, page, _ = self.both(text)
            self.assertTrue(audit["reconciliation_required"])
            self.assertIsNone(audit["score"])
            self.assertIsNone(embedded(page)["methods_score"])
            self.assertIsNone(embedded(page)["avg_score"])

    def test_plain_fields_preserve_blocker_and_concern_text(self):
        doc = report("methods").replace("**Blocking findings:** None", "Blocking findings: Source missing")
        audit, page, history = self.both(doc)
        self.assertEqual(audit["state"], "failed")
        for view in (page, history):
            self.assertIn("Source missing", visible(view))

    def test_damaged_utf8_withholds_only_the_affected_report(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            q = root / "quality_reports"
            q.mkdir()
            path = q / "methods_referee.md"
            path.write_bytes(report("methods").encode().replace(b"Checked", b"Check\xffed"))
            (q / "domain_referee.md").write_text(report("domain"))
            data = embedded(dashboard.build_dashboard(root))["referee_scores"]
            self.assertEqual(data["quality_reports/domain_referee.md"]["score"], "79.25")
            audit = data["quality_reports/methods_referee.md"]
            self.assertEqual(peer.parse_methods_referee(peer.read_report(path))["score_audit"], audit)
            self.assertIsNone(audit["score"])
            self.assertTrue(audit["reconciliation_required"])

    def test_headline_conflict_does_not_override_prior_identity(self):
        doc = legacy("80").replace("10 |", "79 |").replace("15 |", "79 |")
        doc = re.sub(r"(% \| )\d+ \|", r"\g<1>79.75 |", doc)
        audit, _, _ = self.both(doc)
        self.assertEqual(audit["calculated_score"], "79.75")
        self.assertTrue(audit["comparisons"]["reported"]["consequential"])
        self.assertTrue(audit["reconciliation_required"])

    def test_exact_precision_survives_compatibility_exports(self):
        points = "79.9999999999999999"
        doc = report("methods").replace("77.5", points).replace(" 80 |", f" {points} |")
        audit, page, history = self.both(doc)
        self.assertEqual(audit["score"], points)
        self.assertIsNone(embedded(page)["methods_score"])
        for view in (page, history):
            self.assertIn(points, visible(view))
            self.assertNotIn("80/100", visible(view))

    def test_conflicting_pair_does_not_publish_a_joint_decision(self):
        domain = peer.parse_domain_referee(report("domain"))
        editor = peer.parse_editorial_decision("# Editorial Decision\n**Decision:** Accept")
        variants = [report("methods").replace("R17", "R18"),
                    report("methods").replace("**Paper:** A loan study", "Paper: Another paper"),
                    report("methods").replace("**Paper:** A loan study", "- Paper: Another paper"),
                    report("methods", "structural"),
                    report("methods").replace("First round", "Remediation") + "\n## R&R Mode Addendum\nResolved at line 2."]
        for text in variants:
            page = peer.build_peer_review_html(domain, peer.parse_methods_referee(text), editor)
            data = embedded(page)
            self.assertFalse(data["decision"])
            self.assertTrue(data["pair_warning"])
            self.assertEqual(data["recorded_decision"], "Accept")
            self.assertIn("Unmatched editorial record", visible(page))
            for audit in data["referee_scores"].values():
                self.assertIsNone(audit["score"])
                self.assertTrue(audit["reconciliation_required"])
        self.assertEqual(domain["score_audit"]["score"], "79.25")
        self.assertEqual(editor["decision"], "Accept")

    def test_editorial_decision_and_original_caveats_remain_independent(self):
        editor = peer.parse_editorial_decision("# Editorial Decision\n**Decision:** Reject\n"
                                               "## Calculation and evidence limits\nNo external comparison.")
        doc = report("methods").replace("First round", "Remediation").replace("checks:** None", "checks:** None.")
        doc += "\n## R&R Mode Addendum\nPartially resolved at Table 4. No new concerns."
        method = peer.parse_methods_referee(doc.replace("findings:** None", "findings:** Confounded"))
        page = peer.build_peer_review_html(None, method, editor)
        self.assertEqual(embedded(page)["decision"], "Reject")
        self.assertEqual(embedded(page)["methods_recommendation"], "Major Revisions")
        self.assertIsNone(embedded(page)["methods_score"])
        for text in ("Confounded", "Partially resolved at Table 4", "Rate changes checked.", "No external comparison."):
            self.assertIn(text, visible(page))

    def test_escaped_text_and_quoted_examples_do_not_become_findings(self):
        doc = report("methods").replace("findings:** None", "findings:** </script><b>Unsafe</b>")
        doc += "\n> **Score:** 100\n```\n**Score:** 100\n```\n"
        audit, page, history = self.both(doc)
        self.assertFalse(audit["reported"])
        for view in (page, history):
            self.assertNotIn("</script><b>Unsafe", view)
            self.assertIn("&lt;b&gt;Unsafe", visible(view))
        bad = report("methods").replace("35%", '35"><img src=x>%')
        audit, page, _ = self.both(bad)
        self.assertIsNone(audit["score"])
        self.assertNotIn("<img src=x>", page)

    def test_legacy_headline_is_qualified_and_never_usable(self):
        doc = "# Domain Referee Report\n**Score:** 98/100\n**Recommendation:** Accept"
        audit, page, history = self.both(doc, "domain")
        self.assertEqual(embedded(page)["domain_score"], 98)
        self.assertIsNone(audit["score"])
        self.assertIsNone(audit["calculated_score"])
        for view in (page, history):
            self.assertIn("Legacy", visible(view))
            self.assertNotIn('class="pill pill-accept"', view)

    def test_history_keeps_files_separate_and_scorecard_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            q = root / "quality_reports"
            q.mkdir()
            (q / "quality_gate.md").write_text("# Quality Gate\n**Overall Score:** 97\n## Gate Result: PENDING\n")
            gate = dashboard.scan_quality_reports(root)[1]
            for i in range(18):
                (q / f"methods_referee_{i}.md").write_text(report("methods").replace("R17", f"rev-{i}."))
            records, latest = dashboard.scan_quality_reports(root)
            self.assertEqual(gate, latest)
            text = dashboard.build_history_panel(records)
            for i in range(18):
                self.assertIn(f"rev-{i}.", text)
            self.assertEqual(18, len(embedded(dashboard.build_dashboard(root))["referee_scores"]))

    def test_legacy_metadata_and_unsaved_original(self):
        doc = "**Save status: pending.** Report text follows.\n" + legacy()
        doc += "\n## Unusual Design Check\nOnly two banks."
        audit, page, history = self.both(doc)
        self.assertEqual(audit["save_status"], "pending")
        for view in (page, history):
            self.assertIn("pending or failed save", visible(view))
        self.assertIn("Only two banks.", visible(page))
        editor = peer.parse_editorial_decision("**Artifact / revision:** R17 | **Role:** Editor | **Date:** 2026-12-21")
        self.assertEqual((editor["revision"], editor["date"]), ("R17", "2026-12-21"))

    def test_dimension_bars_are_from_the_checked_section_only(self):
        doc = report("methods")
        doc = re.sub(r"^\|", "", doc, flags=re.M)
        doc += "\n## Appendix\n| Dimension | Weight | Score | Notes |\n|---|---|---|---|\n| identification | 35% | 100 | Extra |"
        audit, page, _ = self.both(doc)
        self.assertEqual(audit["score"], "79.125")
        self.assertEqual(page.count('class="score-bar-track"'), 5)
        self.assertNotIn("Extra", visible(page))

    def test_round_conflict_or_stale_report_cannot_imply_matching_acceptance(self):
        editorial = peer.parse_editorial_decision("# Editorial Decision\n**Decision:** Accept\n"
                                                  "**Round:** R&R (Round 2)\n**Reports:** domain save pending\n"
                                                  "## Remaining Concerns\nNew data needed.\n"
                                                  "## Decision Rationale\nResolved in the revision.")
        for status in ("final", "stale"):
            method = peer.parse_methods_referee(report("methods").replace("final", status))
            page = peer.build_peer_review_html(peer.parse_domain_referee(report("domain")), method, editorial)
            self.assertFalse(embedded(page)["decision"])
            self.assertEqual(embedded(page)["recorded_decision"], "Accept")
            for detail in ("domain save pending", "New data needed.", "Resolved in the revision."):
                self.assertIn(detail, visible(page))
            editorial["round"] = "First round"

    def test_dashboard_distinguishes_reference_copies_and_indented_headings(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for subfolder in ("plans", "specs", "templates", "examples", "session_logs", "reviews"):
                q = root / "quality_reports" / subfolder
                q.mkdir(parents=True)
                (q / "report.md").write_text("   " + report("methods"))
            scores = embedded(dashboard.build_dashboard(root))["referee_scores"]
            self.assertEqual(list(scores), ["quality_reports/reviews/report.md"])

    def test_unmatched_editor_metadata_retains_an_original_decision_separately(self):
        def revised(role):
            return report(role).replace("First round", "Remediation") + "\n## R&R Mode Addendum\nResolved in Table 3."
        for extra in ("**Round:** First round", "**Artifact / revision:** R19\n**Artifact / revision:** R20"):
            editor = peer.parse_editorial_decision("# Editorial Decision\n**Decision:** Accept\n" + extra)
            page = peer.build_peer_review_html(peer.parse_domain_referee(revised("domain")),
                                               peer.parse_methods_referee(revised("methods")), editor)
            self.assertFalse(embedded(page)["decision"])
            self.assertEqual(embedded(page)["recorded_decision"], "Accept")
            self.assertTrue(embedded(page)["pair_warning"])
