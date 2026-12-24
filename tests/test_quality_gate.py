"""Exercise the readiness check against saved referee and verification reports."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_referee_handoff import PAPER, REVISION, ROOT, report
import generate_dashboard as dashboard
import generate_html_report as detail


def save_referee(root, role, points="100", *, paper=PAPER, revision=REVISION):
    """Fill the real report template. A recommendation is an independent judgment."""
    text = report(role, paper).replace(REVISION, revision).replace("77.5", "80")
    text = text.replace("| 80 |", f"| {points} |")
    path = root / f"quality_reports/reviews/{role}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def verification_report(revision):
    checks = ("build.log, exit 0", "run.log, exit 0", "integrity.log, approved outputs matched",
              "run.log, output revision matched", "inventory.md, all scripts accounted for",
              "environment.txt, dependencies checked", "sources.md, access terms reviewed",
              "replay.log, exit 0 and estimates matched", "outputs.csv, tables matched",
              "README.md, entry point checked")
    return (f"# Submission Verification Report\n**Report version:** 1\n**Mode:** submission\n"
            f"**Artifact / revision:** {revision}\n\n"
            "| Check | State | Evidence | Reason |\n|---|---|---|---|\n"
            + "".join(f"| {i} | passed | {evidence} | |\n" for i, evidence in enumerate(checks, 1)))


def bind(text, root, revision=REVISION, domain="100", methods="100"):
    fields = ["**Paper:** A loan study", f"**Paper type:** {PAPER}", "**Review round:** first"]
    for role, score in (("domain", domain), ("methods", methods)):
        path = save_referee(root, role, score, revision=revision)
        fields.append(f"**{role.title()} report SHA-256:** {sha256(path.read_bytes()).hexdigest()}")
        for line in text.splitlines():
            if line.lower().startswith(f"| {role} review |"):
                text = text.replace(line, f"| {role.title()} review | 12.5 | {role}-referee | {revision} "
                                    f"| referee report | Major Revisions | {score} | final | passed "
                                    f"| {path.relative_to(root)} | |")
    path = root / "quality_reports/verification_report.md"
    path.write_text(verification_report(revision))
    fields.append(f"**Verification report SHA-256:** {sha256(path.read_bytes()).hexdigest()}")
    row = next(line for line in text.splitlines() if line.startswith("| Replication / verification |"))
    text = text.replace(row, f"| Replication / verification | 5 | verifier | {revision} "
                        f"| submission audit | passed | 100 | final | passed | {path.relative_to(root)} | |")
    if "**Paper:** [assigned title]" in text:
        for field in fields:
            placeholder = next(line for line in text.splitlines() if line.startswith(field.split(":", 1)[0] + ":"))
            text = text.replace(placeholder, field)
        return text
    return text.replace("**Gate requested:", "\n".join(fields) + "\n**Gate requested:")


def scorecard(root):
    names = [("Literature", 10), ("Data", 10), ("Identification / strategy", 25),
             ("Code", 15), ("Domain review", 12.5), ("Methods review", 12.5),
             ("Manuscript", 10), ("Replication / verification", 5)]
    body = f"""# Quality Gate Summary
**Record version:** 2
**Scope:** Research submission
**Artifact / revision:** {REVISION}
**Gate requested:** Submission
**Score status:** final
## Weighted Aggregate: 97.5/100
## Gate Result: PASSED

