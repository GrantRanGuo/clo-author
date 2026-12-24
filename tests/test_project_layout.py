"""Configured layout behavior; disposable files only, no production manuscript writes."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from framework.project_layout import DEFAULT, Layout, LayoutError, load_layout
from framework.runtime.context import Context
from framework.runtime.guard import check
import project_layout as cli
import promote
import overleaf_sync
import generate_dashboard as dashboard
import paper_coherence
import sync_adapters


def alternate_layout():
    value = copy.deepcopy(DEFAULT)
    value["manuscript"].update(directory="paper", figures="Figures", bibliography="paper/references.bib")
    return value


class LayoutTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="clo layout ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def put(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)
        return path

    def configure(self, value=None):
        self.put("project-layout.json", json.dumps(value or alternate_layout()))
        return load_layout(self.root)

    def capture(self, function, *args, **kwargs):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = function(*args, **kwargs)
        return code, out.getvalue(), err.getvalue()

    def test_absent_defaults_and_distribution_agree(self):
        self.assertEqual(DEFAULT, load_layout(self.root).config)
        self.assertEqual(DEFAULT, json.loads((ROOT / "framework/distribution/project-layout-defaults.json").read_text()))
        self.assertFalse((self.root / "project-layout.json").exists())

    def test_configured_paths_aliases_and_canonical_hash(self):
        layout = self.configure()
        self.assertEqual("paper/Figures", layout.paths()["figures"])
        for target in ("figures/result.pdf", "Figures/result.pdf", "paper/Figures/result.pdf"):
            self.assertEqual("Figures/result.pdf", layout.result_target(target))
        self.assertEqual("Figures/result (A).pdf", layout.result_target("figures/result (A).pdf"))
        sha = layout.fingerprint
        self.put("project-layout.json", json.dumps(alternate_layout(), indent=4, sort_keys=True))
        self.assertEqual(sha, load_layout(self.root).fingerprint)
        value = alternate_layout(); value["manuscript"]["talks"] = "presentations"
        self.assertNotEqual(sha, self.configure(value).fingerprint)

    def test_unsafe_schema_and_paths_refused(self):
        cases = []
        for key, value in (("directory", "../paper"), ("directory", "/tmp/paper"),
                           ("directory", "data/raw"), ("directory", "Explorations/paper"),
                           ("directory", ".git"), ("main", "-file.tex"), ("main", "x\n.tex"),
                           ("figures", "paper"), ("tables", "paper/generated"),
                           ("main", "figures/x.tex"), ("figures", "tables/nested"),
                           ("tables", "figures"), ("talks", "PROMOTIONS.md"),
                           ("bibliography", "data/private.bib"), ("bibliography", "paper/Figures/x.bib")):
            config = alternate_layout(); config["manuscript"][key] = value; cases.append(config)
        for version in (True, 2, "1"):
            config = alternate_layout(); config["schema_version"] = version; cases.append(config)
        config = alternate_layout(); config["unexpected"] = True; cases.append(config)
        config = alternate_layout(); del config["manuscript"]["figures"]; cases.append(config)
        config = alternate_layout(); config["manuscript"]["main"] = "references.bib/main.tex"; cases.append(config)
        for config in cases:
            with self.subTest(config=config), self.assertRaises(LayoutError):
                self.configure(config)
        for raw in ('{"schema_version":1,"schema_version":1}', '[]', '{bad'):
            self.put("project-layout.json", raw)
            with self.assertRaises(LayoutError):
                load_layout(self.root)

    def test_links_refused(self):
        path = self.put("source.json", json.dumps(alternate_layout()))
        config = self.root / "project-layout.json"
        config.symlink_to(path)
        with self.assertRaises(LayoutError): load_layout(self.root)
        config.unlink(); os.link(path, config)
        with self.assertRaises(LayoutError): load_layout(self.root)
        config.unlink(); self.configure()
        (self.root / "real").mkdir()
        (self.root / "paper").symlink_to(self.root / "real", target_is_directory=True)
        with self.assertRaises(LayoutError): load_layout(self.root)
        with self.assertRaises(LayoutError):
            sync_adapters.load_layout(self.root)
        inventory = sync_adapters.load_layout(self.root, validate_locations=False)
        self.assertEqual(alternate_layout(), inventory.config)

    def test_file_endpoints_must_be_files(self):
        self.configure()
        (self.root / "paper/main.tex").mkdir(parents=True)
        with self.assertRaisesRegex(LayoutError, "regular file"):
            load_layout(self.root)

    def test_config_swap_at_open_is_refused_even_for_inventory(self):
        self.configure()
        linked = self.put("replacement.json", json.dumps(alternate_layout()))
        original_open = os.open

        def swap(path, *args, **kwargs):
            if path == "project-layout.json":
                config = self.root / "project-layout.json"
                config.unlink()
                config.symlink_to(linked)
            return original_open(path, *args, **kwargs)

        with patch("framework.project_layout.os.open", side_effect=swap):
            with self.assertRaises(LayoutError):
                load_layout(self.root, validate_locations=False)

    def test_show_paths_from_an_existing_project_directory(self):
        layout = self.configure()
        folder = "paper/Talk files/seminar"
        (self.root / folder).mkdir(parents=True)
        args = ["--root", str(self.root), "show", "--relative-to"]
        code, output, errors = self.capture(cli.main, args + [folder])
        self.assertEqual(0, code, errors)
        report = json.loads(output)
        self.assertEqual(folder, report["relative_to"])
        self.assertEqual(layout.fingerprint, report["layout_sha256"])
        for key, value in layout.paths().items():
            self.assertEqual(self.root / value, (self.root / folder / report["paths"][key]).resolve())
        (self.root / "link").symlink_to(self.root / folder)
        self.put("paper/file.tex", "Text")
        for invalid in ("../outside", "missing", "/tmp", "link", "paper/file.tex"):
            with self.subTest(invalid=invalid):
                code, output, _ = self.capture(cli.main, args + [invalid])
                self.assertEqual((2, ""), (code, output))
        with patch.object(cli.subprocess, "run") as run:
            code, _, _ = self.capture(cli.main, ["--root", str(self.root), "compile", "--relative-to", folder])
            self.assertEqual(2, code)
            run.assert_not_called()

    def test_nested_and_spaced_paths_compile_without_shell(self):
        config = alternate_layout()
        config["manuscript"].update(directory="writing/working draft", main="draft.tex",
                                  figures="results/Figures", tables="results/Tables", talks="slides")
        self.configure(config)
        self.put("writing/working draft/draft.tex", "draft")
        self.put("writing/working draft/slides/talk.tex", "talk")
        with patch.object(cli.subprocess, "run") as run:
            run.return_value.returncode = 0
            self.assertEqual(0, cli.main(["--root", str(self.root), "compile"]))
            run.assert_called_once_with(["latexmk", "draft.tex"], cwd=self.root / "writing/working draft", check=False)
        code, output, _ = self.capture(cli.main, ["--root", str(self.root), "compile", "--talks", "--file", "talk.tex", "--dry-run"])
        self.assertEqual(0, code)
        self.assertEqual(str(self.root / "writing/working draft/slides"), json.loads(output)["cwd"])
        self.assertEqual(2, self.capture(cli.main, ["--root", str(self.root), "compile", "--file", "../escape.tex"])[0])

    def test_both_hosts_protect_configured_and_legacy_results(self):
        self.configure()
        for host in ("codex", "claude"):
            ctx = Context(self.root, self.root, host, "test-session")
            for name in ("paper/Figures/a.pdf", "paper/tables/a.tex", "paper/PROMOTIONS.md",
                         "manuscript/figures/a.pdf", "manuscript/tables/a.tex", "project-layout.json"):
                self.assertTrue(check({"tool_name": "Write", "tool_input": {"file_path": name}}, ctx), name)
            self.assertFalse(check({"tool_name": "Write", "tool_input": {"file_path": "paper/section.tex"}}, ctx))
            self.put("project-layout.json", "bad")
            self.assertTrue(check({"tool_name": "Write", "tool_input": {"file_path": "paper/section.tex"}}, ctx))
            self.configure()

    def test_promotion_round_trip_uses_existing_capitalized_ledger(self):
        self.configure()
        self.put("paper/PROMOTIONS.md", promote.HEADER + "\nExisting PI note.\n")
        source = self.put("explorations/example/output/result.pdf", "fixture figure")
        self.put("scripts/producer.py", "# fixture")
        args = ["add", str(source), "--as", "figures/result.pdf", "--reason", "fixture approval", "--script", "scripts/producer.py"]
        self.assertEqual(0, self.capture(promote.main, args, root=self.root)[0])
        self.assertEqual("fixture figure", (self.root / "paper/Figures/result.pdf").read_text())
        ledger = (self.root / "paper/PROMOTIONS.md").read_text()
        self.assertIn("Existing PI note.", ledger)
        self.assertIn("| Figures/result.pdf |", ledger)
        self.assertEqual(0, self.capture(promote.main, ["verify", "--strict"], root=self.root)[0])
        self.assertIn("Figures/result.pdf", self.capture(promote.main, ["list"], root=self.root)[1])
        self.assertEqual(0, self.capture(promote.main, ["revoke", "paper/Figures/result.pdf"], root=self.root)[0])
        self.assertFalse((self.root / "paper/Figures/result.pdf").exists())
        self.assertFalse((self.root / "manuscript").exists())
        self.assertEqual("fixture figure", source.read_text())

    def test_promotion_validated_layout_cannot_change(self):
        self.configure()
        self.put("explorations/example/output/result.tex", "fixture")
        argv = ["add", "explorations/example/output/result.tex", "--reason", "fixture"]
        description = promote.describe_operation(argv, self.root)
        config = alternate_layout(); config["manuscript"]["tables"] = "TablesNew"
        self.configure(config)
        with self.assertRaisesRegex(promote.Refused, "layout changed"):
            promote.run(promote.parse_args(argv), self.root, description)
        self.assertFalse((self.root / "paper").exists())

    def test_nested_result_paths_are_idempotent_and_verify(self):
        config = alternate_layout(); config["manuscript"].update(tables="tables/generated", figures="figures/generated")
        layout = self.configure(config)
        self.put("explorations/example/output/result.tex", "fixture")
        self.put("paper/PROMOTIONS.md", promote.HEADER)
        for value in ("tables/result.tex", "tables/generated/result.tex", "paper/tables/generated/result.tex"):
            target = layout.result_target(value)
            self.assertEqual("tables/generated/result.tex", target)
            self.assertEqual(target, layout.result_target(target))
        self.assertEqual(0, self.capture(promote.main, ["add", "explorations/example/output/result.tex", "--reason", "fixture"], root=self.root)[0])
        self.assertTrue((self.root / "paper/tables/generated/result.tex").is_file())
        self.assertEqual(0, self.capture(promote.main, ["verify"], root=self.root)[0])

    def test_overleaf_template_is_offline_and_uses_configured_paths(self):
        self.configure()
        self.put("PROJECT.md", "fixture")
        with patch.object(overleaf_sync.Sync, "connect", side_effect=AssertionError("network")):
            code, output, _ = self.capture(overleaf_sync.main, ["--root", str(self.root), "template"])
        self.assertEqual(0, code)
        self.assertEqual({"paper/main.tex": "main.tex", "paper/latexmkrc": "latexmkrc", "paper/references.bib": "references.bib"}, json.loads(output)["files"])
        self.assertFalse((self.root / ".clo-author").exists())
        layout = load_layout(self.root)
        self.assertTrue(layout.source_allowed("paper/Figures/a.pdf"))
        for name in ("manuscript/main.tex", "paper/TALKS/a.tex", "data/raw/private.bib", "paper/replication/a.tex"):
            self.assertFalse(layout.source_allowed(name), name)

    def test_dashboard_coherence_and_rule_scopes_follow_config(self):
        layout = self.configure()
        self.put("paper/main.tex", "\\input{sections/introduction}\n")
        self.put("paper/sections/introduction.tex", "Introduction text")
        self.put("paper/Figures/figure.pdf", "fixture")
        self.put("paper/tables/table.tex", "fixture")
        self.put("paper/references.bib", "@article{key, title={Title}}")
        self.assertEqual((1, 1), dashboard.scan_figures_tables(self.root))
        self.assertEqual(1, dashboard.scan_bibliography(self.root))
        self.assertEqual("sections/introduction.tex", dashboard.scan_sections(self.root)[0]["file"])
        code, output, _ = self.capture(paper_coherence.main, ["--root", str(self.root), "--json"])
        self.assertEqual(0, code)
        self.assertEqual("paper/main.tex", json.loads(output)["main"])
        body = '---\npaths:\n  - "manuscript/figures/**"\n  - "Bibliography_base.bib"\n---\nExample manuscript/figures/\n'
        rendered = sync_adapters.rule_scopes(body, layout)
        self.assertIn('"paper/Figures/**"', rendered)
        self.assertIn('"paper/references.bib"', rendered)
        self.assertIn("Example manuscript/figures/", rendered)


if __name__ == "__main__":
    unittest.main()
