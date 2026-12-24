"""Exercise the published referee template, coordinator command and editor contract."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import framework_package as package
from framework.referee_handoff import check_report
from framework.referee_scoring import load_registry


TEMPLATE = "framework/skills/review/templates/peer-review-v1.md"
REVISION = "manuscript/trial.md @ R17"
PAPER = "reduced-form"


def report(role, paper=PAPER):
    """Fill the actual template, including its exact headings and field labels."""
    body = (ROOT / TEMPLATE).read_text().split("```markdown\n")[1].split("```")[0]
    rubric = "domain" if role == "domain" else "methods/" + paper
    values = {"Reviewer": role + "-referee", "Assignment": "Reviewer 1, Journal of Finance, THEORY",
              "Date": "2026-12-22", "Paper": "A loan study", "Artifact / revision": REVISION,
              "Paper type": paper, "Rubric": rubric, "Review mode": "First round, closed packet",
              "Coverage and evidence": "Checked Table 1 against the four bank cells.",
              "Pending checks": "None", "Exclusions": "None", "Blocking findings": "None",
              "Score status": "final", "Recommendation": "Major Revisions"}
    body = body.replace("[Domain / Methods]", role.title())
    for label, value in values.items():
        body = re.sub(r"^\*\*" + re.escape(label) + r":\*\* .+$", f"**{label}:** {value}", body, flags=re.M)
    for index, (key, spec) in enumerate(load_registry()["rubrics"][rubric].items(), 1):
        body = body.replace(f"[id_{index}]", key).replace(f"[weight_{index}]", str(spec["weight"]))
        body = body.replace(f"[points_{index}]", "77.5" if index == 1 else "80")
    body = body.replace("[specific evidence and reasoning]", r"Table 1, columns A \| B.")
    body = body.replace("[Issue title]", "Inference").replace("[Evidence, consequence and suggested remedy]",
                                                             "No bank-level uncertainty estimate.")
    body = body.replace("[Specific evidence, test or analysis]", "Many more banks.")
    body = re.sub(r"^\[Assess .+$", "The headline comparison misstates the contrast.", body, flags=re.M)
    body = re.sub(r"^\[.*\]$", "None", body, flags=re.M)
    if role == "domain":
        return body + "\n## Missing Literature\nCase K.\n"
    return body + "\n## Sanity Check Results\nRate changes checked.\n\n## Technical Suggestions\nNone.\n"


class TemplateTests(unittest.TestCase):
    def test_all_paper_types_and_both_roles(self):
        for paper in ("reduced-form", "structural", "theory-only", "theory-empirics", "descriptive"):
            for role in ("domain", "methods"):
                with self.subTest(paper=paper, role=role):
                    original = report(role, paper)
                    self.assertNotIn("Overall Score", original)
                    self.assertNotIn("Weighted", original)
                    result = check_report(original, role, REVISION, paper)
                    self.assertTrue(result["checks_complete"])
                    self.assertEqual(result["recommendation"], "Major Revisions")
                    calc = result["calculation"]
                    self.assertIsNotNone(calc["score"])
                    self.assertEqual(calc["dimensions"][0]["score"], "77.5")
                    self.assertFalse(calc["comparisons"])

    def test_headline_subtotal_and_recommendation_stay_distinct(self):
        original = report("methods").replace("## Summary", "**Overall Score:** 80/100\n\n## Summary")
        original = original.replace("## Major Issues", "| **Weighted** | 100% | 79 | |\n\n## Major Issues")
        result = check_report(original, "methods", REVISION, PAPER)
        self.assertTrue(result["checks_complete"])
        self.assertEqual(result["recommendation"], "Major Revisions")
        calc = result["calculation"]
        self.assertEqual(calc["calculated_score"], "79.125")
        self.assertIsNone(calc["score"])
        self.assertTrue(calc["reconciliation_required"])
        self.assertTrue(calc["comparisons"]["reported"]["consequential"])
        self.assertFalse(calc["comparisons"]["subtotal"]["consequential"])

    def test_nonconsequential_error_corrected_without_changing_recommendation(self):
        text = report("domain").replace("Major Revisions", "Reject") + "\n## Score: 74/100\n"
        result = check_report(text, "domain", REVISION, PAPER)
        self.assertEqual(result["recommendation"], "Reject")
        self.assertEqual(result["calculation"]["score"], "79.25")
        self.assertTrue(result["calculation"]["warnings"])
        self.assertFalse(result["calculation"]["reconciliation_required"])

    def test_summary_truncation_ambiguous_fields_and_examples_are_inadequate(self):
        doc = report("domain")
        for invalid in ("Both referees recommend major revisions.", doc.split("## Major Issues")[0],
                        doc.split("## Missing Literature")[0], "```markdown\n" + doc + "```",
                        doc + "\n**Reviewer:** domain-referee\n", doc + "\n## Dimension Scores\n",
                        doc + "\n**Overall Score:** 80\n## Score: 95/100\n",
                        doc + "\n**score status**: provisional\n", doc + "\n## DIMENSION SCORES\n",
                        doc + "\n## Overall Score\n96/100\n", doc + "\n**Recommendation**\nAccept",
                        doc.replace("**Score status:** final", "**Score status:** failed"),
                        doc.replace("Checked Table 1 against the four bank cells.", "None"),
                        doc.replace("Checked Table 1 against the four bank cells.", "N/A"),
                        doc.replace(r"Table 1, columns A \| B.", "None"),
                        doc.replace("**Rubric version:** 1", "**Rubric version:** 2"),
                        doc.replace("**Rubric:** domain", "**Rubric:** methods/reduced-form"),
                        doc.replace("**Reviewer:** domain-referee", "**Reviewer:** methods-referee")):
            with self.assertRaises(ValueError):
                check_report(invalid, "domain", REVISION, PAPER)

    def test_invalid_or_absent_dimension_never_produces_a_score(self):
        doc = report("methods")
        for old, new in (("identification |", "estimation |"), ("35%", "25%"), ("77.5", "")):
            result = check_report(doc.replace(old, new), "methods", REVISION, PAPER)
            self.assertFalse(result["checks_complete"])
            self.assertTrue(result["calculation"]["reconciliation_required"])
            self.assertIsNone(result["calculation"]["score"])

    def test_incomplete_work_cannot_be_overruled_by_a_header(self):
        doc = report("domain")
        for old, new in (("checks:** None", "checks:** Need the loan file."),
                         ("Major Revisions", "Pending"), ("final", "provisional"), ("final", "stale")):
            result = check_report(doc.replace(old, new), "domain", REVISION, PAPER)
            self.assertFalse(result["checks_complete"])
            self.assertIsNone(result["calculation"]["score"])

    def test_supplementary_totals_and_quoted_examples(self):
        doc = report("domain") + "\n> **Score:** 95\n```\nSubtotal: 80\n```\n"
        self.assertEqual(check_report(doc, "domain", REVISION, PAPER)["calculation"]["comparisons"], {})
        doc += "**Weighted subtotal**: 80\n"
        calc = check_report(doc, "domain", REVISION, PAPER)["calculation"]
        self.assertTrue(calc["comparisons"]["subtotal"]["consequential"])
        self.assertIsNone(calc["score"])
        with self.assertRaises(ValueError):
            check_report(doc + "Subtotal: 80\n", "domain", REVISION, PAPER)

    def test_list_fields_cannot_hide_conflicting_evidence(self):
        doc = report("domain")
        for extra in ("- **Blocking findings:** Fatal", "+ **Score status:** stale",
                      "1. **Recommendation:** Reject", "* **Artifact / revision:** R16"):
            with self.assertRaises(ValueError):
                check_report(doc + "\n" + extra, "domain", REVISION, PAPER)
        calc = check_report(doc + "\n- **Overall Score:** 95/100", "domain", REVISION, PAPER)["calculation"]
        self.assertIsNone(calc["score"])
        self.assertTrue(calc["reconciliation_required"])

    def test_major_issues_need_completed_evidence_and_conditions(self):
        doc = report("domain")
        for old, new in (("Inference", "[Issue title]"), ("Many more banks.", ""),
                         (" — No bank-level uncertainty estimate.", ""),
                         ("No bank-level uncertainty estimate.", ""),
                         (" — No bank-level uncertainty estimate.", " – "),
                         ("Many more banks.", "[Specific evidence, test or analysis]"),
                         ("No bank-level uncertainty estimate.", "[Evidence, consequence and suggested remedy]"),
                         ("Many more banks.", "Many more banks.\n2. Another issue.")):
            with self.assertRaises(ValueError):
                check_report(doc.replace(old, new), "domain", REVISION, PAPER)
        clear = re.sub(r"## Major Issues.*?## Minor Issues", "## Major Issues\nNone\n## Minor Issues", doc, flags=re.S)
        self.assertTrue(check_report(clear, "domain", REVISION, PAPER)["checks_complete"])

    def test_blocker_can_support_an_editorial_judgment_but_never_a_clearance(self):
        doc = report("methods").replace("findings:** None", "findings:** Bundled interventions.")
        result = check_report(doc, "methods", REVISION, PAPER)
        self.assertTrue(result["checks_complete"])
        self.assertEqual(result["calculation"]["state"], "failed")
        self.assertIsNone(result["calculation"]["score"])
        result = check_report(doc.replace("checks:** None", "checks:** Missing data."), "methods",
                              REVISION, PAPER)
        self.assertFalse(result["checks_complete"])
        self.assertEqual(result["calculation"]["state"], "failed")


class HandoffTests(unittest.TestCase):
    """Run the coordinator in a relocated project with only its shipped dependencies."""

    @classmethod
    def setUpClass(cls):
        cls.files = package.load_release(ROOT)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="editor handoff ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        required = json.loads(self.files["framework/distribution.json"]["data"])["required_files"]
        for name in (TEMPLATE, "framework/referee_handoff.py", "framework/referee_scoring.py",
                     "framework/referee_rubrics.json", "framework/review_records.py"):
            self.assertIn(name, required)
            package.put(self.root, name, self.files[name])
        folder = Path("quality_reports/reviews")
        (self.root / folder).mkdir(parents=True)
        self.domain = folder / "domain_referee.md"
        self.methods = folder / "methods_referee.md"
        (self.root / self.domain).write_text(report("domain"))
        (self.root / self.methods).write_text(report("methods"))

    def run_pair(self, code, *, domain=None, methods=None, stdin=b"", revision=REVISION, remediation=False):
        run = subprocess.run([sys.executable, "-B", "-m", "framework.referee_handoff",
                              "--revision", revision, "--paper-type", PAPER,
                              "--domain", str(domain or self.domain), "--methods", str(methods or self.methods),
                              *(["--remediation"] if remediation else [])],
                             cwd=self.root, input=stdin, capture_output=True, timeout=10)
        self.assertEqual(run.returncode, code, run.stderr)
        if code == 1:
            self.assertIn(b"warning:", run.stderr)
        return json.loads(run.stdout) if run.stdout else {}, run.stderr.decode()

    def test_paired_calculation_is_read_only_with_distinct_sources(self):
        def inventory():
            return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

        before = inventory()
        data, warnings = self.run_pair(0)
        self.assertEqual(inventory(), before)
        self.assertEqual(warnings, "")
        self.assertEqual(data["revision"], REVISION)
        self.assertTrue(data["checks_complete"])
        for role, path, expected in (("domain", self.domain, "79.25"), ("methods", self.methods, "79.125")):
            item = data["reports"][role]
            self.assertEqual(item["source"], str(path))
            self.assertEqual(item["sha256"], sha256(before[self.root / path]).hexdigest())
            self.assertFalse(item["save_pending"])
            self.assertEqual(item["calculation"]["score"], expected)

    def test_unsaved_return_uses_raw_stdin_without_a_replacement_file(self):
        path = self.root / self.methods
        original = path.read_bytes().replace(b"Table 1", b"Table 1 $(touch injected)")
        path.unlink()
        data, _ = self.run_pair(0, methods="-", stdin=original)
        item = data["reports"]["methods"]
        self.assertTrue(data["checks_complete"])
        self.assertTrue(item["save_pending"])
        self.assertEqual(item["sha256"], sha256(original).hexdigest())
        self.assertEqual(list(path.parent.iterdir()), [self.root / self.domain])
        self.assertFalse((self.root / "injected").exists())
        data, _ = self.run_pair(1, methods="-", stdin=b"Full report: Accept")
        self.assertFalse(data["checks_complete"])
        _, warning = self.run_pair(2, domain="-", methods="-")
        self.assertIn("Only one report", warning)

    def test_missing_reviewer_wrong_role_type_and_revision_leave_synthesis_pending(self):
        for source in (None, report("domain"), report("methods", "structural"),
                       report("methods").replace("R17", "R16"), report("methods").replace("final", "pending")):
            path = self.root / self.methods
            if source is None:
                path.unlink()
            else:
                path.write_text(source)
            data, warning = self.run_pair(1)
            self.assertIn("methods warning:", warning)
            self.assertFalse(data["checks_complete"])
            self.assertFalse(data["reports"]["methods"]["checks_complete"])
            self.assertEqual(data["reports"]["domain"]["calculation"]["score"], "79.25")
        data, _ = self.run_pair(1, revision="manuscript/trial.md @ R18")
        self.assertTrue(all("error" in r for r in data["reports"].values()))

    def test_warning_reconciliation_and_separate_correction(self):
        original = self.root / self.methods
        original.write_text(report("methods") + "\n## Score: 80/100\n")
        data, warning = self.run_pair(1)
        self.assertIn("Reconcile reported", warning)
        self.assertTrue(data["checks_complete"])
        result = data["reports"]["methods"]["calculation"]
        self.assertTrue(result["reconciliation_required"])
        self.assertIsNone(result["score"])
        corrected = self.methods.with_name("corrected.md")
        (self.root / corrected).write_text(report("methods") + "\n## Score: 77/100\n")
        data, warning = self.run_pair(0, methods=corrected)
        self.assertIn("arithmetic mismatch", warning)
        self.assertEqual(data["reports"]["methods"]["calculation"]["score"], "79.125")
        self.assertTrue(original.read_text().endswith("## Score: 80/100\n"))

    def test_conflicting_titles_with_same_identifier_require_reconciliation(self):
        path = self.root / self.methods
        path.write_text(report("methods").replace("A loan study", "Another paper"))
        data, warning = self.run_pair(1)
        self.assertIn("Paper titles differ", warning)
        self.assertFalse(data["checks_complete"])
        for item in data["reports"].values():
            self.assertTrue(item["calculation"]["reconciliation_required"])
            self.assertIsNone(item["calculation"]["score"])
            self.assertIsNotNone(item["calculation"]["calculated_score"])
        path.write_text(report("methods").replace("A loan study", "A Loan   Study"))
        self.run_pair(0)

    def test_missing_calculator_input_fails_visibly_and_preserves_reports(self):
        (self.root / "framework/referee_rubrics.json").unlink()
        data, warning = self.run_pair(1)
        self.assertIn("referee_rubrics.json", warning)
        for role, item in data["reports"].items():
            self.assertTrue(item["reconciliation_required"])
            self.assertNotIn("calculation", item)
            self.assertEqual((self.root / getattr(self, role)).read_text(), report(role))

    def test_remediation_requires_current_round_labels_and_addenda(self):
        data, _ = self.run_pair(1, remediation=True)
        self.assertFalse(data["checks_complete"])
        for role in ("domain", "methods"):
            path = self.root / getattr(self, role)
            current = report(role).replace("First round", "Remediation round 2")
            path.write_text(current)
            data, _ = self.run_pair(1, remediation=True)
            self.assertFalse(data["reports"][role]["checks_complete"])
            path.write_text(current + "\n## R&R Mode Addendum\nPartially resolved. New Table 1. No new issues.")
        data, _ = self.run_pair(0, remediation=True)
        self.assertTrue(data["checks_complete"])
        data, _ = self.run_pair(1)
        self.assertFalse(data["checks_complete"])

    def test_read_only_scope_rejects_aliases_links_and_special_files(self):
        folder = self.root / self.methods.parent
        (folder / "alias.md").symlink_to(folder / self.methods.name)
        (folder.parent / "shortcut").symlink_to(folder, target_is_directory=True)
        os.mkfifo(folder / "pipe.md")
        extra = folder / "second.md"
        extra.write_text(report("methods"))
        os.link(extra, folder / "linked.md")
        for path in (self.root / self.methods, "quality_reports/../" + str(self.methods),
                     "quality_reports/shortcut/methods_referee.md", "manuscript/main.md",
                     self.methods.with_name("alias.md"), self.methods.with_name("linked.md"),
                     self.methods.with_name("pipe.md")):
            with self.subTest(path=path):
                data, _ = self.run_pair(1, methods=path)
                self.assertNotIn("sha256", data["reports"]["methods"])
                self.assertFalse(data["checks_complete"])

    def test_production_and_editor_instructions_share_the_published_format(self):
        for role in ("domain-referee", "methods-referee", "editor"):
            instructions = self.files[f"framework/agents/{role}.md"]["data"].decode()
            self.assertIn(TEMPLATE, instructions)
            self.assertNotIn("referee-report-template.md", instructions)
            if role != "editor":
                self.assertIn("framework/referee_rubrics.json", instructions)
                self.assertIn("Supply no overall score or weighted subtotal", instructions)
                self.assertIn("complete original Markdown verbatim", instructions)
            else:
                self.assertIn("Read both complete originals", instructions)
                self.assertIn("leave synthesis pending", instructions)
        workflow = self.files["framework/skills/review/workflow.md"]["data"].decode()
        self.assertIn("templates/peer-review-v1.md", workflow)
        self.assertEqual(workflow.count("-m framework.referee_handoff"), 1)
        self.assertIn("reconciliation with the original referee", workflow)
        letters = self.files["framework/skills/review/templates/disposition-pool.md"]["data"].decode()
        self.assertEqual(letters.count("**Calculation and evidence limits:**"), 2)