| Component | Weight | Reviewer | Artifact / revision | Applicable check | Verdict | Score | Score status | State | Evidence | Reason |
|---|---:|---|---|---|---|---:|---|---|---|---|
| Formal theory | 20 | | | | | | | not_applicable | | Empirical study without formal results |
"""
    for name, weight in names:
        verdict = "SOUND" if name == "Identification / strategy" else "passed"
        body += (f"| {name} | {weight} | Reviewer | {REVISION} | required checks | {verdict} | "
                 "100 | final | passed | run.md | |\n")
    return bind(body + "\n## Blocking issues\nNone.\n", root, methods="80")


def embedded(html):
    return json.loads(html.split('id="report-data">', 1)[1].split("</script>", 1)[0])


class QualityGateTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix="gate project ")
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.file = self.root / "quality_reports/quality_gate.md"
        self.body = scorecard(self.root)
        self.file.write_text(self.body)
        self.methods = self.root / "quality_reports/reviews/methods.md"
        self.domain = self.methods.with_name("domain.md")
        self.verification = self.file.parent / "verification_report.md"

    def change(self, old, new, path=None):
        path = path or self.methods
        before = path.read_bytes()
        self.assertIn(old, before.decode())
        path.write_text(before.decode().replace(old, new))
        self.body = self.body.replace(sha256(before).hexdigest(), sha256(path.read_bytes()).hexdigest())
        self.file.write_text(self.body)

    def read(self):
        return dashboard.scan_quality_reports(self.root)[1]

    def state(self, body=None):
        if body is not None:
            self.file.write_text(body)
        return dashboard.gate_status(self.read())

    def run_gate(self, *, revision=REVISION, gate="submission", paper=PAPER, extra=()):
        cmd = [sys.executable, "-B", "-m", "framework.quality_gate", str(self.file.relative_to(self.root)),
               "--gate", gate, "--revision", revision, "--paper-type", paper, *extra]
        return subprocess.run(cmd, cwd=self.root, env=dict(os.environ, PYTHONPATH=str(ROOT)),
                              capture_output=True, text=True, timeout=10)

    def test_valid_eighty_and_independent_recommendation(self):
        self.assertEqual("PASSED", self.state())
        self.assertEqual("97.5", self.read()["assessment"]["calculated_aggregate"])
        self.assertNotEqual("PASSED", dashboard.gate_status(dashboard.parse_quality_gate(self.body)))

    def test_copied_eighty_cannot_hide_78_25(self):
        self.change("| identification | 35% | 80 |", "| identification | 35% | 75 |")
        self.assertEqual("BLOCKED", self.state())
        gate = self.read()
        self.assertEqual("PASSED", gate["recorded_result"])
        self.assertEqual("97.28125", gate["assessment"]["calculated_aggregate"])
        self.assertTrue(gate["assessment"]["reconciliation_required"])
        self.assertIn("78.25", dashboard.build_quality_panel(gate))

    def test_rounded_eighty_is_below_the_floor(self):
        self.change("| estimation | 25% | 80 |", "| estimation | 25% | 79 |")
        self.change("## Summary", "**Overall Score:** 80/100\n\n## Summary")
        self.assertEqual("BLOCKED", self.state())
        self.assertIn("79.75", dashboard.build_quality_panel(self.read()))

    def test_missing_and_modified_sources(self):
        self.methods.write_text(self.methods.read_text() + "\n")
        self.assertEqual("STALE", self.state())
        self.methods.unlink()
        self.assertEqual("PENDING", self.state())

    def assert_verification_views(self, expected):
        cli = self.run_gate()
        self.assertEqual(0 if expected == "PASSED" else 1, cli.returncode, cli.stderr)
        data = json.loads(cli.stdout)
        self.assertEqual(expected, data["result"], cli.stderr)
        assessment = data["review_record"]["assessment"]
        self.assertEqual("97.5" if expected == "PASSED" else None, assessment["calculated_aggregate"])
        overview = embedded(dashboard.build_dashboard(self.root))
        gate = detail.parse_quality_gate(self.file.read_text(), root=self.root)
        page = embedded(detail.build_quality_gate_html(gate))
        for record, key in ((overview, "gate_result"), (page, "result")):
            self.assertEqual((expected, "PASSED"), (record[key], record["recorded_result"]))
            self.assertEqual(assessment, record["review_record"]["assessment"])

    def test_verification_report_in_all_views(self):
        original = self.verification.read_bytes()
        self.assert_verification_views("PASSED")
        self.verification.unlink()
        self.assert_verification_views("PENDING")
        self.verification.write_bytes(original + b"\n")
        self.assert_verification_views("STALE")
        self.verification.write_bytes(original)
        self.assert_verification_views("PASSED")

        # Bind the modified bytes to isolate the report's content from its hash.
        card = self.body
        text = original.decode()
        row = next(line for line in text.splitlines() if line.startswith("| 8 |"))
        for old, new, expected in [
                (text, "Placeholder\n", "PENDING"),
                (REVISION, "R18", "STALE"),
                ("**Mode:** submission", "**Mode:** standard", "PENDING"),
                ("**Report version:** 1", "**Report version:** 2", "PENDING"),
                (row + "\n", "", "PENDING"),
                (row, row + "\n" + row, "PENDING"),
                (row, "| 8 | passed | | |", "PENDING"),
                (row, "| 8 | passed | [evidence] | |", "PENDING"),
                (row, "| 8 | pending | | Awaiting access |", "PENDING"),
                (row, "| 8 | failed | replay.log, estimates differ | |", "BLOCKED"),
                (row, "| 8 | passed | replay.log, exit 1 | |", "BLOCKED"),
                (row, "| 8 | passed | replay.log, replay failed | |", "BLOCKED"),
                (row, "| 8 | passed | FAILED | |", "BLOCKED"),
                (row, "| 8 | passed | replay.log, exit 0 and no missing results | |", "PASSED"),
                (row, "| 8 | not_applicable | | Only analytical results |", "PENDING"),
                (row, "| 8 | unexpected | replay.log | |", "PENDING")]:
            with self.subTest(replacement=new):
                self.verification.write_bytes(original)
                self.body = card
                self.change(old, new, self.verification)
                self.assert_verification_views(expected)

    def test_verification_binding_and_legacy_submission(self):
        digest = next(line for line in self.body.splitlines() if line.startswith("**Verification report SHA-256:"))
        legacy = self.body.replace("**Record version:** 2", "**Record version:** 1")
        example = self.file.parent / "plans/verification_report.md"
        example.parent.mkdir()
        example.write_bytes(self.verification.read_bytes())
        for case, body in [
                ("v1 with digest", legacy),
                ("v1", legacy.replace(digest, "")),
                ("no digest", self.body.replace(digest, "")),
                ("conflicting digest", self.body.replace(digest, digest + "\n**Verification report SHA-256:** abc")),
                ("wrong role", self.body.replace(" | verifier | ", " | Reviewer | ")),
                ("example path", self.body.replace("verification_report.md", "plans/verification_report.md"))]:
            with self.subTest(case=case):
                self.file.write_text(body)
                self.assert_verification_views("PENDING")
        self.file.write_text(self.body)
        self.change("| 8 | passed |", "| 8 | failed |", self.verification)
        self.methods.unlink()
        self.assert_verification_views("BLOCKED")

    def test_verification_exclusions_are_scoped_and_justified(self):
        original = self.verification.read_bytes()
        card = self.body
        for check, reason, expected in [
                (1, "Only analytical results", "PENDING"),
                (2, "Only analytical results", "PENDING"),
                (3, "Only analytical results", "PENDING"),
                (4, "Only analytical results", "PENDING"),
                (7, "", "PENDING"),
                (7, "Data access unavailable", "PENDING"),
                (7, "Synthetic observations generated entirely in the script", "PASSED")]:
            with self.subTest(check=check, reason=reason):
                self.body = card
                self.verification.write_bytes(original)
                row = next(line for line in original.decode().splitlines() if line.startswith(f"| {check} |"))
                self.change(row, f"| {check} | not_applicable | | {reason} |", self.verification)
                self.assert_verification_views(expected)

    def test_verification_cli_hashes_original_and_checks_scope(self):
        cmd = [sys.executable, "-B", "-m", "framework.verification_report",
               str(self.verification.relative_to(self.root)), "--revision", REVISION]
        original = self.verification.read_text()
        replay = next(line for line in original.splitlines() if line.startswith("| 8 |"))
        excluded = "| 8 | not_applicable | | Analytical proofs only |"
        for row, extra, expected in [
                (replay, [], "MATCHED"),
                ("| 8 | failed | replay.log, estimates differ | |", [], "BLOCKED"),
                (excluded, [], "PENDING"),
                (excluded, ["--noncomputational"], "MATCHED")]:
            with self.subTest(row=row, extra=extra):
                self.verification.write_text(original.replace(replay, row))
                before = self.verification.read_bytes()
                cli = subprocess.run(cmd + extra, cwd=self.root, env=dict(os.environ, PYTHONPATH=str(ROOT)),
                                     capture_output=True, text=True, timeout=10)
                self.assertEqual(0 if expected == "MATCHED" else 1, cli.returncode, cli.stderr)
                data = json.loads(cli.stdout)
                self.assertEqual(expected, data["state"], data["warnings"])
                self.assertEqual(sha256(before).hexdigest(), data["sha256"])
                self.assertEqual(before, self.verification.read_bytes())

    def test_report_cannot_claim_a_skipped_or_mismatched_replay(self):
        original = self.verification.read_text()
        row = next(line for line in original.splitlines() if line.startswith("| 8 |"))
        card = self.body
        for evidence, expected in [
                ("replay.log, exit 0, output mismatch", "BLOCKED"),
                ("Replay skipped", "PENDING"), ("replay stale", "PENDING"),
                ("replay.log, no failures, no mismatches", "PASSED")]:
            with self.subTest(evidence=evidence):
                self.verification.write_text(original)
                self.body = card
                self.change(row, f"| 8 | passed | {evidence} | |", self.verification)
                self.assert_verification_views(expected)

    def test_access_problems_cannot_become_exclusions(self):
        original = self.verification.read_text()
        row = next(line for line in original.splitlines() if line.startswith("| 7 |"))
        card = self.body
        for reason in ["[Data provenance]", "No data access", "Data access failed", "not provided",
                       "failed", "No dataset supplied", "Missing dataset", "Input files not supplied"]:
            with self.subTest(reason=reason):
                self.verification.write_text(original)
                self.body = card
                self.change(row, f"| 7 | not_applicable | | {reason} |", self.verification)
                self.assert_verification_views("PENDING")

    def exclude_computation(self, body, names):
        self.body = body
        for check in (2, 8):
            row = next(line for line in self.verification.read_text().splitlines()
                       if line.startswith(f"| {check} |"))
            self.change(row, f"| {check} | not_applicable | | Analytical proofs only |", self.verification)
        for name, weight in names:
            row = next(line for line in self.body.splitlines() if line.startswith(f"| {name} |"))
            self.body = self.body.replace(row, f"| {name} | {weight} | | | | | | | not_applicable | | Analytical proofs only |")
        return self.body

    def test_code_exclusion_alone_cannot_waive_replay(self):
        self.exclude_computation(self.body, [])
        code = next(line for line in self.body.splitlines() if line.startswith("| Code |"))
        for reason in ("not run", "Code failed", "Analytical proofs only"):
            body = self.body.replace(code, f"| Code | 15 | | | | | | | not_applicable | | {reason} |")
            self.assertNotEqual("PASSED", self.state(body.replace("97.5/100", "97.0588235/100")))
            self.assertIsNone(self.read()["assessment"]["calculated_aggregate"])

    def test_empirical_paper_cannot_skip_replay_by_excluding_code_and_data(self):
        body = self.exclude_computation(self.body, [("Code", 15), ("Data", 10)])
        self.file.write_text(body.replace("97.5/100", "96.66667/100"))
        self.assert_verification_views("PENDING")

    def test_verification_template_needs_completed_evidence(self):
        template = ROOT / "framework/skills/submit/templates/verification-report.md"
        source = template.read_text().split("```markdown\n")[1].split("```")[0]
        filled = source.replace("[exact revision]", REVISION)
        for row in verification_report(REVISION).splitlines():
            if row.startswith("| ") and row[2].isdigit():
                original = next(line for line in filled.splitlines() if line.startswith(row.partition("passed")[0]))
                filled = filled.replace(original, row)
        self.change(self.verification.read_text(), source, self.verification)
        self.assert_verification_views("PENDING")
        self.change(source, filled, self.verification)
        self.assert_verification_views("PASSED")

    def test_same_band_correction_updates_aggregate_and_warns(self):
        self.change("| 80 |", "| 81 |")
        self.change("## Summary", "**Overall Score:** 82/100\n\n## Summary")
        gate = self.read()
        assessment = gate["assessment"]
        self.assertEqual(("PASSED", "97.625", False),
                         (assessment["state"], assessment["calculated_aggregate"],
                          assessment["reconciliation_required"]))
        cli = self.run_gate()
        self.assertEqual(0, cli.returncode, cli.stderr)
        self.assertEqual(assessment, json.loads(cli.stdout)["review_record"]["assessment"])
        for message in ("Reported 82 differs", "Scorecard 80 differs", "97.625"):
            self.assertIn(message, cli.stderr)
            self.assertIn(message, dashboard.build_quality_panel(gate))

    def test_floor_and_band_reconciliation_works_in_both_directions(self):
        self.change("| 80 |", "| 90 |")
        self.assertEqual("PENDING", self.state())
        self.assertTrue(self.read()["assessment"]["reconciliation_required"])
        self.change("| 90 |", "| 89.99999999999999999999999 |")
        card = self.body.replace("Revisions | 80", "Revisions | 90").replace("97.5/100", "98.75/100")
        self.assertEqual("PENDING", self.state(card))
        self.assertEqual("BLOCKED", self.state(self.body.replace("Revisions | 80", "Revisions | 79.99")))

    def test_unrounded_individual_minimum(self):
        self.change("| 80 |", "| 79.9999999999999999999999999999999999 |")
        self.assertEqual("BLOCKED", self.state())
        self.assertIn("79.9999999999999999999999999999999999", dashboard.build_quality_panel(self.read()))

    def near_minimum(self, manuscript="95"):
        body = self.body.replace("97.5/100", "95/100")
        for name, value in [("Literature", "80"), ("Manuscript", manuscript)]:
            row = next(line for line in body.splitlines() if line.startswith(f"| {name} |"))
            body = body.replace(row, row.replace("100", value))
        return body

    def test_exact_submission_minimum_and_non_referee_decimal_precision(self):
        self.assertEqual("PASSED", self.state(self.near_minimum()))
        self.assertEqual("BLOCKED", self.state(self.near_minimum("94.9999999999999999999999")))
        self.assertEqual("BLOCKED", self.state(self.near_minimum().replace("95/100", "94.9999999999999999999/100")))
        self.assertEqual("UNKNOWN", self.state(self.near_minimum().replace("12.5 |", "12.50000000000000000001 |")))

    def test_correction_crossing_submission_threshold_requires_reconciliation(self):
        self.change("| 80 |", "| 80.25 |")
        self.assertNotEqual("PASSED", self.state(self.near_minimum("94.9")))
        self.assertTrue(self.read()["assessment"]["reconciliation_required"])
        self.assertEqual("95.02125", self.read()["assessment"]["calculated_aggregate"])
        self.change("## Summary", "**Overall Score:** 80\n\n## Summary")
        body = self.near_minimum("94.9").replace("Revisions | 80", "Revisions | 80.25")
        self.assertEqual("PENDING", self.state(body))
        self.assertTrue(self.read()["assessment"]["reconciliation_required"])

    def test_diagnostic_only_or_incomplete_returns_cannot_pass(self):
        before = self.methods.read_bytes()
        card = self.body
        for old, new in [
                ("First round", "Second round, remediation"),
                ("First round", "Round unknown"),
                ("Reviewer 1, Journal of Finance, THEORY", "Unknown"),
                ("Checked Table 1 against the four bank cells.", "Pending."),
                (r"Table 1, columns A \| B.", "Pending"),
                ("**Score status:** final", "**Score status:** provisional"),
                ("**Score status:** final", "**Score status:** stale"),
                ("**Pending checks:** None", "**Pending checks:** Verify sample"),
                ("**Blocking findings:** None", "**Blocking findings:** Missing data"),
                ("## Summary", "**Status:** Failed\n\n## Summary"),
                ("## Summary", "**Save status:** pending\n\n## Summary"),
                ("## Summary", "**File save: failed.**\n\n## Summary"),
                ("## Summary", "**Overall Score:** 79.99\n\n## Summary"),
                ("## Summary", "**Subtotal:** 91\n\n## Summary"),
                ("## Summary", "**Score:** 80\n**Score:** 80\n\n## Summary"),
                ("identification | 35%", "identification | 30%"),
                ("identification | 35%", "inference | 35%"),
                ("identification | 35% | 80", "identification | 35% | "),
                ("## Technical Suggestions", "## Other suggestions"),
                ("**Rubric version:** 1", "**Rubric version:** 0")]:
            with self.subTest(new=new):
                self.methods.write_bytes(before)
                self.body = card
                self.change(old, new)
                self.assertNotEqual("PASSED", self.state())
                self.assertTrue(self.read()["assessment"]["reconciliation_required"])

    def test_referee_identity_and_assignment(self):
        for old, new in [
                ("methods-referee", "domain-referee"),
                ("**Scope:**", "- **Artifact / revision:** R20\n**Scope:**"),
                ("**Scope:**", "1. **Gate requested:** Commit\n**Scope:**"),
                ("## Blocking issues\nNone.", "## Blocking issues\n"),
                ("**Scope:** Research submission", "**Scope:** Research \ufffdsubmission"),
                ("reviews/methods.md", "reviews/domain.md"),
                ("**Review round:** first", "**Review round:** remediation"),
                ("**Paper:** A loan study", "**Paper:** Another paper"),
                ("**Paper type:** reduced-form", "**Paper type:** structural"),
                ("**Methods report SHA-256:", "**Old hash:"),
                ("**Methods report SHA-256:", "**Methods report SHA-256:** abc\n**Methods report SHA-256:"),
                ("Major Revisions", "Accept"),
                (REVISION, "R18")]:
            with self.subTest(new=new):
                self.assertNotEqual("PASSED", self.state(self.body.replace(old, new)))
        self.change("A loan study", "A different study")
        self.assertNotEqual("PASSED", self.state())

    def test_legacy_final_headline_cannot_support_readiness(self):
        legacy = ("# Methods Referee Report\n**Overall score:** 80/100\n"
                  "**Score status:** final\n**Recommendation:** Major Revisions\n")
        self.change(self.methods.read_text(), legacy)
        self.assertEqual("PENDING", self.state())
        self.assertIn("Legacy report", dashboard.build_quality_panel(self.read()))

    def test_known_blocker_survives_a_missing_second_report(self):
        self.change("**Blocking findings:** None", "**Blocking findings:** Missing replication.", self.domain)
        self.methods.unlink()
        self.assertEqual("BLOCKED", self.state())

    def test_invalid_paths_and_bytes_fail_closed(self):
        original = self.methods.read_bytes()
        for path in (str(self.methods), "../" + self.methods.name, "quality_reports/../reviews/methods.md",
                     "quality_reports/demo/methods.md", "quality_reports/plans/methods.md",
                     "quality_reports/session_logs/methods.md", "quality_reports/data/mirror/methods.md"):
            with self.subTest(path=path):
                if path.startswith("quality_reports/") and ".." not in path:
                    target = self.root / path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(original)
                self.assertEqual("PENDING", self.state(self.body.replace("quality_reports/reviews/methods.md", path)))
        self.methods.write_bytes(b"\xff")
        self.assertNotEqual("PASSED", self.state(self.body))

    def test_links_and_special_reports_are_not_opened(self):
        other = self.root / "outside.md"
        self.methods.rename(other)
        self.methods.symlink_to(other)
        self.assertEqual("PENDING", self.state())
        self.methods.unlink()
        os.link(other, self.methods)
        self.assertEqual("PENDING", self.state())
        self.methods.unlink()
        alias = self.file.parent / "alias"
        alias.symlink_to(self.root, target_is_directory=True)
        self.assertEqual("PENDING", self.state(self.body.replace("reviews/methods.md", "alias/outside.md")))
        os.mkfifo(self.methods)
        self.file.write_text(self.body)
        self.assertEqual(1, self.run_gate().returncode)

    def test_cli_requires_current_assignment_and_preserves_artifacts(self):
        def inventory():
            return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.rglob("*") if p.is_file()}
        before = inventory()
        for options, expected in [({}, "PASSED"), ({"revision": "R18"}, "STALE"),
                                  ({"gate": "pr"}, "UNKNOWN"), ({"paper": "structural"}, "PENDING"),
                                  ({"extra": ("--remediation",)}, "PENDING")]:
            with self.subTest(options=options):
                cli = self.run_gate(**options)
                self.assertEqual(0 if expected == "PASSED" else 1, cli.returncode, cli.stderr)
                data = json.loads(cli.stdout)
                self.assertEqual(expected, data["result"])
                self.assertEqual(sha256(self.file.read_bytes()).hexdigest(), data["record_sha256"])
        self.assertEqual(before, inventory())

    def test_explicit_remediation_works(self):
        for path in (self.methods, self.domain):
            self.change("First round", "Remediation, checking first-round issues", path)
            self.change("## Summary", "## R&R Mode Addendum\nPrior concern tested.\n\n## Summary", path)
        self.file.write_text(self.body.replace("**Review round:** first", "**Review round:** remediation"))
        self.assertEqual(0, self.run_gate(extra=("--remediation",)).returncode)
        self.assertEqual(1, self.run_gate().returncode)

    def test_commit_pr_and_secondary_decisions(self):
        self.file.write_text(self.body + "\n## Decisions\nCommit gate: PASS\nPR gate: PASS\n")
        gate = self.read()
        self.assertEqual("PASSED", dashboard.gate_status(gate, "commit"))
        self.assertEqual("BLOCKED", dashboard.gate_status(gate, "pr"))
        self.methods.unlink()
        self.assertEqual("PENDING", dashboard.gate_status(self.read(), "commit"))
        self.verification.unlink()
        digest = next(line for line in self.body.splitlines() if line.startswith("**Verification report SHA-256:"))
        for gate in ("pr", "commit"):
            header = self.body.replace(digest, "").replace("Submission", gate).split("| Formal theory")[0]
            body = header + "\n".join(line for line in self.body.splitlines()
                                      if line.startswith(("| Code", "| Replication")))
            for version in ("1", "2"):
                with self.subTest(gate=gate, version=version):
                    self.assertEqual("PASSED", self.state(body.replace("**Record version:** 2",
                                                                      f"**Record version:** {version}")))
                    self.assertEqual(0, self.run_gate(gate=gate).returncode)
            row = next(line for line in self.body.splitlines() if line.startswith("| Methods review"))
            row = row.replace("Methods review", "Methods referee").replace("Major Revisions | 80", "passed | 100")
            self.assertNotEqual("PASSED", self.state(body + "\n" + row))
            for reviewer in ("Methods  Referee", "methods-referee (Reviewer 1)"):
                custom = row.replace("Methods referee", "Technical review").replace("methods-referee", reviewer)
                self.assertNotEqual("PASSED", self.state(body + "\n" + custom))

    def test_dashboard_detail_and_cli_agree_on_saved_evidence(self):
        for expected in ("PASSED", "BLOCKED"):
            if expected == "BLOCKED":
                self.change("| identification | 35% | 80 |", "| identification | 35% | 75 |")
            self.file.write_text(self.body + "\n## Passing Components\n### Example\nConfirmed\n"
                                 "\n## Recommended Action\nSubmit immediately\n")
            cli = self.run_gate()
            self.assertEqual(0 if expected == "PASSED" else 1, cli.returncode)
            data = json.loads(cli.stdout)
            dashboard_html = dashboard.build_dashboard(self.root)
            out = self.root / f"{expected}.html"
            cmd = [sys.executable, "-B", str(ROOT / "scripts/generate_html_report.py"),
                   "quality-gate", str(self.file), "--output", str(out)]
            subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True)
            detail_html = out.read_text()
            for page, key in ((dashboard_html, "gate_result"), (detail_html, "result")):
                record = embedded(page)
                self.assertEqual((expected, "PASSED"), (record[key], record["recorded_result"]))
                self.assertEqual(data["review_record"]["assessment"], record["review_record"]["assessment"])
                if expected == "BLOCKED":
                    self.assertIn("Reconciliation required", page)
                    self.assertIn("78.25", page)
                    self.assertNotIn("pill pill-pass", page.split('<section id="quality">')[1].split("</section>")[0])
            self.assertEqual(expected == "PASSED", "Submit immediately" in detail_html.split("<body>")[1].split('<div class="page">')[-1])


    def test_whole_number_rounding_of_one_subtotal_can_change_readiness(self):
        self.change("| 100 |", "| 99.49 |", self.domain)
        self.change("## Summary", "**Weighted subtotal:** 99/100\n\n## Summary", self.domain)
        row = next(line for line in self.body.splitlines() if line.startswith("| Code |"))
        body = self.body.replace(row, row.replace("100", "84")).replace("97.5/100", "95.03625/100")
        self.assertEqual("PENDING", self.state(body.replace("Revisions | 100", "Revisions | 99.49")))
        self.assertTrue(self.read()["assessment"]["reconciliation_required"])
        self.assertEqual("95.03625", self.read()["assessment"]["calculated_aggregate"])
        self.assertIn("94.975", dashboard.build_quality_panel(self.read()))

    def test_history_and_embedded_fields_do_not_round_across_floors(self):
        value = "94.9999999999999999999999"
        self.file.write_text(self.near_minimum().replace("95/100", value + "/100")
                             .replace("Revisions | 80", "Revisions | 79.99999999999999999999"))
        page = dashboard.build_dashboard(self.root)
        data = embedded(page)
        self.assertIsNone(data["overall_score"])
        self.assertEqual("BLOCKED", data["gate_result"])
        methods = next(row for row in data["review_record"]["components"] if row["name"] == "Methods review")
        self.assertIsNone(methods["score"])
        self.assertIn(value + " (recorded)", page)
        self.assertIn("79.99999999999999999999/100", page)

    def test_nested_examples_and_corrupt_scorecards_cannot_pass_in_detail(self):
        nested = self.root / "quality_reports/examples/other-project"
        nested_body = scorecard(nested)
        demo = nested / "quality_reports/quality_gate.md"
        demo.write_text(nested_body)
        self.file.write_bytes(self.body.encode().replace(b"Research submission", b"Research\xffsubmission"))
        for raw in (self.file.read_bytes(), self.body.encode() + b"\n<!-- \xff -->\n"):
            self.file.write_bytes(raw)
            cli = self.run_gate()
            self.assertEqual(1, cli.returncode)
            self.assertEqual("UNKNOWN", json.loads(cli.stdout)["result"])
            self.assertEqual("UNKNOWN", self.state())
        alias = self.root / "QUALITY_REPORTS/examples/other-project/quality_reports/quality_gate.md"
        if not alias.exists():
            alias.parent.mkdir(parents=True)
            alias.write_text(scorecard(alias.parent.parent))
        for path in (self.file, demo, alias):
            cmd = [sys.executable, "-B", str(ROOT / "scripts/generate_html_report.py"), "quality-gate", str(path)]
            subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True)
            self.assertNotEqual("PASSED", embedded(path.with_suffix(".html").read_text())["result"])

    def test_referee_checks_accept_all_assigned_rubrics(self):
        for paper in ("reduced-form", "structural", "descriptive", "theory-only", "theory-empirics"):
            with self.subTest(paper=paper):
                body = scorecard(self.root).replace("**Paper type:** reduced-form", f"**Paper type:** {paper}")
                for role, path in (("domain", self.domain), ("methods", self.methods)):
                    previous = sha256(path.read_bytes()).hexdigest()
                    save_referee(self.root, role, "100" if role == "domain" else "80", paper=paper)
                    body = body.replace(previous, sha256(path.read_bytes()).hexdigest())
                if paper.startswith("theory"):
                    theory = next(line for line in body.splitlines() if line.startswith("| Formal theory |"))
                    active = f"| Formal theory | 20 | Reviewer | {REVISION} | proofs | passed | 97.5 | final | passed | run.md | |"
                    body = body.replace(theory, active)
                self.assertEqual("PASSED", self.state(body))
                self.assertEqual(0, self.run_gate(paper=paper).returncode)
                if paper == "theory-only":
                    body = self.exclude_computation(body, [("Code", 15), ("Data", 10)])
                    self.assertEqual("PASSED", self.state(body.replace("97.5/100", "96.842105/100")))
                    self.assertEqual(0, self.run_gate(paper=paper).returncode)

    def test_submit_requires_the_saved_gate_after_verification(self):
        workflow = (ROOT / "framework/skills/submit/workflow.md").read_text()
        self.assertLess(workflow.index("Run replication audit"), workflow.index("-m framework.quality_gate"))
        for phrase in ("--gate submission", "--revision", "--paper-type", "exit 0", "even without HTML"):
            self.assertIn(phrase, workflow)
        for path in ("framework/rules/quality.md", "framework/skills/submit/templates/submission-checklist.md"):
            self.assertIn("framework.quality_gate", (ROOT / path).read_text())

    def test_secondary_decisions_and_list_conflicts_are_enforced(self):
        for label in ("## Submission gate: FAILED", "- **Submission gate:** FAILED",
                      "1. **Submission gate:** PENDING", "- **Gate Result:** FAILED",
                      "- **Domain report SHA-256:** " + "0" * 64):
            with self.subTest(label=label):
                self.assertNotEqual("PASSED", self.state(self.body + "\n## Decisions\n" + label))
        self.change("First round", "First round, no prior remediation packet")
        self.assertEqual("PASSED", self.state())
