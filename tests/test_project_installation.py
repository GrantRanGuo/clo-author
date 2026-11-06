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
        for line in manifest.decode().splitlines():
            path = line.split("#", 1)[0].strip()
            if path:
                self.write(self.source, path, (ROOT / path).read_bytes())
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
        self.write(self.source, new_path, b"New package asset.\n")
        ci = self.source / blocks.PAPER_CI
        ci.write_bytes(ci.read_bytes() + b"\n# New CI revision\n")
        self.apply()
        self.assertFalse(deleted.exists())
        self.assertIn(b"Local change.", local.read_bytes())
        self.assertFalse((self.project / blocks.PAPER_CI).exists())
        (self.source / new_path).unlink()
        self.apply()
        self.assertFalse((self.project / new_path).exists())
        self.assertFalse((self.project / deleted_name).exists())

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
