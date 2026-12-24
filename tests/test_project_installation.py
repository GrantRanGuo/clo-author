"""First installation, legacy migration, successive updates, and failure boundaries."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import apply_clo_author as install
import framework_package as pkg
import project_integration as blocks
import upgrade_project as upgrade


class InstallationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="clo installation ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.source = self.root / "local release"
        for name, item in pkg.load_release(ROOT).items():
            self.write(self.source, name, item["data"], item["mode"])
        manifest = (ROOT / "scripts/scaffold_manifest.txt").read_bytes()
        self.write(self.source, "scripts/scaffold_manifest.txt", manifest)
        for origin in pkg.scaffold_sources(ROOT).values():
            self.write(self.source, origin, (ROOT / origin).read_bytes())
        self.project = self.root / "Existing Research"
        self.project.mkdir()
        self.write(self.project, "paper.tex", b"Existing scientific content.\n", 0o600)
        self.write(self.project, "inputs/raw.csv", b"original,input\n1,2\n", 0o600)
        self.write(self.project, "README.md", b"Existing project description.\n")
        self.write(self.project, "data/SOURCES.md", b"Existing source provenance.\n")
        self.write(self.project, "manuscript/PROMOTIONS.md", b"Existing promotion history.\n")
        self.write(self.project, ".git/HEAD", b"ref: refs/heads/research\n")
        self.write(self.project, ".codex/config.toml", b'model = "project-choice"\n')
        self.write(self.project, "AGENTS.md", b"# Local rules\r\nKeep existing project conventions.\r\n", 0o600)
        self.original = self.snapshot(self.project)
        self.counter = 0

    @staticmethod
    def write(root, name, data, mode=0o644):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(mode)
        return path

    @staticmethod
    def snapshot(root, recovery=False):
        return {p.relative_to(root).as_posix(): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mode & 0o777)
                for p in root.rglob("*") if p.is_file() and (recovery or ".clo-author/upgrades/" not in p.relative_to(root).as_posix())}

    def stage(self, target=None, **kwargs):
        self.counter += 1
        folder = self.root / ("review " + str(self.counter))
        plan = install.make_plan(self.source, target or self.project, folder, **kwargs)
        return plan, folder, pkg.digest((folder / "plan.json").read_bytes())

    def add_release_asset(self, name, data):
        self.write(self.source, name, data)
        manifest = self.source / "framework/distribution.json"
        release = json.loads(manifest.read_text())
        release["managed"].append(name)
        manifest.write_bytes(pkg.json_bytes(release))

    def apply(self, target=None, **kwargs):
        plan, folder, sha = self.stage(target, **kwargs)
        self.assertFalse(plan["conflicts"], plan["conflicts"])
        return install.apply_plan(folder / "plan.json", sha)

    def assert_preserved(self, originals=None):
        for name, record in (originals or self.original).items():
            if name == "AGENTS.md":
                continue
            self.assertEqual(record, self.snapshot(self.project)[name], name)

    def legacy_provenance_fixture(self):
        fixture = ROOT / "tests/fixtures/legacy-clo-author"
        manifest = json.loads((fixture / "fixture.json").read_text())
        for name, sha in manifest["sha256"].items():
            data = (fixture / name).read_bytes()
            self.assertEqual(sha, pkg.digest(data))
            self.write(self.project, name, data)
        provenance = manifest["synthetic_provenance"]
        raw = (fixture / provenance["path"]).read_bytes()
        self.assertEqual(provenance["sha256"], pkg.digest(raw))
        self.write(self.project, ".clo-author.json", raw, 0o600)
        return raw

    def research_fixture(self, case):
        fixture = json.loads((ROOT / "tests/fixtures/research-scaffold.json").read_text())
        target = self.root / ("Preview " + case)
        target.mkdir()
        for name, content in fixture["targets"][case].items():
            self.write(target, name, content.encode())
        return target, fixture

    def assert_read_only(self, target, run):
        def snapshot():
            return (self.snapshot(target, recovery=True),
                    {str(p.relative_to(target)): p.stat().st_mode for p in target.rglob("*") if p.is_dir()})
        before = snapshot()
        result = run()
        self.assertEqual(before, snapshot())
        return result

    def test_preview_compares_three_original_destinations_without_research_writes(self):
        for case in ("empty", "readme", "git"):
            with self.subTest(case=case):
                target, fixture = self.research_fixture(case)
                plan = self.assert_read_only(target, lambda: install.make_plan(self.source, target))
                observed = fixture["observations"][case]
                self.assertEqual(observed["operation"], plan["operation"])
                paths = {c["path"] for c in plan["changes"]}
                for group, count in observed["groups"].items():
                    self.assertEqual(count, sum(p.startswith(group + "/") for p in paths))
                if case == "empty":
                    self.assertIn("data/SOURCES.md", paths)
                    continue
                report = plan["research_scaffold"]
                self.assertFalse(report["apply_enabled"])
                self.assertEqual([], report["blocked"])
                self.assertEqual(7, len(report["groups"]))
                self.assertEqual(8, report["writer"]["columns"])
                proposed = report["proposed"]
                self.assertEqual(28, len(proposed["directories"]))
                self.assertEqual(23, len(proposed["files"]))
                self.assertNotIn("scripts", proposed["directories"])
                self.assertFalse(set(proposed["files"]) & paths)
                self.assertFalse(any(p.startswith(("data/raw/", "manuscript/tables/", "manuscript/figures/"))
                                     for p in proposed["files"]))
                self.assertNotIn("manuscript/PROMOTIONS.md", proposed["files"])
                self.assertNotIn("Bibliography_base.bib", proposed["files"])

    def test_preview_installed_project_stages_research_without_framework_upgrade(self):
        target, fixture = self.research_fixture("readme")
        # Use only the existing framework transaction to construct this fixture.
        self.apply(target, framework_only=True)
        self.source_change_for_preview()
        options = dict(scaffold_only=True, scaffold_groups="data,explorations,reference")
        with patch.object(upgrade, "make_plan", side_effect=AssertionError("unexpected framework update")):
            plan = self.assert_read_only(target, lambda: install.make_plan(self.source, target, **options))
        self.assertEqual("preview-only", plan["status"])
        self.assertEqual([], plan["changes"])
        report = plan["research_scaffold"]
        self.assertFalse(report["apply_enabled"])
        for kind, expected in fixture["three_groups"].items():
            self.assertEqual(expected, sorted(report["proposed"][kind]))
        self.assertEqual(["manuscript", "scripts", "meetings", "reports"], report["out_of_scope"])
        before = self.snapshot(target)
        staged, folder, digest = self.stage(target, **options)
        self.assertEqual(3, staged["schema_version"])
        self.assertTrue(staged["research_scaffold"]["apply_enabled"])
        self.assertEqual([], staged["changes"])
        self.assertEqual(before, self.snapshot(target))
        saved = self.root / "preview.json"
        saved.write_bytes(pkg.json_bytes(plan))
        with self.assertRaisesRegex(pkg.PackageError, "cannot be applied"):
            install.apply_plan(saved, pkg.digest(saved.read_bytes()))
        self.assertFalse((target / "data").exists())
        result = install.apply_plan(folder / "plan.json", digest)
        self.assertEqual(0, result["changed_files"])
        self.assertEqual(10, result["research_scaffold"]["created_directories"])
        self.assertEqual(9, result["research_scaffold"]["created_files"])
        after = self.snapshot(target)
        self.assertEqual(before, {p: after[p] for p in before})
        self.assertEqual(set(fixture["three_groups"]["files"]), after.keys() - before.keys())
        self.assertTrue(all(after[p][1] == 0o600 for p in after.keys() - before.keys()))
        self.assertTrue(all((target / p).stat().st_mode & 0o777 == 0o700
                            for p in fixture["three_groups"]["directories"]))
        repeat, stage, sha = self.stage(target, **options)
        self.assertEqual({"directories": [], "files": {}}, repeat["research_scaffold"]["proposed"])
        unchanged = self.assert_read_only(target, lambda: install.apply_plan(stage / "plan.json", sha))
        self.assertEqual("unchanged", unchanged["status"])
        self.assertNotIn("backup", unchanged)
        self.assertEqual("rolled-back", upgrade.rollback(target, result["backup"])["status"])
        self.assertEqual(before, self.snapshot(target))
        self.assertEqual("already-rolled-back", upgrade.rollback(target, result["backup"])["status"])

    def source_change_for_preview(self):
        # An actual framework update is available, even while requesting only the scaffold.
        path = self.source / "framework/CONTRACT.md"
        path.write_bytes(path.read_bytes() + b"\nCandidate revision.\n")

    def test_preview_stage_preserves_existing_framework_contract(self):
        target, _ = self.research_fixture("git")
        plan, folder, digest = self.stage(target, framework_only=True)
        self.assertEqual(2, plan["schema_version"])
        self.assertNotIn("research_scaffold", plan)
        self.assertEqual(plan, json.loads((folder / "plan.json").read_text()))
        install.apply_plan(folder / "plan.json", digest)
        self.assertFalse(any((target / p).exists() for p in ("data", "reference", "explorations")))
        repeat = self.assert_read_only(target, lambda: install.make_plan(self.source, target))
        self.assertEqual([], repeat["changes"])
        self.assertEqual("report-only", repeat["research_scaffold"]["mode"])
        self.assertNotIn("proposed", repeat["research_scaffold"])
        self.assertIn("data/SOURCES.md", repeat["research_scaffold"]["missing"]["files"])

    def test_preview_ambiguity_is_group_scoped(self):
        target, _ = self.research_fixture("ambiguous")
        plan = self.assert_read_only(target, lambda: install.make_plan(self.source, target))
        report = plan["research_scaffold"]
        self.assertEqual("partial", report["status"])
        self.assertEqual({"reference", "manuscript"}, {r["group"] for r in report["blocked"]})
        self.assertIn("data/SOURCES.md", report["proposed"]["files"])
        self.assertFalse(any(p.startswith(("manuscript", "reference")) for p in report["proposed"]["directories"]))
        selected = install.make_plan(self.source, target, scaffold_groups="reference")
        self.assertEqual("blocked", selected["research_scaffold"]["status"])

    def test_preview_honors_resolved_layout_and_existing_empty_ledger(self):
        target, _ = self.research_fixture("readme")
        config = json.loads((ROOT / "framework/distribution/project-layout-defaults.json").read_text())
        config["manuscript"].update(directory="Study paper", tables="Results/Tables",
                                    figures="Results/Figures", talks="Slides")
        resolution = self.write(self.root, "layout.json", json.dumps(config).encode())
        self.write(target, "data/SOURCES.md", b"", 0o400)
        (target / "data/cleaned").mkdir()
        self.write(target, "explorations/previous/report.txt", b"Prior results")
        self.write(target, "Study paper/Results/Figures/result.pdf", b"Existing figure")
        reviewed = {"project-layout.json": ("file", str(resolution))}
        plan = self.assert_read_only(target, lambda: install.make_plan(self.source, target, resolutions=reviewed))
        report = plan["research_scaffold"]
        proposed = report["proposed"]
        self.assertIn("Study paper/Results/Tables", proposed["directories"])
        self.assertNotIn("manuscript", proposed["directories"])
        self.assertIn("data/SOURCES.md", report["preserved"])
        self.assertNotIn("data/cleaned/.gitkeep", proposed["files"])
        self.assertNotIn("data/SOURCES.md", proposed["files"])
        self.assertTrue(any("history" in warning for warning in report["warnings"]))
        index = proposed["files"]["explorations/README.md"]
        self.assertNotEqual(index["sha256"], index["source_sha256"])
        before = self.snapshot(target)
        result = self.apply(target, resolutions=reviewed)
        self.assertTrue((target / "Study paper/Results/Tables").is_dir())
        self.assertFalse((target / "manuscript").exists())
        self.assertTrue((target / "Study paper/Results/Figures/result.pdf").is_file())
        upgrade.rollback(target, result["backup"])
        self.assertEqual(before, self.snapshot(target))

    def test_preview_source_free_status_and_local_writer_provenance(self):
        target, _ = self.research_fixture("readme")
        self.apply(target, framework_only=True)
        self.write(target, "scripts/ingest_raw.py", b"raise RuntimeError('must not execute')\n")
        with patch.object(pkg, "scaffold_sources", side_effect=AssertionError("unexpected template load")):
            status = self.assert_read_only(target, lambda: install.status(target))
        self.assertTrue(status["installed"])
        self.assertFalse(status["default_workflow_paths"]["data/SOURCES.md"])
        self.assertIsNone(status["research_scaffold"]["writer"]["columns"])
        self.assertEqual("not_observed", status["native_execution"])
        for folder in ("raw", "cleaned", "docs"):
            (target / "data" / folder).mkdir(parents=True)
        def preview():
            return install.make_plan(self.source, target, scaffold_only=True, scaffold_groups="data")["research_scaffold"]
        held = self.assert_read_only(target, preview)
        self.assertEqual("blocked", held["status"])
        self.assertEqual({}, held["proposed"]["files"])
        self.assertIn("Unknown writer", held["blocked"][0]["reason"])
        self.write(target, "data/SOURCES.md", b"User-owned ledger\n", 0o400)
        kept = self.assert_read_only(target, preview)
        self.assertEqual("complete", kept["status"])
        self.assertEqual([], kept["blocked"])
        self.assertIn("data/SOURCES.md", kept["preserved"])

    def test_preview_rejects_incompatible_options_and_unverified_ancestry(self):
        target, _ = self.research_fixture("git")
        for options in (dict(scaffold_only=True), dict(scaffold_groups="data,data"),
                        dict(scaffold_groups="data,"), dict(scaffold_groups="other"),
                        dict(scaffold_groups="data", framework_only=True)):
            with self.subTest(options=options), self.assertRaises((pkg.PackageError, ValueError)):
                install.make_plan(self.source, target, **options)
        self.apply(target, framework_only=True)
        for options in (dict(scaffold_groups="data"), dict(framework_only=True),
                        dict(scaffold_only=True, roles="deduplicate"), dict(scaffold_only=True, paper_ci=True),
                        dict(scaffold_only=True, hooks="preserve"), dict(scaffold_only=True, baseline=self.source),
                        dict(scaffold_only=True, resolutions={"PROJECT.md": ("local", None)})):
            with self.subTest(options=options), self.assertRaises(pkg.PackageError):
                install.make_plan(self.source, target, **options)
        journal = next((target / ".clo-author/upgrades").glob("*/journal.json"))
        saved = journal.read_bytes()
        journal.write_text('{"status":"prepared"}')
        with self.assertRaisesRegex(pkg.PackageError, "unfinished"):
            install.make_plan(self.source, target, scaffold_only=True)
        journal.write_bytes(saved)
        next((target / ".clo-author/baseline").iterdir()).write_bytes(b"broken")
        with self.assertRaisesRegex(pkg.PackageError, "Corrupt"):
            install.make_plan(self.source, target, scaffold_only=True)

    def test_preview_does_not_traverse_protected_or_alternative_directories(self):
        target, _ = self.research_fixture("readme")
        private = ("data/raw", "data/mirror", "reference", "manuscript/tables", "manuscript/figures", "exploration")
        for name in private:
            self.write(target, name + "/private.txt", b"unrelated")
        config = json.dumps({"root": str(target / "reference")}).encode()
        self.write(target, ".claude/state/data-mirror.json", config)
        identifiers = {(target / name).stat().st_ino for name in private}
        old_open, old_scan, old_list = os.open, os.scandir, os.listdir

        def guard(function):
            def validate(path, *args, **kwargs):
                if isinstance(path, int):
                    self.assertNotIn(os.fstat(path).st_ino, identifiers)
                elif isinstance(path, (Path, str)):
                    if kwargs.get("dir_fd") is not None:
                        self.assertNotIn(os.fstat(kwargs["dir_fd"]).st_ino, identifiers)
                    else:
                        self.assertFalse(any(target / name in [Path(path), *Path(path).parents] for name in private))
                return function(path, *args, **kwargs)
            return validate

        # Watch directory enumeration by path and descriptor, including the
        # installation classifier. No inventory of research files is needed.
        with patch("os.scandir", guard(old_scan)), patch("os.listdir", guard(old_list)), patch("os.open", guard(old_open)):
            report = install.make_plan(self.source, target)["research_scaffold"]
            current = install.status(target)["research_scaffold"]
            result = self.apply(target)
            self.assertEqual(report["blocked"], result["research_scaffold"]["blocked"])
            upgrade.rollback(target, result["backup"])
        self.assertEqual({"reference", "explorations"}, {x["group"] for x in report["blocked"]})
        self.assertIn("data/raw", report["preserved"])
        self.assertIn("data/raw", current["preserved"])
        # Status inspects the uninstalled destination. The adoption preview alone
        # has a verified incoming writer that could initialize the source ledger.
        self.assertIsNone(current["writer"]["columns"])
        self.assertEqual(8, report["writer"]["columns"])
        self.assertEqual(report["blocked"], [x for x in current["blocked"] if x["group"] != "data"])
        self.assertEqual(["data/SOURCES.md"], [x["path"] for x in current["blocked"] if x["group"] == "data"])

    def test_preview_does_not_follow_links_or_duplicate_case_aliases(self):
        target, _ = self.research_fixture("git")
        (target / "Data").mkdir()
        (target / "explorations").symlink_to(self.root / "missing", target_is_directory=True)
        self.write(target, "reference/papers", b"local file")
        self.write(target, "quality_reports/plans/old.txt", b"keep")
        report = install.make_plan(self.source, target)["research_scaffold"]
        self.assertEqual({"data", "explorations", "reference"}, {r["group"] for r in report["blocked"]})
        self.assertEqual("partial", report["status"])
        self.assertNotIn("quality_reports/plans/.gitkeep", report["proposed"]["files"])
        self.assertTrue((target / "explorations").is_symlink())
        self.assertEqual(install.research.key("Résumé"), install.research.key("Re\u0301sume\u0301"))

    def test_preview_installed_status_complete_and_distinct_from_runtime_readiness(self):
        target, _ = self.research_fixture("empty")
        self.apply(target)
        status = self.assert_read_only(target, lambda: install.status(target))
        self.assertEqual("complete", status["research_scaffold"]["status"])
        self.assertEqual("not_assessed", status["native_trust"])
        self.assertEqual("not_observed", status["native_execution"])
        (target / "reference/VERIFICATION.md").unlink()
        self.assertEqual([], install.make_plan(self.source, target)["changes"])
        preview = install.make_plan(self.source, target, scaffold_only=True)["research_scaffold"]
        self.assertEqual(["reference/VERIFICATION.md"], list(preview["proposed"]["files"]))
        self.assertFalse((target / "reference/VERIFICATION.md").exists())

    def test_preview_cli_both_formats_and_blocked_stage(self):
        target, _ = self.research_fixture("readme")
        self.apply(target, framework_only=True)
        base = [sys.executable, "-B", str(self.source / "scripts/apply_clo_author.py"),
                "plan", "--source", str(self.source), "--project", str(target), "--scaffold-only"]
        def run(*args, code=0):
            result = subprocess.run(base + list(args), capture_output=True, text=True)
            self.assertEqual(code, result.returncode, result.stderr)
            return result

        args = ["--scaffold-groups", "data,explorations,reference"]
        summary = json.loads(run(*args).stdout)
        self.assertEqual(0, summary["changed_files"])
        self.assertEqual(10, summary["research_scaffold"]["proposed_directories"])
        self.assertEqual(9, summary["research_scaffold"]["proposed_files"])
        full = json.loads(run(*args, "--json").stdout)
        self.assertEqual([], full["changes"])
        self.assertEqual(9, len(full["research_scaffold"]["proposed"]["files"]))
        self.assertFalse(full["research_scaffold"]["apply_enabled"])
        stage = self.root / "review only"
        staged = json.loads(run(*args, "--stage", str(stage)).stdout)
        self.assertTrue(staged["research_scaffold"]["apply_enabled"])
        self.assertEqual(staged["plan_sha256"], pkg.digest((stage / "plan.json").read_bytes()))
        run("--hooks", "merge", code=2)
        run("--roles", "check", code=2)
        self.assertFalse((target / "data").exists())
        (target / "Data").mkdir()
        blocked = json.loads(run("--scaffold-groups", "data", "--stage", str(self.root / "held"), code=1).stdout)
        self.assertEqual("blocked", blocked["research_scaffold"]["status"])
        self.assertFalse(blocked["research_scaffold"]["apply_enabled"])
        with self.assertRaises(pkg.PackageError):
            install.apply_plan(blocked["plan"], blocked["plan_sha256"])

    def test_preview_ledger_versions_and_custom_helper(self):
        target, _ = self.research_fixture("readme")
        self.apply(target, framework_only=True)
        self.write(target, "scripts/promote.py", b"# different append behavior\n")
        plan = install.make_plan(self.source, target, scaffold_only=True)
        report = plan["research_scaffold"]
        self.assertEqual("partial", report["status"])
        self.assertNotIn("data/SOURCES.md", report["proposed"]["files"])
        self.assertIn("data/docs", report["proposed"]["directories"])
        for columns in (7, 8):
            text = pkg.source_ledger(columns)
            header, divider = text.splitlines()[-2:]
            self.assertEqual(columns, len(header.split("|")) - 2)
            self.assertEqual(columns, divider.count("---"))
            self.assertEqual(columns == 8, "source URL" in header)
        with self.assertRaises(pkg.PackageError):
            pkg.source_ledger(None)

    def test_preview_status_in_place_does_not_create_python_caches(self):
        target, _ = self.research_fixture("readme")
        self.apply(target, framework_only=True)
        env = dict(os.environ)
        env.pop("PYTHONDONTWRITEBYTECODE", None)
        result = self.assert_read_only(target, lambda: subprocess.run(
            [sys.executable, "scripts/apply_clo_author.py", "status", "--project", "."],
            cwd=target, env=env, capture_output=True, text=True, check=True))
        self.assertTrue(json.loads(result.stdout)["installed"])

    def test_preview_custom_layout_cannot_open_stock_protected_results(self):
        target, _ = self.research_fixture("readme")
        config = json.loads((ROOT / "framework/distribution/project-layout-defaults.json").read_text())
        config["manuscript"]["directory"] = "manuscript/tables/subproject"
        self.write(target, "project-layout.json", json.dumps(config).encode())
        report = install.make_plan(self.source, target, scaffold_groups="manuscript")["research_scaffold"]
        self.assertEqual("blocked", report["status"])
        self.assertIn("protected result", report["blocked"][0]["reason"])
        self.assertEqual([], report["proposed"]["directories"])

    def test_additive_combined_adoption_one_transaction_and_no_framework_ownership(self):
        target, _ = self.research_fixture("git")
        original = self.snapshot(target)
        plan, folder, digest = self.stage(target)
        self.assertEqual(3, plan["schema_version"])
        self.assertEqual([], [p for p in ("data", "scripts", "reference") if (target / p).exists()])
        proposed = plan["research_scaffold"]["proposed"]
        self.assertEqual((28, 23), (len(proposed["directories"]), len(proposed["files"])))
        self.assertIn("+| source |", (folder / "diffs/data/SOURCES.md.diff").read_text())
        self.assertIn("empty placeholder", (folder / "diffs/data/docs/.gitkeep.diff").read_text())
        result = install.apply_plan(folder / "plan.json", digest)
        self.assertEqual("complete", install.status(target)["research_scaffold"]["status"])
        self.assertEqual(pkg.source_ledger(), (target / "data/SOURCES.md").read_text())
        self.assertEqual([], [p for d in ("data/raw", "manuscript/tables", "manuscript/figures")
                              for p in (target / d).iterdir()])
        for path in (".clo-author.json", "framework/generated-manifest.json"):
            managed = json.loads((target / path).read_text())["files"]
            self.assertFalse(set(managed).intersection(proposed["files"]))
        self.assertFalse((target / ".clo-author/baseline" / pkg.digest(pkg.source_ledger().encode())).exists())
        journal, = (target / ".clo-author/upgrades").glob("*/journal.json")
        state = json.loads(journal.read_text())
        self.assertEqual(result["backup"], journal.parent.name)
        self.assertEqual(3, state["schema_version"])
        self.assertEqual(digest, state["reviewed_plan_sha256"])
        self.assertEqual(set(proposed["directories"] + ["scripts"]) | set(proposed["files"]), set(state["created"]))
        self.assertEqual(plan["changes"], state["changes"])
        self.assertEqual("rolled-back", upgrade.rollback(target, result["backup"])["status"])
        self.assertEqual(original, self.snapshot(target))
        self.assertFalse(any((target / p).exists() for p in state["created"]))

    def test_additive_existing_ledger_and_new_children_survive_rollback(self):
        target, _ = self.research_fixture("readme")
        ledger = self.write(target, "data/SOURCES.md", b"", mode=0o400)
        empty = target / "data/cleaned"
        empty.mkdir()
        self.write(target, "explorations/prior/notes.txt", b"Earlier work")
        original = self.snapshot(target)
        result = self.apply(target, scaffold_groups="data,explorations")
        self.assertFalse((target / "reference").exists())
        self.assertEqual([], list(empty.iterdir()))
        self.assertNotIn("none yet", (target / "explorations/README.md").read_text())
        later = self.write(target, "data/docs/later.txt", b"Keep me")
        retained = upgrade.rollback(target, result["backup"])
        self.assertEqual(["data/docs"], retained["retained_directories"])
        self.assertTrue(empty.is_dir())
        self.assertEqual(b"Keep me", later.read_bytes())
        self.assertEqual(b"", ledger.read_bytes())
        self.assertEqual(0o400, ledger.stat().st_mode & 0o777)
        self.assertFalse((target / "data/raw").exists())
        self.assertEqual(set(original) | {"data/docs/later.txt"}, set(self.snapshot(target)))

    def test_additive_ledger_edit_blocks_entire_combined_rollback(self):
        target, _ = self.research_fixture("readme")
        result = self.apply(target)
        ledger = target / "data/SOURCES.md"
        ledger.write_bytes(ledger.read_bytes() + b"| User registration |\n")
        before = self.snapshot(target, recovery=True)
        with self.assertRaisesRegex(pkg.PackageError, "data/SOURCES.md"):
            upgrade.rollback(target, result["backup"])
        self.assertEqual(before, self.snapshot(target, recovery=True))
        self.assertTrue(install.status(target)["installed"])
        self.assertTrue((target / "reference/papers").exists())

    def test_additive_same_bytes_replacement_and_directory_substitution_block_rollback(self):
        target, _ = self.research_fixture("readme")
        result = self.apply(target, scaffold_groups="data")
        backup = result["backup"]
        docs = target / "data/docs"
        docs.rename(target / "saved docs")
        docs.mkdir(mode=0o700)
        with self.assertRaisesRegex(pkg.PackageError, "data/docs"):
            upgrade.rollback(target, backup)
        docs.rmdir()
        (target / "saved docs").rename(docs)
        ledger = target / "data/SOURCES.md"
        ledger.rename(target / "original ledger")
        self.write(target, "data/SOURCES.md", (target / "original ledger").read_bytes(), 0o600)
        before = self.snapshot(target, recovery=True)
        with self.assertRaisesRegex(pkg.PackageError, "data/SOURCES.md"):
            upgrade.rollback(target, backup)
        self.assertEqual(before, self.snapshot(target, recovery=True))

    def test_additive_racing_identical_file_is_never_owned(self):
        target, _ = self.research_fixture("readme")
        _, stage, digest = self.stage(target, scaffold_groups="data")
        publish = install.research_tx.publish
        def compete(backup, fd, leaf, content):
            if leaf == "SOURCES.md":
                self.write(target, "data/SOURCES.md", content, 0o600)
            return publish(backup, fd, leaf, content)
        with patch.object(install.research_tx, "publish", side_effect=compete):
            with self.assertRaisesRegex(pkg.PackageError, "Concurrent creation"):
                install.apply_plan(stage / "plan.json", digest)
        state = json.loads(next((target / ".clo-author/upgrades").glob("*/journal.json")).read_text())
        self.assertEqual("rolled-back", state["status"])
        self.assertNotIn("data/SOURCES.md", state["reverted"])
        self.assertEqual(pkg.source_ledger(), (target / "data/SOURCES.md").read_text())
        self.assertEqual({"data/SOURCES.md", "README.md"}, set(self.snapshot(target)))
        self.assertFalse((target / "data/raw").exists())

    def test_additive_crash_after_publish_requires_recovery_review(self):
        target, _ = self.research_fixture("git")
        _, stage, digest = self.stage(target, scaffold_groups="data")
        publish = install.research_tx.publish
        def crash(*args):
            publish(*args)
            raise KeyboardInterrupt()
        with patch.object(install.research_tx, "publish", side_effect=crash), self.assertRaises(KeyboardInterrupt):
            install.apply_plan(stage / "plan.json", digest)
        journal, = (target / ".clo-author/upgrades").glob("*/journal.json")
        self.assertEqual("data/SOURCES.md", json.loads(journal.read_text())["pending"])
        with self.assertRaisesRegex(pkg.PackageError, "unfinished transaction"):
            install.classify(target)
        before = self.snapshot(target, recovery=True)
        with self.assertRaisesRegex(pkg.PackageError, "Uncertain ownership.*data/SOURCES.md"):
            upgrade.rollback(target, journal.parent.name)
        self.assertEqual(before, self.snapshot(target, recovery=True))
        self.assertEqual(pkg.source_ledger(), (target / "data/SOURCES.md").read_text())

    def test_additive_interrupted_after_directory_receipt_recovers_without_release(self):
        target, _ = self.research_fixture("readme")
        _, stage, digest = self.stage(target, scaffold_groups="data")
        write = upgrade.write_state
        def stop(backup, state):
            write(backup, state)
            if "data/raw" in state.get("created", {}):
                raise KeyboardInterrupt()
        with patch.object(upgrade, "write_state", side_effect=stop), self.assertRaises(KeyboardInterrupt):
            install.apply_plan(stage / "plan.json", digest)
        journal, = (target / ".clo-author/upgrades").glob("*/journal.json")
        self.source.rename(self.root / "unavailable")
        self.assertEqual("rolled-back", upgrade.rollback(target, journal.parent.name)["status"])
        self.assertFalse((target / "data").exists())
        self.assertEqual("adopt", install.classify(target))

    def test_additive_forged_rehashed_operations_and_corrupted_blob_refused(self):
        target, _ = self.research_fixture("readme")
        self.apply(target, framework_only=True)
        plan, folder, digest = self.stage(target, scaffold_only=True, scaffold_groups="data")
        before = self.snapshot(target, recovery=True)
        path = folder / "plan.json"
        for attack in ("path", "replace", "duplicate", "mode", "omit", "extra", "bytes", "framework"):
            with self.subTest(attack=attack):
                forged = json.loads(json.dumps(plan))
                proposed = forged["research_scaffold"]["proposed"]
                files = proposed["files"]
                if attack == "path":
                    proposed["directories"].append("../escape")
                elif attack == "replace":
                    files["README.md"] = files.pop("data/SOURCES.md")
                elif attack == "duplicate":
                    proposed["directories"].append("data/docs")
                elif attack == "mode":
                    files["data/SOURCES.md"]["mode"] = 0o777
                elif attack == "omit":
                    del files["data/SOURCES.md"]
                elif attack == "extra":
                    files["data/raw/.gitkeep"] = files["data/docs/.gitkeep"]
                elif attack == "bytes":
                    files["data/SOURCES.md"]["sha256"] = pkg.digest(b"forged")
                    self.write(folder, "files/" + pkg.digest(b"forged"), b"forged")
                else:
                    forged["changes"].append({"path": "PROJECT.md", "before": None, "after": None})
                path.write_bytes(pkg.json_bytes(forged))
                with self.assertRaises(pkg.PackageError):
                    install.apply_plan(path, pkg.digest(path.read_bytes()))
        path.write_bytes(pkg.json_bytes(plan))
        blob = plan["research_scaffold"]["proposed"]["files"]["data/SOURCES.md"]["sha256"]
        (folder / "files" / blob).write_bytes(b"changed")
        with self.assertRaisesRegex(pkg.PackageError, "hash mismatch"):
            install.apply_plan(path, digest)
        self.assertFalse((self.root / "escape").exists())
        self.assertEqual(before, self.snapshot(target, recovery=True))

    def test_additive_stale_writer_layout_manifest_ancestor_and_alias(self):
        target, _ = self.research_fixture("readme")
        self.apply(target, framework_only=True)
        data = target / "data"
        data.mkdir()
        _, stage, digest = self.stage(target, scaffold_only=True, scaffold_groups="data")
        def refused():
            with self.assertRaises(pkg.PackageError):
                install.apply_plan(stage / "plan.json", digest)
        for file in (target / "scripts/ingest_raw.py", target / "scripts/promote.py", target / "project-layout.json",
                     self.source / "scripts/scaffold_manifest.txt"):
            original = file.read_bytes()
            file.write_bytes(original + b"\n")
            refused()
            file.write_bytes(original)
        (data / "Raw").mkdir()
        refused()
        (data / "Raw").rmdir()
        data.rename(target / "original")
        data.mkdir()
        refused()
        data.rmdir()
        data.symlink_to(target / "original", target_is_directory=True)
        refused()
        self.assertEqual([], list((target / "original").iterdir()))
        self.assertEqual(1, len(list((target / ".clo-author/upgrades").glob("*/journal.json"))))

    def test_additive_changed_target_under_lock_and_unsupported_publication(self):
        target, _ = self.research_fixture("readme")
        self.apply(target, framework_only=True)
        _, stage, digest = self.stage(target, scaffold_only=True, scaffold_groups="data")
        original = upgrade.lock
        def intervene(project):
            (project / "data").mkdir()
            return original(project)
        with patch.object(upgrade, "lock", side_effect=intervene), self.assertRaisesRegex(pkg.PackageError, "changed"):
            install.apply_plan(stage / "plan.json", digest)
        self.assertEqual([], list((target / "data").iterdir()))
        (target / "data").rmdir()
        before = self.snapshot(target)
        with patch.object(os, "link", side_effect=OSError("unsupported publication")):
            with self.assertRaisesRegex(OSError, "unsupported publication"):
                install.apply_plan(stage / "plan.json", digest)
        self.assertFalse((target / "data").exists())
        self.assertEqual(before, self.snapshot(target))
        self.assertEqual("upgrade", install.classify(target))

    def test_additive_partial_writer_and_ordinary_upgrade_leave_missing_ledger(self):
        target, _ = self.research_fixture("readme")
        self.apply(target, framework_only=True)
        self.write(target, "scripts/promote.py", b"# local writer\n")
        (target / "references").mkdir()
        result = self.apply(target, scaffold_only=True, scaffold_groups="reference,explorations,data")
        self.assertEqual({"reference", "data"}, {item["group"] for item in result["research_scaffold"]["blocked"]})
        self.assertTrue((target / "data/raw").is_dir())
        self.assertFalse((target / "data/SOURCES.md").exists())
        self.assertFalse((target / "reference").exists())
        index = target / "explorations/README.md"
        self.assertTrue(index.is_file())
        index.unlink()
        self.source_change_for_preview()
        plan, folder, digest = self.stage(target)
        self.assertEqual(1, plan["schema_version"])
        self.assertNotIn("research_scaffold", plan)
        install.apply_plan(folder / "plan.json", digest)
        self.assertFalse(index.exists())
        self.assertFalse((target / "data/SOURCES.md").exists())

    def test_additive_layout_change_and_inconsistent_journal_refuse_all_removals(self):
        target, _ = self.research_fixture("readme")
        result = self.apply(target)
        layout = target / "project-layout.json"
        original = layout.read_bytes()
        config = json.loads(original)
        config["manuscript"]["tables"] = "sections"
        layout.write_bytes(pkg.json_bytes(config))
        before = self.snapshot(target, recovery=True)
        with self.assertRaisesRegex(pkg.PackageError, "project-layout.json"):
            upgrade.rollback(target, result["backup"])
        self.assertEqual(before, self.snapshot(target, recovery=True))
        layout.write_bytes(original)
        journal = target / ".clo-author/upgrades" / result["backup"] / "journal.json"
        safe = journal.read_bytes()
        for field, value in (("framework_started", False), ("created", {}), ("pending", "README.md")):
            with self.subTest(field=field):
                journal.write_bytes(pkg.json_bytes(dict(json.loads(safe), **{field: value})))
                before = self.snapshot(target, recovery=True)
                with self.assertRaises(pkg.PackageError):
                    upgrade.rollback(target, result["backup"])
                self.assertEqual(before, self.snapshot(target, recovery=True))
        journal.write_bytes(safe)
        self.assertEqual("rolled-back", upgrade.rollback(target, result["backup"])["status"])

    def test_additive_writer_drift_during_creation_undoes_only_new_directories(self):
        target, _ = self.research_fixture("readme")
        self.apply(target, framework_only=True)
        _, folder, digest = self.stage(target, scaffold_only=True, scaffold_groups="data")
        write, changed = upgrade.write_state, []
        helper = target / "scripts/promote.py"
        def intervene(backup, state):
            write(backup, state)
            if "data/raw" in state["created"] and not changed:
                helper.write_bytes(b"# later writer\n")
                changed.append(True)
        with patch.object(upgrade, "write_state", side_effect=intervene):
            with self.assertRaisesRegex(pkg.PackageError, "Writer changed"):
                install.apply_plan(folder / "plan.json", digest)
        self.assertFalse((target / "data").exists())
        self.assertEqual(b"# later writer\n", helper.read_bytes())
        self.assertEqual("upgrade", install.classify(target))

    def test_additive_linked_template_and_nested_layout_collision(self):
        target, _ = self.research_fixture("readme")
        self.apply(target, framework_only=True)
        _, folder, digest = self.stage(target, scaffold_only=True, scaffold_groups="reference")
        template = self.source / "scaffold/reference/VERIFICATION.md"
        outside = self.write(self.root, "outside.md", template.read_bytes())
        template.unlink()
        template.symlink_to(outside)
        with self.assertRaisesRegex(pkg.PackageError, "Symlink"):
            install.apply_plan(folder / "plan.json", digest)
        self.assertFalse((target / "reference").exists())
        template.unlink()
        template.write_bytes(outside.read_bytes())
        layout = target / "project-layout.json"
        config = json.loads(layout.read_text())
        for mapping in (dict(directory="MEMORY.md/paper"), dict(directory="paper", tables="Results/Tables",
                                                               figures="results/Figures")):
            with self.subTest(mapping=mapping):
                config["manuscript"].update(mapping)
                layout.write_bytes(pkg.json_bytes(config))
                plan, _, _ = self.stage(target, scaffold_only=True, scaffold_groups="manuscript")
                self.assertEqual("blocked", plan["status"])
                self.assertEqual([], plan["research_scaffold"]["proposed"]["directories"])
        self.assertFalse((target / "MEMORY.md").exists())
        self.assertFalse((target / "paper").exists())

    def test_additive_framework_mirror_overlap_refused_before_inventory(self):
        target, _ = self.research_fixture("readme")
        self.write(target, ".claude/state/data-mirror.json", pkg.json_bytes({"root": str(target / "framework")}))
        self.write(target, "framework/foreign.txt", b"Opaque mirror")
        with patch.object(upgrade, "inventory", side_effect=AssertionError("mirror inventory")):
            with self.assertRaisesRegex(pkg.PackageError, "mirror overlaps"):
                install.make_plan(self.source, target)
        self.assertFalse((target / ".clo-author").exists())

    def test_plan_only_does_not_touch_existing_or_missing_target(self):
        before = self.snapshot(self.project, True)
        listing = set(self.root.iterdir())
        plan = install.make_plan(self.source, self.project)
        self.assertEqual("adopt", plan["operation"])
        self.assertEqual("ready", plan["status"])
        new = self.root / "New Project"
        self.assertEqual("new", install.make_plan(self.source, new)["operation"])
        self.assertFalse(new.exists())
        self.assertEqual(listing, set(self.root.iterdir()))
        self.assertEqual(before, self.snapshot(self.project, True))

    def test_selected_voice_survives_update_and_cannot_override_existing_projects(self):
        target = self.root / "New Study"
        voice = self.write(self.root, "Shared voice.md", b"# Reviewed voice\nPROJECT_VOICE\n")
        profile = "framework/references/personal-style-guide.md"
        self.apply(target, style_profile=voice)
        self.assertEqual(voice.read_bytes(), (target / profile).read_bytes())
        self.assertIn(b"PROJECT_VOICE", (target / ".claude/references/personal-style-guide.md").read_bytes())
        for path in (profile, ".claude/references/personal-style-guide.md"):
            self.assertEqual(0o600, (target / path).stat().st_mode & 0o777)
        original = self.snapshot(target)
        voice.write_text("Different style\n")
        for existing in (self.project, target):
            with self.subTest(existing=existing), self.assertRaisesRegex(pkg.PackageError, "new project"):
                install.make_plan(self.source, existing, style_profile=voice)
        self.write(self.source, "templates/requirements-spec.md", b"Reviewed upstream revision.\n")
        self.write(self.source, "templates/unlisted.md", b"UNLISTED_ORIGIN\n")
        self.write(self.source, profile, b"WORKING_VOICE\n")
        plan, folder, sha = self.stage(target)
        self.assertIn("templates/unlisted.md", plan["excluded_extras"])
        result = install.apply_plan(folder / "plan.json", sha)
        self.assertEqual(b"# Reviewed voice\nPROJECT_VOICE\n", (target / profile).read_bytes())
        self.assertFalse((target / "templates/unlisted.md").exists())
        self.assertFalse(any(b"WORKING_VOICE" in p.read_bytes() for p in target.rglob("*") if p.is_file()))
        self.assertEqual([], pkg.adapters.synchronize(target))
        upgrade.rollback(target, result["backup"])
        self.assertEqual(original, self.snapshot(target))

    def test_adoption_keeps_project_profiles_and_ignores_working_defaults(self):
        profiles = ["framework/references/" + name + ".md" for name in
                    ("domain-profile", "journal-profiles", "personal-style-guide")]
        for name in profiles:
            self.write(self.source, name, b"PRIVATE_WORKING_PROFILE\n")
            self.write(self.project, name, ("Project preference for " + name).encode(), 0o600)
        self.write(self.source, "framework/skills/write/local.md", b"PRIVATE_WORKING_PROFILE\n")
        before = self.snapshot(self.project)
        plan, folder, sha = self.stage()
        self.assertIn("framework/skills/write/local.md", plan["excluded_extras"])
        result = install.apply_plan(folder / "plan.json", sha)
        self.assert_preserved(before)
        self.assertFalse(any(b"PRIVATE_WORKING_PROFILE" in p.read_bytes() for p in self.project.rglob("*") if p.is_file()))
        upgrade.rollback(self.project, result["backup"])
        self.assertEqual(before, self.snapshot(self.project))

    def test_provenance_git_reads_disable_optional_index_writes(self):
        failure = subprocess.CompletedProcess([], 1, stdout="", stderr="not a repository")
        with patch.object(pkg.subprocess, "run", return_value=failure) as runner:
            pkg.provenance(self.source, pkg.load_release(self.source))
        self.assertTrue(runner.call_args_list)
        for call in runner.call_args_list:
            self.assertEqual(["git", "--no-optional-locks", "-C", str(self.source)], call[0][0][:4])

    def test_adoption_preserves_content_and_is_repeatable(self):
        original_instructions = (self.project / "AGENTS.md").read_bytes()
        self.apply()
        self.assert_preserved()
        self.assertTrue((self.project / "AGENTS.md").read_bytes().startswith(original_instructions))
        self.assertEqual(0o600, (self.project / "AGENTS.md").stat().st_mode & 0o777)
        self.assertFalse((self.project / blocks.PAPER_CI).exists())
        self.assertFalse((self.project / "MEMORY.md").exists())
        self.assertEqual([], pkg.adapters.synchronize(self.project))
        repeated = install.make_plan(self.source, self.project)
        self.assertEqual([], repeated["changes"])
        info = install.status(self.project)
        self.assertTrue(info["installed"])
        self.assertEqual("not_observed", info["native_execution"])
        self.assertFalse(info["default_workflow_paths"]["manuscript/main.tex"])

    def test_unmanaged_skill_links_survive_adoption_upgrade_and_rollback(self):
        canonical = self.write(self.project, ".agents/skills/nsfc/SKILL.md", b"Local grant skill.\n")
        claude = self.project / ".claude/skills/nsfc"
        claude.parent.mkdir(parents=True)
        claude.symlink_to("../../.agents/skills/nsfc", target_is_directory=True)
        external = self.write(self.root, "external/SKILL.md", b"External private skill.\n")
        extra = self.project / ".agents/skills/external"
        extra.symlink_to(external.parent, target_is_directory=True)
        dangling = self.project / ".claude/skills/missing"
        dangling.symlink_to("../../missing-local-skill", target_is_directory=True)
        links = {p: os.readlink(p) for p in (claude, extra, dangling)}
        before = self.snapshot(self.project, True)
        plan, stage, sha = self.stage()
        self.assertEqual("ready", plan["status"])
        self.assertEqual(before, self.snapshot(self.project, True))
        self.assertFalse(any(p.startswith(".claude/skills/nsfc/") or
                             p.startswith(".agents/skills/external/") for p in plan["observed"]))
        adopted = install.apply_plan(stage / "plan.json", sha)
        self.assertEqual([], pkg.adapters.synchronize(self.project))
        self.assertTrue(install.status(self.project)["installed"])
        self.assertEqual([], install.make_plan(self.source, self.project)["changes"])
        upstream = self.source / "templates/requirements-spec.md"
        upstream.write_bytes(upstream.read_bytes() + b"\nPackage patch.\n")
        updated = self.apply()
        for p, target in links.items():
            self.assertTrue(p.is_symlink())
            self.assertEqual(target, os.readlink(p))
        self.assertEqual(b"Local grant skill.\n", canonical.read_bytes())
        self.assertEqual(b"External private skill.\n", external.read_bytes())
        self.assertEqual([], install.make_plan(self.source, self.project)["changes"])
        upgrade.rollback(self.project, updated["backup"])
        upgrade.rollback(self.project, adopted["backup"])
        for p, target in links.items():
            self.assertEqual(target, os.readlink(p))
        self.assertEqual(before, self.snapshot(self.project))

    def test_changed_unmanaged_skill_link_invalidates_staged_plan(self):
        link = self.project / ".claude/skills/local"
        link.parent.mkdir(parents=True)
        link.symlink_to("../../first-local-skill", target_is_directory=True)
        _, stage, sha = self.stage()
        link.unlink()
        link.symlink_to("../../second-local-skill", target_is_directory=True)
        with self.assertRaisesRegex(pkg.PackageError, "Project changed"):
            install.apply_plan(stage / "plan.json", sha)
        self.assertEqual("../../second-local-skill", os.readlink(link))
        self.assertFalse((self.project / ".clo-author.json").exists())

    def test_managed_skill_symlinks_are_still_rejected_without_writes(self):
        for host in (".agents", ".claude"):
            link = self.project / host / "skills/review"
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(self.root / "external-managed-target", target_is_directory=True)
            before = self.snapshot(self.project, True)
            with self.subTest(host=host), self.assertRaisesRegex(pkg.PackageError, "Symlink"):
                install.make_plan(self.source, self.project)
            self.assertEqual(before, self.snapshot(self.project, True))
            self.assertTrue(link.is_symlink())
            link.unlink()

    def test_unrelated_framework_manifest_is_an_adoption_collision_not_ancestry(self):
        raw = b'{"name":"unrelated-rendering-framework","assets":[]}\n'
        self.write(self.project, "framework/manifest.json", raw)
        before = self.snapshot(self.project, True)
        plan = install.make_plan(self.source, self.project)
        self.assertEqual("adopt", plan["operation"])
        self.assertIn("framework/manifest.json", plan["conflicts"])
        self.assertEqual(before, self.snapshot(self.project, True))

    def test_missing_and_empty_new_targets_keep_wrapper_contract(self):
        for exists in (False, True):
            with self.subTest(existing_empty=exists):
                target = self.root / ("Empty" if exists else "New")
                if exists:
                    target.mkdir()
                    with self.assertRaisesRegex(pkg.PackageError, "Destination already exists"):
                        pkg.scaffold(self.source, target.name, target.parent)
                self.apply(target, name="My Finance Project", field="Finance")
                self.assertTrue((target / "data/raw/.gitkeep").exists())
                self.assertFalse((target / ".git").exists())
                self.assertIn("**Project:** My Finance Project", (target / "PROJECT.md").read_text())
                self.assertEqual([], pkg.adapters.synchronize(target))
                self.assertEqual([], install.make_plan(self.source, target)["changes"])

    def test_additive_hooks_preserve_permissions_disabled_flags_and_existing_declarations(self):
        defaults = json.loads((self.source / "framework/distribution/claude-defaults.json").read_text())
        event = next(iter(defaults["hooks"]))
        first = defaults["hooks"][event][0]
        first["hooks"][0]["enabled"] = False
        custom = {"permissions": {"deny": ["Bash(secret)"]}, "disableAllHooks": True,
                  "hooks": {event: [first]}, "customSetting": [1, 2]}
        self.write(self.project, ".claude/settings.json", json.dumps(custom).encode(), 0o600)
        self.apply()
        result = json.loads((self.project / ".claude/settings.json").read_text())
        self.assertEqual(custom["permissions"], result["permissions"])
        self.assertTrue(result["disableAllHooks"])
        self.assertEqual([1, 2], result["customSetting"])
        command = first["hooks"][0]["command"]
        matches = [c for e in result["hooks"][event] for c in e["hooks"] if c.get("command") == command]
        self.assertEqual(1, len(matches))
        self.assertFalse(matches[0]["enabled"])
        self.assertEqual(0o600, (self.project / ".claude/settings.json").stat().st_mode & 0o777)
        self.assertEqual([], install.make_plan(self.source, self.project)["changes"])

    @staticmethod
    def legacy_guard():
        return {"matcher": "Edit|Write", "hooks": [{"type": "command", "timeout": 5,
                "command": '"$CLAUDE_PROJECT_DIR"/.claude/hooks/protect-files.sh'}]}

    def test_hook_cleanup_upgrade_is_reviewed_idempotent_and_reversible(self):
        self.apply()
        path = ".claude/settings.json"
        config = json.loads((self.project / path).read_bytes())
        config["permissions"] = {"deny": ["Write(private/**)"]}
        expected = pkg.json_bytes(config)
        config["hooks"]["PreToolUse"].insert(0, self.legacy_guard())
        original = pkg.json_bytes(config)
        self.write(self.project, path, original, 0o600)
        plan, _, _ = self.stage()
        self.assertEqual([path], plan["conflicts"])
        self.assertEqual("hook-overlap", plan["configuration_actions"][0]["status"])
        self.assertEqual(1, len(install.status(self.project)["native_configuration"][path]["overlaps"]))
        keep, _, _ = self.stage(hooks="preserve")
        self.assertFalse(keep["conflicts"])
        self.assertNotIn(path, [c["path"] for c in keep["changes"]])
        plan, folder, sha = self.stage(hooks="deduplicate")
        self.assertEqual({path, ".clo-author.json"}, {c["path"] for c in plan["changes"]})
        self.assertIn(b"protect-files.sh", (folder / "diffs/.claude/settings.json.diff").read_bytes())
        self.write(self.project, path, original + b"\n", 0o600)
        with self.assertRaisesRegex(pkg.PackageError, "Project changed"):
            install.apply_plan(folder / "plan.json", sha)
        self.write(self.project, path, original, 0o600)
        result = install.apply_plan(folder / "plan.json", sha)
        self.assertEqual(expected, (self.project / path).read_bytes())
        self.assertEqual(0o600, (self.project / path).stat().st_mode & 0o777)
        repeat = install.make_plan(self.source, self.project)
        self.assertFalse(repeat["changes"] or repeat["conflicts"] or repeat["configuration_actions"])
        upgrade.rollback(self.project, result["backup"])
        self.assertEqual(original, (self.project / path).read_bytes())
        self.assertEqual(0o600, (self.project / path).stat().st_mode & 0o777)

    def test_hook_cleanup_keeps_custom_wrapper_and_requires_review(self):
        self.apply()
        path = ".claude/settings.json"
        config = json.loads((self.project / path).read_bytes())
        config["hooks"]["PreToolUse"].append(self.legacy_guard())
        raw = pkg.json_bytes(config)
        self.write(self.project, path, raw)
        wrapper = self.project / ".claude/hooks/protect-files.sh"
        wrapper.write_bytes(wrapper.read_bytes() + b"\n# Project-owned guard implementation.\n")
        plan, folder, sha = self.stage(hooks="deduplicate")
        self.assertEqual([path], plan["conflicts"])
        self.assertIn("hook-overlap-review", [n["status"] for n in plan["configuration_actions"]])
        with self.assertRaisesRegex(pkg.PackageError, "conflict-free"):
            install.apply_plan(folder / "plan.json", sha)
        keep, _, _ = self.stage(hooks="preserve")
        self.assertFalse(keep["conflicts"])
        self.assertNotIn(path, [c["path"] for c in keep["changes"]])
        self.assertEqual(raw, (self.project / path).read_bytes())

    def test_first_install_checks_proposed_hooks_and_preserves_disabled_alias(self):
        path = ".claude/settings.json"
        alias = self.legacy_guard()
        config = {"permissions": {"deny": ["Write(private/**)"]}, "hooks": {"PreToolUse": [alias]}}
        alias["hooks"][0]["disabled"] = True
        self.write(self.project, path, pkg.json_bytes(config), 0o600)
        plan, folder, _ = self.stage(hooks="deduplicate")
        self.assertFalse(plan["conflicts"])
        settings = next(c for c in plan["changes"] if c["path"] == path)
        after = json.loads(upgrade.staged_blob(folder, settings["after"])["data"])
        self.assertEqual([alias], after["hooks"]["PreToolUse"])
        del alias["hooks"][0]["disabled"]
        original = pkg.json_bytes(config)
        self.write(self.project, path, original, 0o600)
        self.assertIn(path, self.stage()[0]["conflicts"])
        result = self.apply(hooks="deduplicate")
        after = json.loads((self.project / path).read_bytes())
        defaults = json.loads((self.source / "framework/distribution/claude-defaults.json").read_bytes())
        self.assertEqual(defaults["hooks"], after["hooks"])
        self.assertEqual(config["permissions"], after["permissions"])
        upgrade.rollback(self.project, result["backup"])
        self.assertEqual(original, (self.project / path).read_bytes())

    def test_preserve_hooks_option_does_not_enable_missing_local_hooks(self):
        raw = b'{"hooks": {}, "disableAllHooks": true}\n'
        self.write(self.project, ".claude/settings.json", raw)
        self.apply(hooks="preserve")
        self.assertEqual(raw, (self.project / ".claude/settings.json").read_bytes())
        self.assertFalse((self.project / ".codex/hooks.json").exists())

    def test_narrowed_or_disabled_hook_is_not_duplicated_under_a_broader_matcher(self):
        command = {"type": "command", "command": "python3 project-guard.py"}
        incoming = pkg.json_bytes({"hooks": {"PreToolUse": [{"matcher": "Bash|Write", "hooks": [command]}]}})
        for disabled in ({"enabled": False}, {"disabled": True}, {}):
            entry = {"matcher": "Bash", "hooks": [dict(command, **disabled)]}
            local = pkg.json_bytes({"hooks": {"PreToolUse": [entry]}})
            self.assertEqual(local, install.merge_hooks(local, incoming))
        local = pkg.json_bytes({"hooks": {"PreToolUse": [{"matcher": "Bash", "enabled": False, "hooks": [command]}]}})
        self.assertEqual(local, install.merge_hooks(local, incoming))

    def test_preserved_malformed_settings_remain_visible_as_configuration_errors(self):
        raw = b'{"hooks": 123}\n'
        path = ".claude/settings.json"
        self.write(self.project, path, raw)
        plan = install.make_plan(self.source, self.project, hooks="preserve")
        self.assertTrue(any(a["status"] == "preserved-configuration-error" for a in plan["configuration_actions"]))
        self.apply(hooks="preserve")
        info = install.status(self.project)
        self.assertTrue(info["installed"])
        self.assertIn(path, info["configuration_errors"])
        self.assertIn(".codex/hooks.json", info["native_configuration"])
        self.assertEqual(raw, (self.project / path).read_bytes())

    def test_malformed_incoming_hook_defaults_are_rejected_before_planning(self):
        path = self.source / "framework/distribution/claude-defaults.json"
        before = self.snapshot(self.project, True)
        invalid = [
            b'{"hooks":{},"hooks":{}}',
            pkg.json_bytes({"hooks": {"PreToolUse": None}}),
            pkg.json_bytes({"hooks": {"PreToolUse": [None]}}),
            pkg.json_bytes({"hooks": {"PreToolUse": [{"hooks": [None]}]}}),
            pkg.json_bytes({"hooks": {"PreToolUse": [{"hooks": [{}]}]}}),
            pkg.json_bytes({"hooks": {"PreToolUse": [{"hooks": [{"type": "command", "command": 1}]}]}}),
        ]
        for raw in invalid:
            with self.subTest(defaults=raw):
                path.write_bytes(raw)
                for target in (self.project, self.root / "New"):
                    with self.assertRaises(pkg.PackageError):
                        install.make_plan(self.source, target)
        self.assertFalse((self.root / "New").exists())
        self.assertEqual(before, self.snapshot(self.project, True))

    def test_local_instruction_edits_survive_regeneration_and_patch_updates(self):
        self.apply()
        path = self.project / "AGENTS.md"
        before, content, after = blocks.split_block(path.read_bytes())
        path.write_bytes(b"New local rule.\n" + before + blocks.BEGIN + content + blocks.END + after + b"\nLocal suffix.\n")
        expected_before, _, expected_after = blocks.split_block(path.read_bytes())
        source_path = self.project / "framework/CONTRACT.md"
        source_path.write_bytes(source_path.read_bytes() + b"\nLocal canonical extension.\n")
        pkg.adapters.synchronize(self.project, write=True)
        upstream = self.source / "templates/requirements-spec.md"
        upstream.write_bytes(upstream.read_bytes() + b"\nPackage patch.\n")
        self.apply()
        actual_before, body, actual_after = blocks.split_block(path.read_bytes())
        self.assertEqual(expected_before, actual_before)
        self.assertEqual(expected_after, actual_after)
        self.assertIn(b"Local canonical extension.", body)
        self.assertEqual([], pkg.adapters.synchronize(self.project))

    def test_modified_or_missing_managed_block_is_not_silently_replaced(self):
        self.apply()
        path = self.project / "AGENTS.md"
        original = path.read_bytes()
        path.write_bytes(original.replace(blocks.BEGIN, blocks.BEGIN + b"Unreviewed inner edit.\n"))
        with self.assertRaisesRegex(pkg.adapters.AdapterError, "customization conflicts"):
            pkg.adapters.synchronize(self.project, write=True)
        plan = install.make_plan(self.source, self.project)
        self.assertIn("AGENTS.md", plan["conflicts"])
        path.unlink()
        plan = install.make_plan(self.source, self.project)
        self.assertTrue(any("Missing managed instruction block" in p for p in plan["conflicts"]))
        self.assertFalse(path.exists())

    def test_invalid_project_facts_need_an_explicit_merge(self):
        self.write(self.project, "PROJECT.md", b"# Existing notes\nKeep this history.\n")
        plan, _, _ = self.stage()
        self.assertTrue(any(p.startswith("[render]") for p in plan["conflicts"]))
        merged = self.root / "merged facts.md"
        merged.write_bytes((self.source / "PROJECT.md").read_bytes() + b"\n# Existing notes\nKeep this history.\n")
        self.apply(resolutions={"PROJECT.md": ("file", str(merged))})
        self.assertIn(b"Keep this history.", (self.project / "PROJECT.md").read_bytes())

    def test_native_collisions_require_exact_resolution(self):
        custom = b"Local private agent instructions.\n"
        self.write(self.project, ".claude/agents/coder.md", custom)
        plan, stage, sha = self.stage()
        self.assertIn(".claude/agents/coder.md", plan["conflicts"])
        with self.assertRaises(pkg.PackageError):
            install.apply_plan(stage / "plan.json", sha)
        self.assertEqual(custom, (self.project / ".claude/agents/coder.md").read_bytes())
        self.apply(resolutions={".claude/agents/coder.md": ("incoming", None)})
        self.assertEqual([], pkg.adapters.synchronize(self.project))

    def test_retired_native_alias_is_only_removed_after_exact_selection(self):
        path = ".codex/agents/coder.toml"
        self.write(self.project, path, b'name = "coder"\n')
        plan, _, _ = self.stage()
        self.assertIn(path, plan["conflicts"])
        result = self.apply(resolutions={path: ("incoming", None)})
        self.assertFalse((self.project / path).exists())
        upgrade.rollback(self.project, result["backup"])
        self.assertTrue((self.project / path).exists())

    def add_duplicate_role(self, name="coder"):
        managed = (self.project / (".codex/agents/clo-" + name + ".toml")).read_bytes()
        alias = managed.replace(('name = "clo-' + name + '"').encode(), ('name = "' + name + '"').encode(), 1)
        path = ".codex/agents/" + name + ".toml"
        self.write(self.project, path, alias, 0o600)
        return path, alias

    def test_duplicate_role_upgrade_backs_up_repeats_and_rolls_back(self):
        self.apply()
        path, raw = self.add_duplicate_role()
        original = self.snapshot(self.project)
        plan, _, _ = self.stage()
        self.assertEqual([path], plan["conflicts"])
        self.assertEqual("duplicate-codex-role", plan["configuration_actions"][0]["status"])
        self.assertEqual([path], [r["path"] for r in install.status(self.project)["codex_role_conflicts"]])
        plan, folder, sha = self.stage(roles="deduplicate")
        self.assertEqual([path], plan["deduplicate_codex_roles"])
        self.assertEqual([path], [c["path"] for c in plan["changes"]])
        self.assertIn(b'-name = "coder"', (folder / ("diffs/" + path + ".diff")).read_bytes())
        result = install.apply_plan(folder / "plan.json", sha)
        backup = self.project / ".clo-author/upgrades" / result["backup"]
        self.assertEqual(raw, (backup / "before" / pkg.digest(raw)).read_bytes())
        repeat = install.make_plan(self.source, self.project, roles="deduplicate")
        self.assertFalse(repeat["conflicts"] or repeat["changes"] or repeat["configuration_actions"])
        self.assertEqual([], install.status(self.project)["codex_role_conflicts"])
        self.write(self.project, path, b"later user edit", 0o600)
        with self.assertRaisesRegex(pkg.PackageError, "Concurrent edit"):
            upgrade.rollback(self.project, result["backup"])
        (self.project / path).unlink()
        upgrade.rollback(self.project, result["backup"])
        self.assertEqual(original, self.snapshot(self.project))

    def test_duplicate_role_first_install_creates_the_managed_replacement(self):
        native = pkg.adapters.build_outputs(self.source)[1][".codex/agents/clo-coder.toml"][0]
        path = ".codex/agents/coder.toml"
        alias = native.replace(b'name = "clo-coder"', b'name = "coder"', 1)
        self.write(self.project, path, alias, 0o600)
        self.assertIn(path, self.stage()[0]["conflicts"])
        result = self.apply(roles="deduplicate")
        self.assertFalse((self.project / path).exists())
        self.assertEqual(native, (self.project / ".codex/agents/clo-coder.toml").read_bytes())
        upgrade.rollback(self.project, result["backup"])
        self.assertEqual(alias, (self.project / path).read_bytes())
        self.assertEqual(0o600, (self.project / path).stat().st_mode & 0o777)

    def test_duplicate_role_with_new_upstream_prompt_matches_registered_previous_role(self):
        self.apply()
        path, _ = self.add_duplicate_role()
        body = self.source / "framework/agents/coder.md"
        body.write_bytes(body.read_bytes() + b"\nNew upstream guidance.\n")
        plan, folder, sha = self.stage(roles="deduplicate")
        self.assertFalse(plan["conflicts"])
        finding = next(a for a in plan["configuration_actions"] if a["path"] == path)
        self.assertEqual("installed", finding["reference"])
        install.apply_plan(folder / "plan.json", sha)
        self.assertFalse((self.project / path).exists())
        self.assertIn(b"New upstream guidance.", (self.project / ".codex/agents/clo-coder.toml").read_bytes())

    def test_custom_or_unsupported_role_requires_review_and_unrelated_roles_survive(self):
        self.apply()
        path, original = self.add_duplicate_role()
        other = ".codex/agents/project-expert.toml"
        self.write(self.project, other, b'custom = "retained"\n')
        for raw in (original + b'model = "project-model"\n',
                    original.replace(b'You are a research coder.', b'You are a project-specific coder.'),
                    b'name = "coder"\n'):
            with self.subTest(raw=raw[-50:]):
                self.write(self.project, path, raw, 0o600)
                plan, folder, sha = self.stage(roles="deduplicate")
                self.assertEqual([path], plan["conflicts"])
                self.assertFalse(next(a for a in plan["configuration_actions"] if a["path"] == path)["fixable"])
                with self.assertRaisesRegex(pkg.PackageError, "conflict-free"):
                    install.apply_plan(folder / "plan.json", sha)
                self.assertEqual(raw, (self.project / path).read_bytes())
        self.write(self.project, path, original, 0o600)
        self.apply(roles="deduplicate")
        self.assertEqual(b'custom = "retained"\n', (self.project / other).read_bytes())

    def test_duplicate_role_plan_refuses_stale_alias_and_forged_replacement(self):
        self.apply()
        path, original = self.add_duplicate_role()
        plan, folder, sha = self.stage(roles="deduplicate")
        self.write(self.project, path, original + b"\n", 0o600)
        with self.assertRaisesRegex(pkg.PackageError, "Project changed"):
            install.apply_plan(folder / "plan.json", sha)
        self.write(self.project, path, original, 0o600)
        managed = ".codex/agents/clo-coder.toml"
        before = self.snapshot(self.project)
        forged = dict(plan, changes=plan["changes"] + [{
            "path": managed, "before": upgrade.describe(upgrade.current(self.project, managed)), "after": None}])
        (folder / "plan.json").write_bytes(pkg.json_bytes(forged))
        with self.assertRaisesRegex(pkg.PackageError, "verified duplicate"):
            install.apply_plan(folder / "plan.json", pkg.digest((folder / "plan.json").read_bytes()))
        self.assertEqual(before, self.snapshot(self.project))

    def test_duplicate_role_failed_apply_restores_each_original(self):
        self.apply()
        first, _ = self.add_duplicate_role()
        second, _ = self.add_duplicate_role("writer")
        original = self.snapshot(self.project)
        _, folder, sha = self.stage(roles="deduplicate")
        unlink = Path.unlink
        def fail_second(file, *args, **kwargs):
            if file == self.project / second:
                raise OSError("injected alias removal failure")
            return unlink(file, *args, **kwargs)
        with patch.object(Path, "unlink", fail_second):
            with self.assertRaisesRegex(OSError, "injected alias"):
                install.apply_plan(folder / "plan.json", sha)
        self.assertEqual(original, self.snapshot(self.project))
        self.assertTrue((self.project / first).is_file())

    def test_hook_and_role_repairs_can_share_one_transaction(self):
        self.apply()
        alias, _ = self.add_duplicate_role()
        settings_path = ".claude/settings.json"
        config = json.loads((self.project / settings_path).read_bytes())
        config["hooks"]["PreToolUse"].append(self.legacy_guard())
        self.write(self.project, settings_path, pkg.json_bytes(config), 0o600)
        before = self.snapshot(self.project)
        plan, folder, sha = self.stage(roles="deduplicate", hooks="deduplicate")
        self.assertFalse(plan["conflicts"])
        self.assertEqual({alias, settings_path, ".clo-author.json"}, {c["path"] for c in plan["changes"]})
        result = install.apply_plan(folder / "plan.json", sha)
        repeat = install.make_plan(self.source, self.project)
        self.assertFalse(repeat["conflicts"] or repeat["changes"])
        upgrade.rollback(self.project, result["backup"])
        self.assertEqual(before, self.snapshot(self.project))

    def test_edited_managed_role_cannot_certify_an_alias_as_installed_duplicate(self):
        self.apply()
        alias, raw = self.add_duplicate_role()
        managed = ".codex/agents/clo-coder.toml"
        custom = raw.replace(b"You are a research coder.", b"You are a custom coder.")
        self.write(self.project, alias, custom)
        self.write(self.project, managed, custom.replace(b'name = "coder"', b'name = "clo-coder"', 1))
        plan, _, _ = self.stage(roles="deduplicate", resolutions={managed: ("incoming", None)})
        self.assertEqual([alias], plan["conflicts"])
        self.assertFalse(next(n for n in plan["configuration_actions"] if n["path"] == alias)["fixable"])

    def test_historical_claude_fixture_migrates_then_updates_and_rolls_back(self):
        fixture = ROOT / "tests/fixtures/legacy-clo-author"
        manifest = json.loads((fixture / "fixture.json").read_text())
        for name, sha in manifest["sha256"].items():
            data = (fixture / name).read_bytes()
            self.assertEqual(sha, hashlib.sha256(data).hexdigest())
            self.write(self.project, name, data)
        originals = self.snapshot(self.project)
        plan, _, _ = self.stage()
        self.assertEqual("migrate", plan["operation"])
        choices = {p: ("local", None) if p in blocks.ENTRYPOINTS else ("incoming", None)
                   for p in plan["conflicts"]}
        migrated = self.apply(resolutions=choices)
        self.assertEqual([], pkg.adapters.synchronize(self.project))
        path = self.source / "templates/requirements-spec.md"
        path.write_bytes(path.read_bytes() + b"\nNext patch.\n")
        updated = self.apply()
        upgrade.rollback(self.project, updated["backup"])
        upgrade.rollback(self.project, migrated["backup"])
        self.assertEqual(originals, self.snapshot(self.project))

    def test_legacy_provenance_plan_status_and_target_preservation(self):
        raw = self.legacy_provenance_fixture()
        record = json.loads(raw)
        before = self.snapshot(self.project, True)
        listing = {p.relative_to(self.project) for p in self.project.rglob("*")}
        expected = {"record": record, "sha256": pkg.digest(raw), "verified_baseline": False}
        for mode in ("auto", "migrate"):
            plan, folder, _ = self.stage(mode=mode)
            self.assertEqual("migrate", plan["operation"])
            self.assertEqual("conflicts", plan["status"])
            self.assertEqual(expected, plan["legacy_provenance"])
            self.assertIn("CLAUDE.md", plan["conflicts"])
            self.assertIn(".claude/rules/workflow.md", plan["conflicts"])
            staged = json.loads((folder / "plan.json").read_text())
            self.assertEqual(expected, staged["legacy_provenance"])
            self.assertTrue((folder / "diffs/.clo-author.json.diff").is_file())
        info = install.status(self.project)
        self.assertEqual("migrate", info["detected_mode"])
        self.assertTrue(info["migration_required"])
        self.assertFalse(info["installed"])
        self.assertEqual(expected, info["legacy_provenance"])
        self.assertEqual("not_observed", info["native_execution"])
        self.assertEqual("not_assessed", info["native_trust"])
        self.assertEqual(before, self.snapshot(self.project, True))
        self.assertEqual(listing, {p.relative_to(self.project) for p in self.project.rglob("*")})

    def test_legacy_provenance_without_note_and_explicit_intent(self):
        record = json.loads(self.legacy_provenance_fixture())
        del record["note"]
        self.write(self.project, ".clo-author.json", pkg.json_bytes(record))
        self.assertEqual("migrate", install.classify(self.project))
        # Empty baseline directories can remain after a completed rollback.
        empty_baseline = self.project / ".clo-author/baseline"
        empty_baseline.mkdir(parents=True)
        self.assertEqual("migrate", install.classify(self.project))
        empty_baseline.rmdir()
        for mode in ("new", "adopt", "upgrade"):
            with self.assertRaisesRegex(pkg.PackageError, "Requested mode does not match"):
                install.make_plan(self.source, self.project, mode=mode)
        with self.assertRaisesRegex(pkg.PackageError, "Pre-shared-source"):
            install.make_plan(self.source, self.project, baseline=self.source)

    def test_legacy_provenance_unknown_or_malformed_record_is_not_migration(self):
        original = json.loads(self.legacy_provenance_fixture())
        cases = [dict(original, **{key: value}) for key, value in (
            ("files", {}), ("source", {}), ("integration", {}), ("custom", "unknown"),
            ("schema_version", 1), ("schema_version", 2), ("schema_version", 3),
            ("schema_version", 999), ("schema_version", None),
            ("project_name", ""), ("project_name", 42), ("note", ["not a string"]),
            ("clo_author_commit", "not-a-commit"), ("clo_author_commit", "abc"),
            ("clo_author_commit_date", "2026-02-30"), ("scaffolded_on", "2026-9-2"),
            ("scaffolded_from", ""), ("scaffolded_from", "repo\nextra-line"))]
        cases.append({k: v for k, v in original.items() if k != "project_name"})
        raw_cases = [pkg.json_bytes(record) for record in cases]
        raw_cases.extend((b'{bad json', b'[]', b'{"project_name":"one","project_name":"two"}'))
        for index, raw in enumerate(raw_cases):
            with self.subTest(case=index):
                self.write(self.project, ".clo-author.json", raw)
                before = self.snapshot(self.project, True)
                for mode in ("auto", "migrate", "adopt"):
                    with self.assertRaises((pkg.PackageError, pkg.adapters.AdapterError, ValueError)):
                        install.make_plan(self.source, self.project, mode=mode)
                with self.assertRaises((pkg.PackageError, pkg.adapters.AdapterError, ValueError)):
                    install.status(self.project)
                self.assertEqual(before, self.snapshot(self.project, True))

    def test_legacy_provenance_does_not_hide_missing_anchors_or_modern_claims(self):
        self.legacy_provenance_fixture()
        anchor = self.project / ".claude/rules/agents.md"
        anchor_bytes = anchor.read_bytes()
        anchor.unlink()
        with self.assertRaises(pkg.PackageError):
            install.make_plan(self.source, self.project)
        self.write(self.project, ".claude/rules/agents.md", anchor_bytes)
        cases = ((".clo-author/baseline/invalid", b"unknown baseline"),
                 ("framework/manifest.json", b'{"template_version":"old","skills":[],"agents":[]}'),
                 ("framework/manifest.json", b'{bad manifest'),
                 ("framework/generated-manifest.json", b'{}'),
                 (".clo-author/upgrades/unfinished/journal.json", b'{"status":"prepared"}'))
        for path, data in cases:
            with self.subTest(path=path, data=data):
                target = self.project / path
                self.write(self.project, path, data)
                before = self.snapshot(self.project, True)
                for mode in ("auto", "migrate"):
                    with self.assertRaises(pkg.PackageError):
                        install.make_plan(self.source, self.project, mode=mode)
                self.assertEqual(before, self.snapshot(self.project, True))
                target.unlink()
                # Remove only the empty directories created by this case.
                parent = target.parent
                while parent != self.project and not any(parent.iterdir()):
                    next_parent = parent.parent
                    parent.rmdir()
                    parent = next_parent

    def test_legacy_provenance_migration_backup_update_and_rollback(self):
        raw = self.legacy_provenance_fixture()
        alias = ".codex/agents/coder.toml"
        self.write(self.project, alias, b'name = "coder"\n', 0o600)
        originals = self.snapshot(self.project)
        plan, _, _ = self.stage()
        self.assertIn(alias, plan["conflicts"])
        choices = {p: ("local", None) if p in blocks.ENTRYPOINTS else ("incoming", None)
                   for p in plan["conflicts"]}
        migrated = self.apply(resolutions=choices)
        backup = self.project / ".clo-author/upgrades" / migrated["backup"]
        self.assertEqual(raw, (backup / "before" / pkg.digest(raw)).read_bytes())
        self.assertFalse((self.project / alias).exists())
        self.assertEqual([], pkg.adapters.synchronize(self.project))
        self.assertEqual([], install.make_plan(self.source, self.project)["changes"])
        self.assertEqual("upgrade", install.status(self.project)["detected_mode"])
        path = self.source / "templates/requirements-spec.md"
        path.write_bytes(path.read_bytes() + b"\nA subsequent package patch.\n")
        updated = self.apply()
        upgrade.rollback(self.project, updated["backup"])
        upgrade.rollback(self.project, migrated["backup"])
        self.assertEqual(originals, self.snapshot(self.project))
        self.assertEqual("migrate", install.classify(self.project))

    def test_legacy_provenance_change_invalidates_reviewed_plan(self):
        self.legacy_provenance_fixture()
        plan, _, _ = self.stage()
        choices = {p: ("local", None) if p in blocks.ENTRYPOINTS else ("incoming", None)
                   for p in plan["conflicts"]}
        _, folder, sha = self.stage(resolutions=choices)
        path = self.project / ".clo-author.json"
        path.write_bytes(path.read_bytes() + b"\n")
        before = self.snapshot(self.project, True)
        with self.assertRaisesRegex(pkg.PackageError, "Project changed after planning"):
            install.apply_plan(folder / "plan.json", sha)
        self.assertEqual(before, self.snapshot(self.project, True))

    def test_schema2_project_updates_and_old_tools_refuse_schema3(self):
        old = self.root / "old source"
        shutil.copytree(self.source, old)
        # Historical tooling used path-only seed lists and project-shaped sources.
        inputs = pkg.scaffold_sources(self.source)
        for destination, origin in inputs.items():
            self.write(old, destination, (self.source / origin).read_bytes())
        self.write(old, "scripts/scaffold_manifest.txt", ("\n".join(inputs) + "\n").encode())
        fixture = ROOT / "tests/fixtures/schema2-runtime"
        for name, sha in json.loads((fixture / "fixture.json").read_text())["sha256"].items():
            data = (fixture / name).read_bytes()
            self.assertEqual(sha, hashlib.sha256(data).hexdigest())
            self.write(old, name, data)
        target = self.root / "Schema Two"
        run = subprocess.run([sys.executable, str(old / "scripts/framework_package.py"), target.name,
                              "--dest", str(target.parent)], capture_output=True, text=True)
        self.assertEqual(0, run.returncode, run.stderr)
        self.assertEqual(2, json.loads((target / ".clo-author.json").read_text())["schema_version"])
        self.apply(target)
        self.assertEqual(3, json.loads((target / ".clo-author.json").read_text())["schema_version"])
        before = self.snapshot(target)
        run = subprocess.run([sys.executable, str(old / "scripts/upgrade_project.py"), "plan",
                              "--source", str(old), "--project", str(target)], capture_output=True, text=True)
        self.assertNotEqual(0, run.returncode)
        self.assertIn("Unsupported project metadata schema", run.stderr)
        self.assertEqual(before, self.snapshot(target))

    def test_successive_updates_keep_deletions_local_changes_and_ci_exclusion(self):
        self.apply()
        local = self.project / "templates/requirements-spec.md"
        local.write_bytes(local.read_bytes() + b"\nLocal change.\n")
        deleted = self.project / "templates/decision-log-entry.md"
        if not deleted.exists():
            deleted = next(p for p in (self.project / "templates").glob("*.md") if p != local)
        deleted_name = deleted.relative_to(self.project).as_posix()
        deleted.unlink()
        new_path = "templates/new-package-file.md"
        self.add_release_asset(new_path, b"New package asset.\n")
        ci = self.source / blocks.PAPER_CI
        ci.write_bytes(ci.read_bytes() + b"\n# New CI revision\n")
        self.apply()
        self.assertEqual(b"New package asset.\n", (self.project / new_path).read_bytes())
        self.assertFalse(deleted.exists())
        self.assertIn(b"Local change.", local.read_bytes())
        self.assertFalse((self.project / blocks.PAPER_CI).exists())
        (self.source / new_path).unlink()
        manifest = self.source / "framework/distribution.json"
        release = json.loads(manifest.read_text())
        release["managed"].remove(new_path)
        manifest.write_bytes(pkg.json_bytes(release))
        self.apply()
        self.assertFalse((self.project / new_path).exists())
        self.assertFalse((self.project / deleted_name).exists())

    def test_layout_migration_preserves_research_and_rolls_back(self):
        self.apply()
        original = self.snapshot(self.project)
        config = json.loads((self.project / "project-layout.json").read_text())
        config["manuscript"].update(directory="paper", figures="Figures", bibliography="paper/references.bib")
        resolution = self.write(self.root, "reviewed-layout.json", json.dumps(config).encode())
        self.write(self.project, "paper/main.tex", b"Existing manuscript bytes\n")
        self.write(self.project, "paper/Figures/original.pdf", b"Existing exhibit bytes\n")
        research = {p: (self.project / p).read_bytes() for p in ("paper/main.tex", "paper/Figures/original.pdf", "manuscript/PROMOTIONS.md")}
        result = self.apply(resolutions={"project-layout.json": ("file", str(resolution))})
        self.assertEqual(config, json.loads((self.project / "project-layout.json").read_text()))
        self.assertFalse((self.project / "paper/PROMOTIONS.md").exists())
        self.assertIn('"paper/Figures/**"', (self.project / ".claude/rules/explorations.md").read_text())
        self.assertIn("paper/main.tex", (self.project / "AGENTS.md").read_text())
        self.assertEqual("paper/main.tex", install.status(self.project)["project_layout"]["main"])
        self.assertFalse(self.stage()[0]["changes"])
        upgrade.rollback(self.project, result["backup"])
        self.assertEqual(original["project-layout.json"], self.snapshot(self.project)["project-layout.json"])
        self.assertEqual([], pkg.adapters.synchronize(self.project))
        self.assertEqual(research, {p: (self.project / p).read_bytes() for p in research})

    def test_layout_preserved_when_upstream_defaults_change(self):
        config = json.loads((ROOT / "framework/distribution/project-layout-defaults.json").read_text())
        config["manuscript"].update(directory="paper", figures="Figures", bibliography="paper/references.bib")
        self.write(self.project, "project-layout.json", json.dumps(config).encode())
        self.apply()
        expected = (self.project / "project-layout.json").read_bytes()
        path = self.source / "framework/distribution/project-layout-defaults.json"
        defaults = json.loads(path.read_text()); defaults["manuscript"]["main"] = "new-default.tex"
        path.write_text(json.dumps(defaults))
        self.add_release_asset("templates/layout-update-test.md", b"Upstream addition\n")
        self.apply()
        self.assertEqual(expected, (self.project / "project-layout.json").read_bytes())
        self.assertTrue((self.project / "templates/layout-update-test.md").is_file())
        plan, _, _ = self.stage()
        self.assertFalse(plan["conflicts"])
        self.assertFalse(plan["changes"])
        with self.assertRaisesRegex(pkg.PackageError, "never replaced"):
            self.stage(resolutions={"project-layout.json": ("incoming", None)})

    def test_invalid_layout_migration_refused_before_project_changes(self):
        self.apply()
        before = self.snapshot(self.project, True)
        resolution = self.write(self.root, "invalid-layout.json", b'{"schema_version":2}')
        plan, folder, sha = self.stage(resolutions={"project-layout.json": ("file", str(resolution))})
        self.assertEqual("conflicts", plan["status"])
        self.assertTrue(plan["conflicts"])
        with self.assertRaises(pkg.PackageError):
            install.apply_plan(folder / "plan.json", sha)
        self.assertEqual(before, self.snapshot(self.project, True))

    def test_overlapping_package_and_local_edits_are_conflicts(self):
        self.apply()
        name = "templates/requirements-spec.md"
        for folder, extra in ((self.project, b"local"), (self.source, b"upstream")):
            p = folder / name
            p.write_bytes(p.read_bytes() + extra)
        plan, _, _ = self.stage()
        self.assertIn(name, plan["conflicts"])
        self.apply(resolutions={name: ("local", None)})
        self.assertTrue((self.project / name).read_bytes().endswith(b"local"))

    def test_stale_source_target_plan_and_blob_are_refused(self):
        for mutation in ("source", "target", "plan", "blob"):
            with self.subTest(mutation=mutation):
                plan, stage, sha = self.stage()
                saved = None
                if mutation == "source":
                    p = self.source / "framework/CONTRACT.md"
                    saved = (p, p.read_bytes()); p.write_bytes(saved[1] + b"change")
                elif mutation == "target":
                    p = self.project / "AGENTS.md"
                    saved = (p, p.read_bytes()); p.write_bytes(saved[1] + b"change")
                elif mutation == "plan":
                    (stage / "plan.json").write_bytes((stage / "plan.json").read_bytes() + b" ")
                else:
                    p = next((stage / "files").iterdir()); p.write_bytes(b"changed blob")
                before = self.snapshot(self.project, True)
                with self.assertRaises(pkg.PackageError):
                    install.apply_plan(stage / "plan.json", sha)
                self.assertEqual(before, self.snapshot(self.project, True))
                if saved:
                    saved[0].write_bytes(saved[1])

    def test_unsafe_roots_case_collisions_and_explicit_mode_mismatch(self):
        with self.assertRaises(pkg.PackageError):
            install.make_plan(self.source, self.project, mode="new")
        with self.assertRaises(pkg.PackageError):
            install.make_plan(self.source, self.project, self.project / "review")
        link = self.root / "project link"
        link.symlink_to(self.project)
        with self.assertRaises(pkg.PackageError):
            install.make_plan(self.source, link)
        self.write(self.project, "Framework/foreign.txt", b"Do not change")
        with self.assertRaisesRegex(pkg.PackageError, "Case-colliding"):
            install.make_plan(self.source, self.project)

    def test_corrupt_ancestry_cannot_fall_back_to_adoption(self):
        for data in (b'{"schema_version":999}', b'{"schema_version":3,"files":{}}', b'{bad json'):
            self.write(self.project, ".clo-author.json", data)
            before = self.snapshot(self.project, True)
            with self.assertRaises((pkg.PackageError, pkg.adapters.AdapterError, ValueError)):
                install.make_plan(self.source, self.project, mode="adopt")
            self.assertEqual(before, self.snapshot(self.project, True))

    def test_rollback_restores_adopted_config_and_refuses_later_edits(self):
        self.write(self.project, ".claude/settings.json", b'{"hooks": {}, "custom": 5}\n', 0o600)
        before = self.snapshot(self.project)
        result = self.apply()
        target = self.project / "framework/CONTRACT.md"
        prior = target.read_bytes(); target.write_bytes(prior + b"Later edit")
        with self.assertRaisesRegex(pkg.PackageError, "Concurrent edit preserved"):
            upgrade.rollback(self.project, result["backup"])
        target.write_bytes(prior)
        upgrade.rollback(self.project, result["backup"])
        self.assertEqual(before, self.snapshot(self.project))

    def test_failed_install_recovers_original_bytes_and_modes(self):
        plan, stage, sha = self.stage()
        before = self.snapshot(self.project)
        put = pkg.put
        triggered = []
        def fail_once(root, name, item):
            if root == self.project and name.startswith("framework/") and not triggered:
                triggered.append(True)
                raise OSError("simulated installation failure")
            return put(root, name, item)
        with patch.object(pkg, "put", side_effect=fail_once):
            with self.assertRaisesRegex(OSError, "simulated installation failure"):
                install.apply_plan(stage / "plan.json", sha)
        self.assertTrue(triggered)
        self.assertEqual(before, self.snapshot(self.project))
        states = [json.loads(p.read_text()) for p in (self.project / ".clo-author/upgrades").glob("*/journal.json")]
        self.assertEqual(["rolled-back"], [s["status"] for s in states])

    def test_missing_dependency_and_concurrent_installer_are_refused(self):
        path = self.source / "scripts/project_integration.py"
        path.unlink()
        with self.assertRaises(pkg.PackageError):
            install.make_plan(self.source, self.project)
        self.write(self.source, "scripts/project_integration.py", (ROOT / "scripts/project_integration.py").read_bytes())
        distribution = self.source / "framework/distribution.json"
        original = distribution.read_bytes()
        old_label = json.loads(original)
        old_label["schema_version"] = 1
        distribution.write_bytes(pkg.json_bytes(old_label))
        with self.assertRaisesRegex(pkg.PackageError, "Unsupported distribution schema"):
            install.make_plan(self.source, self.project)
        distribution.write_bytes(original)
        _, stage, sha = self.stage()
        with upgrade.lock(self.project):
            with self.assertRaisesRegex(pkg.PackageError, "Another upgrade/rollback"):
                install.apply_plan(stage / "plan.json", sha)

    def test_failed_new_creation_retries_as_new_with_full_skeleton(self):
        target = self.root / "Retried New Project"
        _, stage, sha = self.stage(target)
        put = pkg.put
        triggered = []
        def fail_once(root, name, item):
            if root == target and name == "framework/CONTRACT.md" and not triggered:
                triggered.append(True)
                raise OSError("simulated new creation failure")
            return put(root, name, item)
        with patch.object(pkg, "put", side_effect=fail_once):
            with self.assertRaises(OSError):
                install.apply_plan(stage / "plan.json", sha)
        self.assertEqual("new", install.classify(target))
        self.apply(target, mode="new")
        self.assertTrue((target / "README.md").exists())
        self.assertTrue((target / "data/raw/.gitkeep").exists())
        self.assertEqual([], pkg.adapters.synchronize(target))

    def test_new_creation_retries_after_failure_before_a_journal_exists(self):
        for failed_path in (".clo-author/upgrades/.gitignore", "transaction.json", "journal.json"):
            with self.subTest(failed_path=failed_path):
                target = self.root / ("Setup failure " + Path(failed_path).name)
                _, stage, sha = self.stage(target)
                put = pkg.put
                triggered = []
                def fail_once(root, name, item):
                    if name == failed_path and not triggered:
                        triggered.append(True)
                        raise OSError("simulated transaction setup failure")
                    return put(root, name, item)
                with patch.object(pkg, "put", side_effect=fail_once):
                    with self.assertRaises(OSError):
                        install.apply_plan(stage / "plan.json", sha)
                self.assertEqual("new", install.classify(target))
                self.apply(target)
                self.assertTrue((target / "README.md").exists())
                self.assertTrue((target / "data/raw/.gitkeep").exists())

    def test_relocation_and_cli_use_installed_runtime_without_git(self):
        self.apply()
        moved = self.root / "Moved Project"
        self.project.rename(moved); self.project = moved
        self.assertEqual([], pkg.adapters.synchronize(moved))
        with patch.dict(os.environ, {"PATH": ""}):
            self.assertEqual([], install.make_plan(self.source, moved)["changes"])
        result = subprocess.run([sys.executable, str(moved / "scripts/apply_clo_author.py"), "status",
                                 "--project", str(moved)], capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertTrue(json.loads(result.stdout)["installed"])


if __name__ == "__main__":
    unittest.main()
