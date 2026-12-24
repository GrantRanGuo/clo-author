"""Exercise the real dashboard entrypoints against synthetic projects only."""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from fixture_copy import copy_test_framework

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import generate_dashboard as dashboard


class Page(HTMLParser):
    def __init__(self, output):
        super().__init__()
        self.data = {}
        self.capturing = False
        self.words = []
        self.feed(output.read_text())

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.capturing = dict(attrs).get("id") == "report-data"

    def handle_endtag(self, tag):
        if tag == "script":
            self.capturing = False

    def handle_data(self, data):
        if self.capturing:
            self.data = json.loads(data)
        else:
            self.words.append(data.strip())


def report(result="PASSED", score="98.5/100", component="passed", points="90/100"):
    return f"""# Quality Gate Summary
**Gate requested:** Submission
## Weighted Aggregate: {score}
## Gate Result: {result}

```
Commit gate (>= 80): PASS
PR gate (>= 90): PASS
Submission gate (>= 95): PASS
```

| Component | Weight | Agent | Score | Status | Reason |
|---|---:|---|---|---|---|
| Methods | 12.5% | Referee | {points} | {component} | |
| Theory | 20% | Reviewer | — | not_applicable | Descriptive study |
"""


class DashboardPreservationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="clo dashboard test ")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / "paper"
        self.root.mkdir()
        self.write("PROJECT.md", "**Project:** Local evidence\n")

    def write(self, name, text, mode=0o644):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(mode)
        return path

    def run_cli(self, *args, detail=False):
        name = "generate_html_report.py" if detail else "generate_dashboard.py"
        return subprocess.run([sys.executable, str(SCRIPTS / name), *args], cwd=self.root,
                              env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), capture_output=True,
                              text=True, timeout=10)

    def test_authored_legacy_and_edited_previews_are_immutable(self):
        original = self.write("project_dashboard.html", "<!-- hand-edited -->\r\n<h1>Authored research</h1>\r\n", 0o640)
        collision = self.write("project_dashboard.preview.html", "My prior custom preview.\n", 0o600)
        history = self.write("research_overview.html", "Original timeline\n")
        def snapshot(path):
            st = path.stat()
            return path.read_bytes(), stat.S_IMODE(st.st_mode), st.st_mtime_ns
        before = {p: snapshot(p) for p in (original, collision, history)}
        expected = self.root / "project_dashboard.preview-2.html"
        self.assertIn(str(expected), self.run_cli().stdout)
        self.assertEqual("Local evidence", Page(expected).data["project"])
        first = snapshot(expected)
        self.assertIn(str(expected), self.run_cli().stdout)
        self.assertEqual(first, snapshot(expected))
        with expected.open("a") as stream:
            stream.write("\n<!-- PI note -->")
        before[expected] = snapshot(expected)
        self.assertIn("project_dashboard.preview-3.html", self.run_cli().stdout)
        self.assertEqual(before, {p: snapshot(p) for p in before})

    def test_first_render_and_concurrent_exact_conflict(self):
        self.assertIn("project_dashboard.html", self.run_cli().stdout)
        path = self.root / "exact.html"
        def publish(value):
            try:
                dashboard.publish_dashboard(path, value, exact=True)
                return True
            except ValueError:
                return False
        pages = [f"<p>Different output {i}</p>"*3000 for i in range(8)]
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(publish, pages))
        self.assertEqual(1, sum(results))
        self.assertEqual(pages[results.index(True)], path.read_text())
        self.assertEqual(2, self.run_cli("--output", path).returncode)
        self.assertFalse(list(self.root.glob(".clo-dashboard-*")))

    def test_simultaneous_identical_refreshes_share_one_complete_preview(self):
        path = self.write("project_dashboard.html", "Authored page")
        html = dashboard.build_dashboard(self.root)
        with ThreadPoolExecutor(max_workers=8) as pool:
            outputs = list(pool.map(lambda _: dashboard.publish_dashboard(path, html), range(12)))
        preview = self.root / "project_dashboard.preview.html"
        self.assertEqual({preview}, set(outputs))
        self.assertEqual(html, preview.read_text())
        self.assertEqual("Authored page", path.read_text())
        self.assertEqual([preview], list(self.root.glob("*.preview*.html")))

    def test_output_symlinks_hardlinks_and_failed_publication_preserve_data(self):
        target = self.base / "sentinel"
        target.write_text("retained")
        for name, link in (("symlink.html", os.symlink), ("hardlink.html", os.link)):
            path = self.root / name
            link(target, path)
            self.assertEqual(2, self.run_cli("--output", path).returncode)
        (self.root / "unknown-parent").symlink_to(self.base, target_is_directory=True)
        self.assertEqual(2, self.run_cli("--output", "unknown-parent/escaped.html").returncode)
        self.assertFalse((self.base / "escaped.html").exists())
        self.assertEqual("retained", target.read_text())
        (self.root / "project_dashboard.html").symlink_to(self.base / "absent")
        before = self.run_cli()
        self.assertEqual(0, before.returncode, before.stderr)
        self.assertTrue((self.root / "project_dashboard.preview.html").is_file())
        with patch.object(os, "fsync", side_effect=OSError("simulated full disk")), self.assertRaises(OSError):
            dashboard.publish_dashboard(self.root / "failed.html", "new page")
        self.assertFalse((self.root / "failed.html").exists())
        self.assertFalse(list(self.root.glob(".clo-dashboard-*")))

    def test_both_views_render_recorded_states_and_nullable_scores(self):
        gate = self.write("quality_reports/quality_gate_current.md", "")
        for overall, data_score, status, points, expected in [
            ("PASSED", "98.5/100", "passed", "90/100", "PENDING"),
            ("BLOCKED", "99", "pending", "—", "BLOCKED"), ("passed", "99", "failed", "0/100", "BLOCKED"),
            ("passed", "99", "stale", "90", "STALE"), ("PENDING", "—", "pending", "—", "PENDING"),
            ("PASS", "—", "passed", "95", "UNKNOWN"), ("PASS", "101", "passed", "95", "UNKNOWN"),
            ("pass", "0/100", "passed", "90", "BLOCKED"),
            ("UNKNOWN", "99", "passed", "95", "UNKNOWN")]:
            with self.subTest(result=overall, aggregate=data_score, state=status):
                gate.write_text(report(overall, data_score, status, points))
                for detail in (False, True):
                    result = self.run_cli("quality-gate", gate, detail=True) if detail else self.run_cli()
                    self.assertEqual(0, result.returncode, result.stderr)
                    page = Page(Path(result.stdout.strip().split(": ", 1)[1]))
                    self.assertEqual(overall, page.data["recorded_result"])
                    self.assertEqual(expected, page.data["result" if detail else "gate_result"])
                    self.assertIn("12.5%", page.words)
                    self.assertIn("NOT APPLICABLE", page.words)
                    self.assertIn(expected, page.words)
                    if data_score in {"—", "101"}:
                        self.assertIsNone(page.data["overall" if detail else "overall_score"])
                        self.assertIn("Reported weighted aggregate: Not reported", page.words)

    def test_plans_demos_and_fenced_examples_cannot_supply_gate_evidence(self):
        self.write("quality_reports/demo/quality_gate.md", report())
        self.write("quality_reports/plans/quality_gate_rollout.md", report())
        self.assertIsNone(dashboard.scan_quality_reports(self.root)[1])
        self.write("quality_reports/quality_gate_latest.md",
                   "# Quality Gate Summary\n```md\n" + report() + "\n```\n## Gate Result: FAILED\n")
        _, gate = dashboard.scan_quality_reports(self.root)
        self.assertEqual("FAILED", dashboard.gate_status(gate))
        self.assertIsNone(gate["overall"])
        self.assertEqual([], gate["components"])
        newer = self.write("quality_reports/quality-gate-new.md", "# Quality Gate Summary\n## Gate Result: PENDING\n")
        os.utime(newer, (2_000_000_000, 2_000_000_000))
        self.assertEqual("PENDING", dashboard.scan_quality_reports(self.root)[1]["result"])

    def test_requested_decision_and_blockers_override_aggregate(self):
        text = report().replace("Submission gate (>= 95): PASS", "Submission gate (>= 95): FAIL")
        self.assertEqual("FAILED", dashboard.gate_status(dashboard.parse_quality_gate(text)))
        text = report().replace("Submission gate (>= 95): PASS", "Submission gate (>= 95): PASS IF VERIFIED")
        self.assertEqual("UNKNOWN", dashboard.gate_status(dashboard.parse_quality_gate(text)))
        self.assertEqual("BLOCKED", dashboard.gate_status(dashboard.parse_quality_gate(
            report()+"\n### Blocking issues\n- Required verification pending\n")))
        self.assertEqual("UNKNOWN", dashboard.gate_status(dashboard.parse_quality_gate(
            report().replace("Descriptive study", ""))))
        legacy = dashboard.parse_quality_gate(report()+"\n## Blocking issues\nNone.\n")
        self.assertEqual("PASSED", legacy["result"])
        self.assertEqual([], legacy["blocking"])
        self.assertEqual("PENDING", dashboard.gate_status(legacy))  # Missing verification and evidence

    def test_inventory_presence_does_not_establish_readiness(self):
        self.write("data/cleaned/failed_manifest.json", '{"error":true}')
        data = dashboard.scan_data(self.root)
        panel = dashboard.build_data_panel(data)
        self.assertIn("cleaned: 1 file", panel)
        self.assertIn("raw inventory unavailable", panel)
        self.assertNotIn("Analysis-Ready", panel)
        (self.root / "data/raw").mkdir()
        self.assertIn("raw: 0 files", dashboard.build_data_panel(dashboard.scan_data(self.root)))

    def test_quality_detail_preserves_authored_output_and_rejects_linked_input(self):
        md = self.write("reports/current.md", report().replace("# Quality Gate Summary", "# Quality Gate Summary\n**Date:** 2026-11-06"))
        out = self.write("reports/current.html", "Handwritten review", 0o640)
        result = self.run_cli("quality-gate", md, detail=True)
        self.assertIn("current.preview.html", result.stdout)
        self.assertEqual(2, self.run_cli("quality-gate", md, "--output", out, detail=True).returncode)
        self.assertEqual("Handwritten review", out.read_text())
        (self.root / "linked.md").symlink_to(md)
        self.assertEqual(2, self.run_cli("quality-gate", "linked.md", detail=True).returncode)

    def test_mirror_and_aliases_are_opaque(self):
        trap = self.base / "synthetic-forbidden"
        trap.mkdir()
        payload = trap / "evidence.tex"
        payload.write_text("UNREAD_SENTINEL")
        self.write("manuscript/main.tex", "\\input{../data/mirror/evidence}\n\\input{linked-file}")
        self.write("scripts/estimate.do", "* Estimate one equation\n")
        for name in ("data/mirror", "data/raw", "data/cleaned/linked", "scripts/alias",
                     "quality_reports/literature/alias", "quality_reports/plans", "manuscript/figures"):
            link = self.root / name
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(trap, target_is_directory=True)
        for name in ("manuscript/linked-file.tex", "data/cleaned/alias.csv", "scripts/alias.py", "Bibliography_base.bib"):
            (self.root / name).symlink_to(payload)
        original_scan = os.scandir
        def guard_scan(path):
            if isinstance(path, (str, Path)) and (Path(path) == trap or Path(path).resolve() == trap):
                self.fail("attempted to enumerate the synthetic mirror")
            return original_scan(path)
        with patch.object(os, "scandir", side_effect=guard_scan):
            html = dashboard.build_dashboard(self.root)
        self.assertNotIn("UNREAD_SENTINEL", html)
        self.assertNotIn("alias.csv", html)
        self.assertIn(">Stata</span>", html)
        self.assertEqual(2, self.run_cli("--project-root", self.root / "data/mirror").returncode)
        self.assertEqual(2, self.run_cli("--output", self.root / "data/mirror/new.html").returncode)
        self.assertEqual(["evidence.tex"], [p.name for p in trap.iterdir()])

    def test_current_template_escaped_pipes_and_explicit_table_decisions(self):
        text = (r"# Quality Report: Verification" + "\n**Gate requested:** Submission\n"
                "## Gate Result: PASSED\n## Weighted Aggregate: 99/100\n"
                "| Artifact / revision | Applicable check | State | Evidence |\n|---|---|---|---|\n"
                r"| change | Screen \| passed | failed | Evidence absent |" + "\n")
        self.write("quality_reports/quality_gate_2026-11-06.md", text)
        gate = dashboard.scan_quality_reports(self.root)[1]
        self.assertEqual("BLOCKED", dashboard.gate_status(gate))
        self.assertEqual("Screen | passed", gate["components"][0]["name"])
        explicit = report().replace("Submission gate (>= 95): PASS\n", "") + (
            "\n| Gate | Decision |\n|---|---|\n| Submission | FAILED |\n")
        self.assertEqual("FAILED", dashboard.gate_status(dashboard.parse_quality_gate(explicit)))

    def test_touching_older_report_does_not_hide_later_failure_or_break_nested_links(self):
        older = self.write("quality_reports/quality_gate_2024-05-01.md", report())
        newer = self.write("quality_reports/quality_gate_2026-11-01.md", report("FAILED"))
        os.utime(older, (2_000_000_000, 2_000_000_000))
        (self.root / "previews").mkdir()
        output = self.root / "previews/dashboard.html"
        result = self.run_cli("--output", output)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("FAILED", Page(output).data["gate_result"])
        self.assertIn('href="../quality_reports/' + newer.name + '"', output.read_text())

    def test_swapped_input_or_ancestor_link_is_never_read(self):
        path = self.write("scripts/example.do", "* local file\n")
        trap = self.base / "opaque"
        trap.mkdir()
        (trap / path.name).write_text("* PRIVATE_SENTINEL_OVERVIEW\n")
        real_list = dashboard.local_files
        def swapped(*args, **kwargs):
            files = real_list(*args, **kwargs)
            path.parent.rename(self.root / "original scripts")
            path.parent.symlink_to(trap, target_is_directory=True)
            return files
        with patch.object(dashboard, "local_files", side_effect=swapped):
            items = dashboard.scan_scripts(self.root)
        self.assertNotIn("PRIVATE_SENTINEL", repr(items))
        self.assertEqual("", dashboard.read_local_text(path))

    def test_case_variants_of_mirror_and_raw_are_excluded(self):
        self.write("DATA/MIRROR/hidden.tex", "PRIVATE_SENTINEL")
        self.write("manuscript/main.tex", "\\input{../DATA/MIRROR/hidden}")
        self.assertEqual([], dashboard.scan_sections(self.root))
        (self.root / "DATA/RAW").mkdir()
        result = self.run_cli("--output", self.root / "DATA/RAW/changed.html")
        self.assertEqual(2, result.returncode)
        self.assertFalse((self.root / "DATA/RAW/changed.html").exists())

    def test_framework_fixture_copy_prunes_links_and_mirror_by_name(self):
        self.write("framework/runtime/allowed.py", "# test\n")
        self.write("framework/mirror/sentinel", "synthetic")
        (self.root/"framework/alias").symlink_to(self.root/"framework/mirror", target_is_directory=True)
        (self.root/"framework/file-alias").symlink_to(self.root/"framework/mirror/sentinel")
        dest = self.base/"safe-copy"
        copy_test_framework(self.root, dest)
        self.assertEqual({"runtime", "runtime/allowed.py"}, {str(p.relative_to(dest)) for p in dest.rglob("*")})


if __name__ == "__main__":
    unittest.main()
