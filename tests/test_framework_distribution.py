"""Preservation, stale-plan, failure/recovery, and relocation tests on disposable projects."""

from pathlib import Path
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import framework_package as pkg
import upgrade_project as upgrade


class DistributionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="clo distribution ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.source = self.root / "release with spaces"
        self.source.mkdir()
        for name, item in pkg.load_release(ROOT).items():
            pkg.put(self.source, name, item)
        # Preserve source-to-default mappings, rather than project destination aliases.
        for name in ("framework/distribution/claude-defaults.json", "framework/distribution/codex-defaults.json"):
            pkg.put(self.source, name, pkg.read_file(ROOT, name))
        manifest = (ROOT / "scripts/scaffold_manifest.txt").read_text()
        pkg.put(self.source, "scripts/scaffold_manifest.txt", {"data": manifest.encode(), "mode": 0o644})
        for origin in pkg.scaffold_sources(ROOT).values():
            pkg.put(self.source, origin, pkg.read_file(ROOT, origin))
        self.name = 'Research "quoted" & spaces'
        pkg.scaffold(self.source, self.name, self.root, r"Finance\Energy", "Research Lab")
        self.project = self.root / self.name
        self.path = "templates/requirements-spec.md"
        self.original = (self.source / self.path).read_bytes()
        self.stage_number = 0
        self.reviewed = {}

    def stage(self, **kwargs):
        self.stage_number += 1
        folder = self.root / ("stage " + str(self.stage_number))
        plan = upgrade.make_plan(self.source, self.project, folder, **kwargs)
        self.reviewed[folder] = pkg.digest((folder / "plan.json").read_bytes())
        return folder, plan

    def source_change(self, value=b"\nUpstream revision.\n", path=None):
        path = path or self.path
        p = self.source / path
        p.write_bytes(p.read_bytes() + value)

    def snapshot(self):
        return upgrade.inventory(self.project)

    def assert_clean_adapters(self):
        self.assertEqual([], pkg.adapters.synchronize(self.project))

    def test_new_scaffold_metadata_inventory_no_git_and_relocation(self):
        data = json.loads((self.project / ".clo-author.json").read_text())
        self.assertEqual(3, data["schema_version"])
        self.assertEqual(self.name, data["project_name"])
        self.assertIsNone(data["source"]["dirty"])
        self.assertEqual(pkg.fingerprint(pkg.load_release(self.source)), data["source"]["content_sha256"])
        self.assertNotIn(str(self.source), (self.project / ".clo-author.json").read_text())
        self.assertFalse((self.project / ".git").exists())
        self.assertIn(r"Finance\Energy", (self.project / "PROJECT.md").read_text())
        for host in (".claude", ".agents"):
            self.assertEqual(17, len(list((self.project / host / "skills").glob("*/SKILL.md"))))
        self.assertEqual(22, len(list((self.project / ".codex/agents").glob("*.toml"))))
        moved = self.root / "relocated project"
        self.project.rename(moved)
        self.project = moved
        self.assert_clean_adapters()
        self.source_change()
        folder, plan = self.stage()
        self.assertFalse(plan["conflicts"])
        result = upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assertEqual("applied", result["status"])
        self.assert_clean_adapters()

    def test_scaffold_and_upgrade_without_git_installed(self):
        self.source_change()
        with patch.dict(os.environ, {"PATH": ""}):
            name = "Git unavailable"
            pkg.scaffold(self.source, name, self.root)
            folder, plan = self.stage()
            self.assertFalse(plan["conflicts"])
            result = upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assertEqual("applied", result["status"])
        project = self.root / name
        source = json.loads((project / ".clo-author.json").read_text())["source"]
        for field in ("commit", "commit_date", "remote", "dirty"):
            self.assertIsNone(source[field], field)
        self.assertEqual(pkg.fingerprint(pkg.load_release(self.source)), source["content_sha256"])
        self.assertFalse((project / ".git").exists())
        self.assertEqual(self.original + b"\nUpstream revision.\n", (self.project / self.path).read_bytes())

    def test_omitted_runtime_manifest_entries_refuse_scaffold_and_upgrade(self):
        manifest = self.source / "framework/distribution.json"
        original = manifest.read_text()
        before = self.snapshot()
        cases = ("framework/runtime/context.py", "framework/runtime/guard.py",
                 "scripts/session_guards.py", ".claude/hooks/pre-compact.py", ".codex/hooks/session-guard.py")
        for name in cases:
            with self.subTest(path=name):
                value = json.loads(original)
                value["managed"].remove(name)
                manifest.write_text(json.dumps(value))
                with self.assertRaisesRegex(pkg.PackageError, "Required runtime dependency omitted"):
                    pkg.scaffold(self.source, "Incomplete release", self.root)
                with self.assertRaisesRegex(pkg.PackageError, "Required runtime dependency omitted"):
                    upgrade.make_plan(self.source, self.project, self.root / "incomplete stage")
                self.assertFalse((self.root / "Incomplete release").exists())
                self.assertFalse((self.root / "incomplete stage").exists())
                self.assertEqual(before, self.snapshot())
        manifest.write_text(original)

    def test_scaffold_rejects_bad_names_existing_folders_and_symlinks(self):
        for name in (".", "..", "../elsewhere", "a/b", "a\\b", "line\nbreak", " "):
            with self.subTest(name=name), self.assertRaises(pkg.PackageError):
                pkg.scaffold(self.source, name, self.root)
        sentinel = self.project / "keep.txt"
        sentinel.write_text("keep")
        with self.assertRaises(pkg.PackageError):
            pkg.scaffold(self.source, self.name, self.root)
        link = self.root / "linked parent"
        link.symlink_to(self.project, target_is_directory=True)
        with self.assertRaises(pkg.PackageError):
            pkg.scaffold(self.source, "new", link)
        self.assertEqual("keep", sentinel.read_text())

    def test_dry_runs_leave_target_and_parent_unchanged(self):
        before = self.snapshot()
        listing = set(self.root.iterdir())
        dry = pkg.scaffold(self.source, "dry new", self.root, dry_run=True)
        self.source_change()
        plan = upgrade.make_plan(self.source, self.project)
        self.assertTrue(plan["changes"])
        self.assertEqual(before, self.snapshot())
        self.assertEqual(listing, set(self.root.iterdir()))
        self.assertFalse((self.project / ".clo-author/upgrades/upgrade.lock").exists())
        actual = pkg.scaffold(self.source, "dry new", self.root)
        self.assertEqual(dry["files"], actual["files"])

    def test_legacy_directory_extra_becomes_local_and_survives_upgrade_and_rollback(self):
        # Recreate the verified ancestry of a file swept into a directory-based release.
        old = json.loads((self.project / "framework/distribution.json").read_text())
        old["schema_version"] = 2
        old["managed"] = [p for p in old["managed"] if not p.startswith("templates/")]
        if "templates" not in old["managed"]:
            old["managed"].append("templates")
        old.setdefault("exclude", [])
        extra = "templates/legacy-local.md"
        record = self.project / ".clo-author.json"
        meta = json.loads(record.read_text())
        for path, data in (("framework/distribution.json", pkg.json_bytes(old)), (extra, b"OLDER_PRIVATE_FILE\n")):
            item = {"kind": "managed", "data": data, "mode": 0o644}
            pkg.put(self.project, path, item)
            for name, blob in pkg.baseline_files({path: item}).items():
                pkg.put(self.project, name, blob)
            meta["files"][path] = pkg.metadata({path: item}, meta["source"], self.name)["files"][path]
        record.write_bytes(pkg.json_bytes(meta))
        self.source_change()
        before = self.snapshot()
        stage, plan = self.stage()
        self.assertNotIn(extra, {c["path"] for c in plan["changes"]})
        self.assertIn(extra, {n["path"] for n in plan["configuration_actions"]
                              if n["status"] == "preserved-legacy-extra"})
        self.assertFalse(plan["conflicts"])
        self.assertFalse(any(b"OLDER_PRIVATE_FILE" in p.read_bytes() for p in stage.rglob("*") if p.is_file()))
        result = upgrade.apply_plan(stage / "plan.json", self.reviewed[stage])
        self.assertEqual(b"OLDER_PRIVATE_FILE\n", (self.project / extra).read_bytes())
        self.assertNotIn(extra, json.loads(record.read_text())["files"])
        self.assertFalse(upgrade.make_plan(self.source, self.project)["changes"])
        upgrade.rollback(self.project, result["backup"])
        self.assertEqual(before, self.snapshot())

    def test_scaffold_excludes_local_settings_state_raw_and_native_extras(self):
        extras = {".claude/settings.local.json": "private-token-marker",
                  ".claude/state/data-mirror.json": '{"root":"/private/other/data"}',
                  ".codex/config.toml": 'model = "unexpected"',
                  ".agents/skills/private/SKILL.md": "private skill",
                  "data/raw/private.csv": "private input", "manuscript/main.tex": "private paper"}
        for name, text in extras.items():
            pkg.put(self.source, name, {"data": text.encode(), "mode": 0o600})
        config = json.loads((self.source / ".claude/settings.json").read_text())
        config["permissions"] = {"allow": ["Bash(*)"]}
        (self.source / ".claude/settings.json").write_text(json.dumps(config))
        pkg.scaffold(self.source, "Clean", self.root)
        clean = self.root / "Clean"
        for name in extras:
            self.assertFalse((clean / name).exists(), name)
        self.assertNotIn("permissions", json.loads((clean / ".claude/settings.json").read_text()))
        self.assertFalse((clean / "data/mirror").exists())

    def test_missing_manifest_input_and_unsafe_destination_fail_before_writes(self):
        (self.source / "scripts/run_hook.py").unlink()
        with self.assertRaises(pkg.PackageError):
            pkg.scaffold(self.source, "Bad", self.root)
        self.assertFalse((self.root / "Bad").exists())
        manifest = self.source / "framework/distribution.json"
        value = json.loads(manifest.read_text())
        value["managed"] = ["../escape"]
        manifest.write_text(json.dumps(value))
        with self.assertRaises(pkg.PackageError):
            pkg.load_release(self.source)

    def test_three_way_local_only_upstream_only_identical_and_conflict(self):
        local = self.project / self.path
        local.write_bytes(self.original + b"\nLocal only.\n")
        _, plan = self.stage()
        self.assertEqual("local-change", next(a["decision"] for a in plan["actions"] if a["path"] == self.path))
        self.assertFalse(plan["conflicts"])
        self.source_change()
        folder, plan = self.stage()
        self.assertIn(self.path, plan["conflicts"])
        for name in ("base", "local", "incoming"):
            self.assertTrue((folder / "comparisons" / self.path / name).is_file())
        with self.assertRaises(pkg.PackageError):
            upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        local.write_bytes((self.source / self.path).read_bytes())
        _, plan = self.stage()
        self.assertFalse(plan["conflicts"])
        local.write_bytes(self.original)
        folder, plan = self.stage()
        self.assertEqual("upstream-change", next(a["decision"] for a in plan["actions"] if a["path"] == self.path))
        upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assertEqual((self.source / self.path).read_bytes(), local.read_bytes())
        self.assert_clean_adapters()

    def test_deletions_and_new_path_collision(self):
        local = self.project / self.path
        local.unlink()
        _, plan = self.stage()
        self.assertFalse(plan["conflicts"])
        self.source_change()
        _, plan = self.stage()
        self.assertIn(self.path, plan["conflicts"])
        local.write_bytes(self.original + b"local change")
        (self.source / self.path).unlink()
        # A broken release is distinct from a file deliberately retired in the inventory.
        with self.assertRaises(pkg.PackageError):
            self.stage()
        manifest = self.source / "framework/distribution.json"
        value = json.loads(manifest.read_text())
        value["managed"].remove(self.path)
        manifest.write_bytes(pkg.json_bytes(value))
        _, plan = self.stage()
        self.assertIn(self.path, plan["conflicts"])
        local.write_bytes(self.original)
        folder, plan = self.stage()
        self.assertFalse(plan["conflicts"])
        upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assertFalse(local.exists())
        for root, data in ((self.project, b"local"), (self.source, b"upstream")):
            (root / "templates/new-file.md").write_bytes(data)
        preview = upgrade.make_plan(self.source, self.project)
        self.assertIn("templates/new-file.md", preview["excluded_extras"])
        self.assertFalse(preview["changes"])
        value["managed"].append("templates/new-file.md")
        manifest.write_bytes(pkg.json_bytes(value))
        _, plan = self.stage()
        self.assertIn("templates/new-file.md", plan["conflicts"])

    def test_explicit_resolutions_and_repeat_upgrade_keep_correct_ancestry(self):
        local = self.project / self.path
        custom = self.original + b"\nLocal retained.\n"
        local.write_bytes(custom)
        self.source_change()
        folder, plan = self.stage(resolutions={self.path: ("local", None)})
        self.assertFalse(plan["conflicts"])
        upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        meta = json.loads((self.project / ".clo-author.json").read_text())["files"][self.path]
        self.assertEqual(pkg.digest(custom), meta["installed_sha256"])
        self.assertEqual(pkg.digest((self.source / self.path).read_bytes()), meta["baseline_sha256"])
        self.assertNotEqual(meta["installed_sha256"], meta["baseline_sha256"])
        _, plan = self.stage()
        self.assertFalse(plan["conflicts"])
        self.source_change(b"\nNext release.\n")
        _, plan = self.stage()
        self.assertIn(self.path, plan["conflicts"])
        resolved = self.root / "resolved.md"
        resolved.write_bytes(custom + b"\nReviewed merged content.\n")
        folder, plan = self.stage(resolutions={self.path: ("file", str(resolved))})
        upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assertEqual(resolved.read_bytes(), local.read_bytes())
        self.assert_clean_adapters()

    def test_project_customizations_research_state_and_unrelated_native_files_preserved(self):
        extras = {".claude/settings.local.json": "private", ".claude/state/data-mirror.json": "local mirror",
                  ".codex/config.toml": "local model", "data/raw/input.csv": "immutable",
                  "manuscript/main.tex": "research", "manuscript/PROMOTIONS.md": "ledger",
                  ".agents/skills/local/SKILL.md": "my skill", ".codex/agents/personal.toml": "my role"}
        for name, text in extras.items():
            pkg.put(self.project, name, {"data": text.encode(), "mode": 0o600})
        mirror = self.root / "external mirror"
        mirror.mkdir()
        (self.project / "data/mirror").symlink_to(mirror, target_is_directory=True)
        profile = self.project / "framework/references/personal-style-guide.md"
        profile.write_text(profile.read_text() + "\nProject voice.\n")
        pkg.adapters.synchronize(self.project, write=True)
        config = self.project / ".claude/settings.json"
        config.write_text(config.read_text().rstrip() + "\n")
        protected = {p: (self.project / p).read_bytes() for p in pkg.CUSTOM}
        self.source_change()
        folder, plan = self.stage()
        self.assertFalse(plan["conflicts"])
        upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assertEqual(protected, {p: (self.project / p).read_bytes() for p in pkg.CUSTOM})
        for name, text in extras.items():
            self.assertEqual(text, (self.project / name).read_text())
        self.assertEqual(str(mirror), os.readlink(self.project / "data/mirror"))

    def test_customized_generated_views_conflict_until_explicitly_reconciled(self):
        native = ".claude/agents/coder.md"
        (self.project / native).write_text((self.project / native).read_text() + "\nLocal native edit.\n")
        folder, plan = self.stage()
        self.assertIn(native, plan["conflicts"])
        before = self.snapshot()
        with self.assertRaises(pkg.PackageError):
            upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assertEqual(before, self.snapshot())
        folder, plan = self.stage(resolutions={native: ("incoming", None)})
        upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assert_clean_adapters()

    def test_stale_source_target_and_tampered_stage_are_refused(self):
        self.source_change()
        folder, _ = self.stage()
        before = self.snapshot()
        self.source_change(b"later")
        with self.assertRaisesRegex(pkg.PackageError, "Source changed"):
            upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assertEqual(before, self.snapshot())
        folder, _ = self.stage()
        (self.project / "templates/new-local.md").write_text("new local")
        before = self.snapshot()
        with self.assertRaisesRegex(pkg.PackageError, "Project changed"):
            upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assertEqual(before, self.snapshot())
        folder, plan = self.stage()
        change = next(c for c in plan["changes"] if c["after"])
        (folder / "files" / change["after"]["sha256"]).write_text("tampered")
        with self.assertRaisesRegex(pkg.PackageError, "hash mismatch"):
            upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assertEqual(before, self.snapshot())

    def test_plan_cannot_claim_raw_data_or_existing_hook_settings(self):
        self.source_change()
        folder, plan = self.stage()
        before = self.snapshot()
        for path in ("data/raw/overwrite.csv", "../outside", ".git/config", ".claude/settings.json"):
            candidate = dict(plan, changes=[dict(plan["changes"][0], path=path,
                before=upgrade.describe(upgrade.current(self.project, ".claude/settings.json")))])
            (folder / "plan.json").write_bytes(pkg.json_bytes(candidate))
            # Test the ownership boundary even when the caller supplies this malformed plan's digest.
            self.reviewed[folder] = pkg.digest((folder / "plan.json").read_bytes())
            with self.subTest(path=path), self.assertRaises(pkg.PackageError):
                upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
            self.assertEqual(before, self.snapshot())

    def test_rollback_restores_exact_content_and_modes_but_refuses_later_edits(self):
        local = self.project / self.path
        local.write_bytes(self.original + b"\nPrivate customization.\n")
        local.chmod(0o600)
        self.source_change()
        before = self.snapshot()
        folder, _ = self.stage(resolutions={self.path: ("incoming", None)})
        result = upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        local.write_bytes(local.read_bytes() + b"\nLater edit.\n")
        changed = self.snapshot()
        with self.assertRaisesRegex(pkg.PackageError, "Concurrent edit preserved"):
            upgrade.rollback(self.project, result["backup"])
        self.assertEqual(changed, self.snapshot())
        local.write_bytes((self.source / self.path).read_bytes())
        upgrade.rollback(self.project, result["backup"])
        self.assertEqual(before, self.snapshot())
        self.assertEqual(0o600, local.stat().st_mode & 0o777)

    def test_failed_apply_recovers_without_losing_existing_files(self):
        self.source_change()
        before = self.snapshot()
        folder, _ = self.stage()
        original_put = pkg.put
        failed = []
        def fail_once(root, name, item):
            if root == self.project and name == self.path and not failed:
                failed.append(True)
                raise OSError("injected write failure")
            return original_put(root, name, item)
        with patch.object(pkg, "put", side_effect=fail_once):
            with self.assertRaisesRegex(OSError, "injected"):
                upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assertTrue(failed)
        self.assertEqual(before, self.snapshot())
        states = list((self.project / ".clo-author/upgrades").glob("*/journal.json"))
        self.assertEqual("rolled-back", json.loads(states[0].read_text())["status"])

    def test_hook_definition_changes_are_reported_without_replacing_configuration(self):
        path = self.source / "framework/distribution/claude-defaults.json"
        config = json.loads(path.read_text())
        config["hooks"]["SessionEnd"][0]["hooks"][0]["timeout"] = 2
        path.write_text(json.dumps(config))
        old = (self.project / ".claude/settings.json").read_bytes()
        folder, plan = self.stage()
        self.assertTrue(plan["configuration_actions"])
        result = upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assertTrue(result["configuration_actions"])
        self.assertEqual(old, (self.project / ".claude/settings.json").read_bytes())
        (self.project / ".claude/settings.json").write_bytes(path.read_bytes())
        _, repeated = self.stage()
        self.assertFalse(repeated["configuration_actions"])

    def test_deleted_native_configuration_is_not_silently_reenabled(self):
        for path in (".claude/settings.json", ".codex/hooks.json"):
            (self.project / path).unlink()
        folder, plan = self.stage()
        self.assertFalse(plan["conflicts"])
        self.assertEqual(2, len(plan["configuration_actions"]))
        upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        for path in (".claude/settings.json", ".codex/hooks.json"):
            self.assertFalse((self.project / path).exists())

    def test_private_modes_survive_generation_baselines_upgrade_and_regeneration(self):
        profile = "framework/references/personal-style-guide.md"
        defaults = json.loads((self.source / "framework/distribution.json").read_text())["preserve"]
        (self.source / defaults[profile]).chmod(0o600)
        pkg.scaffold(self.source, "Private", self.root)
        private = self.root / "Private"
        meta = json.loads((private / ".clo-author.json").read_text())
        blob = meta["files"][profile]["baseline_sha256"]
        for path in (profile, ".claude/references/personal-style-guide.md", ".clo-author/baseline/" + blob):
            self.assertEqual(0o600, (private / path).stat().st_mode & 0o777, path)
        native = self.project / ".claude/agents/coder.md"
        native.chmod(0o600)
        self.source_change()
        folder, plan = self.stage()
        self.assertNotIn(".claude/agents/coder.md", plan["conflicts"])
        upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assertEqual(0o600, native.stat().st_mode & 0o777)
        canonical = self.project / "framework/agents/coder.md"
        canonical.write_text(canonical.read_text() + "\nNew supported guidance.\n")
        pkg.adapters.synchronize(self.project, write=True)
        self.assertEqual(0o600, native.stat().st_mode & 0o777)
        private_profile = self.project / "framework/references/domain-profile.md"
        private_profile.chmod(0o600)
        self.assertTrue(pkg.adapters.synchronize(self.project))
        pkg.adapters.synchronize(self.project, write=True)
        self.assertEqual(0o600, (self.project / ".claude/references/domain-profile.md").stat().st_mode & 0o777)

    def test_mutated_plan_and_backup_cannot_authorize_different_content(self):
        self.source_change()
        folder, plan = self.stage()
        before = self.snapshot()
        forged = b"Content absent from the reviewed package"
        sha = pkg.digest(forged)
        (folder / "files" / sha).write_bytes(forged)
        target = next(c for c in plan["changes"] if c["path"] == self.path)
        target["after"]["sha256"] = sha
        (folder / "plan.json").write_bytes(pkg.json_bytes(plan))
        with self.assertRaisesRegex(pkg.PackageError, "Reviewed plan hash mismatch"):
            upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assertEqual(before, self.snapshot())
        folder, _ = self.stage()
        result = upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        backup = self.project / ".clo-author/upgrades" / result["backup"]
        tx = backup / "transaction.json"
        transaction = json.loads(tx.read_text())
        changed_record = next(c for c in transaction["changes"] if c["path"] == self.path)
        self.assertIsNotNone(changed_record["before"])
        changed_record["before"] = None
        tx.write_bytes(pkg.json_bytes(transaction))
        after = self.snapshot()
        with self.assertRaisesRegex(pkg.PackageError, "transaction hash mismatch"):
            upgrade.rollback(self.project, result["backup"])
        self.assertEqual(after, self.snapshot())

    def test_missing_or_corrupt_baseline_never_guesses_ancestry(self):
        path = self.project / ".clo-author.json"
        original = path.read_bytes()
        path.write_text('{"clo_author_commit":"old-label"}')
        before = self.snapshot()
        with self.assertRaisesRegex(pkg.PackageError, "No verified upgrade baseline"):
            self.stage()
        self.assertEqual(before, self.snapshot())
        folder, plan = self.stage(baseline=self.source)
        self.assertFalse(plan["conflicts"])
        upgrade.apply_plan(folder / "plan.json", self.reviewed[folder])
        self.assertEqual(3, json.loads(path.read_text())["schema_version"])
        path.write_bytes(original)
        data = json.loads(original)
        first = next(iter(data["files"].values()))["baseline_sha256"]
        (self.project / ".clo-author/baseline" / first).write_text("corrupt")
        with self.assertRaisesRegex(pkg.PackageError, "Corrupt baseline bytes"):
            self.stage()

    def test_unknown_schema_and_stage_inside_project_are_refused(self):
        before = self.snapshot()
        with self.assertRaises(pkg.PackageError):
            upgrade.make_plan(self.source, self.project, self.project / "stage")
        path = self.source / "framework/distribution.json"
        data = json.loads(path.read_text());data["schema_version"] = 999
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(pkg.PackageError, "Unsupported distribution schema"):
            self.stage()
        self.assertEqual(before, self.snapshot())

    def test_future_project_schema_is_not_downgraded_by_an_external_baseline(self):
        path = self.project / ".clo-author.json"
        data = json.loads(path.read_text());data["schema_version"] = 999
        path.write_text(json.dumps(data))
        before = self.snapshot()
        with self.assertRaisesRegex(pkg.PackageError, "Unsupported project metadata schema"):
            self.stage(baseline=self.source)
        self.assertEqual(before, self.snapshot())

    def test_generated_registry_cannot_claim_and_delete_runtime_or_sources(self):
        path = self.project / "framework/generated-manifest.json"
        original = path.read_bytes()
        for name in ("scripts/run_hook.py", "framework/CONTRACT.md", ".claude/hooks/session-guard.py"):
            data = json.loads(original)
            data["files"][name] = {"sha256": pkg.digest((self.project / name).read_bytes()),
                                    "source": "framework/CONTRACT.md"}
            path.write_bytes(pkg.json_bytes(data))
            before = self.snapshot()
            with self.subTest(name=name), self.assertRaisesRegex(pkg.PackageError, "Unsafe generated ownership"):
                self.stage()
            self.assertEqual(before, self.snapshot())


if __name__ == "__main__":
    unittest.main()
