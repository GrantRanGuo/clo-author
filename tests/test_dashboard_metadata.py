"""Exercise dashboard metadata compatibility and research-language coverage."""

import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPT = REPOSITORY / "scripts/generate_dashboard.py"
SPEC = importlib.util.spec_from_file_location("generate_dashboard", SCRIPT)
dashboard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dashboard)


class DashboardMetadataTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="clo dashboard ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()

    def write(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_each_metadata_source_can_identify_a_project_from_nested_directory(self):
        for name in ("PROJECT.md", "AGENTS.md", "CLAUDE.md"):
            with self.subTest(name=name):
                project = self.root / name.removesuffix(".md")
                entry = self.write(
                    str(project.relative_to(self.root) / name),
                    "**Project:** Energy Finance\n**Institution:** Research Lab\n**Field:** Finance\n",
                )
                nested = project / "scripts" / "nested folder"
                nested.mkdir(parents=True)
                self.assertEqual(project, dashboard.find_project_root(nested))
                self.assertEqual(
                    {"title": "Energy Finance", "institution": "Research Lab", "field": "Finance", "status": {}},
                    dashboard.scan_metadata(entry.parent),
                )

    def test_project_metadata_wins_over_both_stale_host_views(self):
        for name, title in (("PROJECT.md", "Shared facts"), ("AGENTS.md", "Old Codex"),
                            ("CLAUDE.md", "Old Claude")):
            self.write(name, "**Project:** {}\n".format(title))
        self.assertEqual("Shared facts", dashboard.scan_metadata(self.root)["title"])

    def test_codex_fallback_wins_deterministically_when_both_host_views_exist(self):
        self.write("AGENTS.md", "**Project:** Codex fallback\n")
        self.write("CLAUDE.md", "**Project:** Claude fallback\n")
        self.assertEqual("Codex fallback", dashboard.scan_metadata(self.root)["title"])

    def test_project_source_is_not_blended_with_generated_fields(self):
        self.write("PROJECT.md", "**Project:**\n**Field:** Finance\n")
        self.write("AGENTS.md", "**Project:** Stale title\n**Institution:** Stale institution\n")
        metadata = dashboard.scan_metadata(self.root)
        self.assertEqual("", metadata["title"])
        self.assertEqual("", metadata["institution"])
        self.assertEqual("Finance", metadata["field"])

    def test_shared_root_takes_precedence_over_nested_agent_instructions(self):
        self.write("PROJECT.md", "**Project:** Shared root\n")
        self.write("scripts/AGENTS.md", "# Instructions for scripts\n")
        self.assertEqual(self.root, dashboard.find_project_root(self.root / "scripts"))

    def test_nearest_shared_project_root_wins(self):
        self.write("PROJECT.md", "**Project:** Outer project\n")
        self.write("nested/PROJECT.md", "**Project:** Inner project\n")
        nested = self.root / "nested" / "scripts"
        nested.mkdir()
        self.assertEqual(self.root / "nested", dashboard.find_project_root(nested))

    def test_nearest_host_fallback_wins_without_shared_metadata(self):
        self.write("AGENTS.md", "**Project:** Outer project\n")
        self.write("nested/CLAUDE.md", "**Project:** Inner project\n")
        nested = self.root / "nested" / "scripts"
        nested.mkdir()
        self.assertEqual(self.root / "nested", dashboard.find_project_root(nested))

    def test_no_metadata_retains_start_and_empty_metadata(self):
        self.assertEqual(self.root, dashboard.find_project_root(self.root))
        self.assertEqual({"title": "", "institution": "", "field": "", "status": {}},
                         dashboard.scan_metadata(self.root))

    def test_current_and_legacy_status_tables(self):
        for description in (False, True):
            with self.subTest(description=description):
                header = "| Component | File | Status |"
                separator = "|---|---|---|"
                row = "| Paper | `manuscript/main.tex` | [draft] |"
                if description:
                    header += " Description |"
                    separator += "---|"
                    row += " [Working draft] |"
                self.write("PROJECT.md", "\n".join((header, separator, row)))
                self.assertEqual(
                    {"Paper": {"file": "`manuscript/main.tex`", "status": "draft",
                               "description": "Working draft" if description else ""}},
                    dashboard.scan_metadata(self.root)["status"],
                )

    def test_stata_is_counted_in_recursive_script_inventory_and_code_panel(self):
        self.write("scripts/clean.py", "# Prepare panel data\n")
        self.write("scripts/supplement.R", "# Draw supplemental figure\n")
        self.write("scripts/simulate.jl", "# Simulate model moments\n")
        self.write("scripts/estimation/regress.do", "* Estimate the specified regression\n")
        self.write("scripts/estimation/robustness.DO", "// Check alternative specifications\n")
        self.write("scripts/generate_dashboard.py", "# Excluded utility\n")
        self.write("scripts/generate_html_report.py", "# Excluded utility\n")
        self.write("scripts/notes.txt", "Not a script\n")
        scripts = dashboard.scan_scripts(self.root)
        self.assertEqual(5, len(scripts))
        stata = {item["path"]: item for item in scripts if item["lang"] == "Stata"}
        self.assertEqual({"scripts/estimation/regress.do", "scripts/estimation/robustness.DO"}, set(stata))
        self.assertEqual("Estimate the specified regression", stata["scripts/estimation/regress.do"]["purpose"])
        panel = dashboard.build_code_panel(scripts)
        self.assertIn("5 scripts", panel)
        self.assertIn("Julia, Python, R, Stata", panel)
        self.assertIn("regress.do", panel)
        self.assertIn("<code>.do</code>", dashboard.build_code_panel([]))

    def test_cli_from_nested_directory_uses_project_title_and_counts_stata(self):
        self.write("PROJECT.md", "**Project:** Energy & Finance\n")
        self.write("CLAUDE.md", "**Project:** Stale generated title\n")
        self.write("scripts/estimate.do", "* Estimate baseline specification\n")
        nested = self.root / "scripts" / "nested folder"
        nested.mkdir()
        output = self.root / "dashboard preview.html"
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--output", str(output)], cwd=nested,
            capture_output=True, text=True, timeout=15, check=False,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        html = output.read_text(encoding="utf-8")
        self.assertIn("<title>Energy &amp; Finance — Dashboard</title>", html)
        match = re.search(r'<script type="application/json" id="report-data">(.*?)</script>', html)
        self.assertIsNotNone(match)
        data = json.loads(match.group(1))
        self.assertEqual("Energy & Finance", data["project"])
        self.assertEqual(1, data["scripts"])
        self.assertIn(">Stata</span>", html)


if __name__ == "__main__":
    unittest.main()
