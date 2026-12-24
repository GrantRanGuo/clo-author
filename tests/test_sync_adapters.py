"""Focused behavior tests for safe, deterministic native adapter generation."""

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from metadata_parsers import frontmatter, load_yaml, tomllib


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
SPEC = importlib.util.spec_from_file_location("sync_adapters", Path(__file__).resolve().parents[1] / "scripts/sync_adapters.py")
SYNC = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SYNC)


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.manifest = {
            "schema_version": 1,
            "template_version": "test-v1",
            "skills": [{"name": "promote", "description": "Use /promote to publish.",
                        "claude_metadata": {"argument-hint": "<path>", "allowed-tools": "Read,Bash",
                                            "user-invocable": True, "disable-model-invocation": True}},
                       {"name": "review", "description": "Review work.", "claude_metadata": {}}],
            "agents": [{"name": "coder", "description": "Empirical coder.",
                        "claude_metadata": {"tools": "Read, Write, Bash", "model": "inherit"}}],
            "retired": [".codex/agents/coder.toml"],
            "entrypoints": {"CLAUDE.md": "framework/adapters/claude-entry.md",
                            "AGENTS.md": "framework/adapters/codex-entry.md"},
        }
        self.put("PROJECT.md", "# Project\n**Project:** Test Research\n**Institution:** Lab\n**Field:** Finance\n**Branch:** main\n\nOutput organization: by-script\n")
        self.put("framework/CONTRACT.md", "# Shared contract\nProtect raw data.\n")
        for host in ("claude", "codex"):
            self.put("framework/adapters/{}-entry.md".format(host), "# Host\n\n{{PROJECT_METADATA}}\n\n{{CONTRACT}}\n\nUse `/review`.\n")
        self.put("framework/agents/coder.md", 'Empirical role: run `/review` on "results".\nDo not use https://example.com/review or /review/file.md.\n')
        self.put("framework/skills/promote/workflow.md", '# Promote\nUse `/promote` with `$ARGUMENTS`.\n')
        self.put("framework/skills/review/workflow.md", "# Review\nCheck evidence.\n")
        self.put("framework/skills/review/templates/report.tex", b"\\section{Results}\n\x00")
        self.put("framework/skills/review/gotchas.md", "# Gotchas\nRead this first.\n")
        self.put("framework/rules/safety.md", '---\npaths:\n  - "data/**"\n---\n\nProtect raw inputs.\n')
        self.put("framework/references/domain-profile.md", "# Domain\nFinance.\n")
        self.save_manifest()

    def put(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)

    def save_manifest(self):
        self.put("framework/manifest.json", json.dumps(self.manifest))

    def snapshot(self):
        return {path.relative_to(self.root).as_posix(): path.read_bytes()
                for path in self.root.rglob("*") if path.is_file() and not path.is_symlink()}

    def write(self, **kwargs):
        return SYNC.synchronize(self.root, write=True, **kwargs)

    def test_literal_skill_template_renders_both_hosts(self):
        example = (Path(__file__).resolve().parents[1] / "templates/skill-template.md").read_text()
        self.assertEqual(1, example.count("```json\n"))
        self.assertEqual(1, example.count("```markdown\n"))
        entry = json.loads(example.split("```json\n")[1].split("\n```")[0])
        body = example.split("```markdown\n")[1].split("\n```")[0]
        self.assertEqual("result-inventory", entry["name"])
        self.assertFalse(body.startswith("---"))
        self.assertNotIn("disable-model-invocation", entry["claude_metadata"])
        self.manifest["skills"].append(entry)
        self.put("framework/skills/result-inventory/workflow.md", body + "\n")
        for explicit in (False, True):
            if explicit:
                entry["claude_metadata"]["disable-model-invocation"] = True
            self.save_manifest()
            self.write()
            self.assertFalse(SYNC.synchronize(self.root))
            for host, trigger in ((".claude", "/result-inventory"), (".agents", "$result-inventory")):
                folder = self.root / host / "skills/result-inventory"
                path = folder / "SKILL.md"
                header = frontmatter(path)
                self.assertEqual(entry["name"], header["name"])
                self.assertIn(trigger, path.read_text())
                self.assertIn("explorations/<slug>/output/", path.read_text())
                self.assertIn("in chat", path.read_text())
                if host == ".claude":
                    self.assertEqual("Read,Glob", header["allowed-tools"])
                    self.assertIs(True, header.get("user-invocable", True))
                    self.assertIs(explicit, header.get("disable-model-invocation", False))
                else:
                    self.assertEqual({"name", "description"}, set(header))
                    policy = folder / "agents/openai.yaml"
                    self.assertEqual(explicit, policy.exists())
                    if explicit:
                        self.assertIs(False, load_yaml(policy.read_text())["policy"]["allow_implicit_invocation"])

    def baseline(self, names):
        records = {name: {"sha256": hashlib.sha256((self.root / name).read_bytes()).hexdigest()}
                   for name in names}
        self.put("baseline.json", json.dumps({"files": records}))
        return "baseline.json"

    def test_generation_is_idempotent_and_check_is_read_only(self):
        initial = self.snapshot()
        self.assertTrue(SYNC.synchronize(self.root))
        self.assertEqual(initial, self.snapshot())
        self.assertTrue(self.write())
        generated = self.snapshot()
        self.assertEqual([], self.write())
        self.assertEqual([], SYNC.synchronize(self.root))
        self.assertEqual(generated, self.snapshot())

    def test_bootstrap_requires_exact_original_hash_and_retires_legacy(self):
        self.put("CLAUDE.md", "Original customized project entrypoint\n")
        self.put(".codex/agents/coder.toml", 'name = "coder"\n')
        baseline = self.baseline(["CLAUDE.md", ".codex/agents/coder.toml"])
        before = self.snapshot()
        with self.assertRaisesRegex(SYNC.AdapterError, "No files written"):
            self.write()
        self.assertEqual(before, self.snapshot())
        self.write(bootstrap=baseline)
        self.assertFalse((self.root / ".codex/agents/coder.toml").exists())
        self.assertIn("Test Research", (self.root / "CLAUDE.md").read_text())
        with self.assertRaisesRegex(SYNC.AdapterError, "only allowed before"):
            self.write(bootstrap=baseline)

    def test_changed_bootstrap_target_blocks_entire_import(self):
        self.put("CLAUDE.md", "Original\n")
        baseline = self.baseline(["CLAUDE.md"])
        self.put("CLAUDE.md", "Changed after inventory\n")
        before = self.snapshot()
        with self.assertRaisesRegex(SYNC.AdapterError, "CLAUDE.md"):
            self.write(bootstrap=baseline)
        self.assertEqual(before, self.snapshot())

    def test_source_and_target_drift_are_detected_and_local_edits_protected(self):
        self.write()
        self.put("framework/skills/review/workflow.md", "Revised policy.\n")
        self.assertIn("changed: .agents/skills/review/SKILL.md", SYNC.synchronize(self.root))
        self.write()
        self.put(".claude/agents/coder.md", "Locally calibrated empirical coder.\n")
        self.put("framework/skills/review/workflow.md", "Another policy change.\n")
        before = self.snapshot()
        self.assertIn("changed: .claude/agents/coder.md", SYNC.synchronize(self.root))
        with self.assertRaisesRegex(SYNC.AdapterError, "Local or unmanaged file"):
            self.write()
        self.assertEqual(before, self.snapshot())

    def test_deleted_output_is_detected_and_restored(self):
        self.write()
        (self.root / ".agents/skills/review/SKILL.md").unlink()
        self.assertIn("missing: .agents/skills/review/SKILL.md", SYNC.synchronize(self.root))
        self.write()
        self.assertEqual([], SYNC.synchronize(self.root))

    def test_stale_generated_resource_removed_only_if_unchanged(self):
        self.write()
        unchanged_target = (self.root / ".agents/skills/review/gotchas.md").read_bytes()
        source = self.root / "framework/skills/review/gotchas.md"
        source.unlink()
        self.assertIn("stale: .agents/skills/review/gotchas.md", SYNC.synchronize(self.root))
        self.put(".agents/skills/review/gotchas.md", "Local improvements.\n")
        before = self.snapshot()
        with self.assertRaisesRegex(SYNC.AdapterError, "customized stale file"):
            self.write()
        self.assertEqual(before, self.snapshot())
        self.put(".agents/skills/review/gotchas.md", unchanged_target)
        self.write()
        self.assertFalse((self.root / ".agents/skills/review/gotchas.md").exists())
        self.assertFalse((self.root / ".claude/skills/review/gotchas.md").exists())

    def test_retired_unmanaged_file_requires_matching_baseline(self):
        self.put(".codex/agents/coder.toml", "An unregistered legacy definition.\n")
        before = self.snapshot()
        with self.assertRaisesRegex(SYNC.AdapterError, "Unverified or customized stale file"):
            self.write()
        self.assertEqual(before, self.snapshot())

    def test_custom_files_preserved_but_unexpected_research_roles_reported(self):
        self.put(".agents/skills/local/SKILL.md", "Personal skill.\n")
        self.put(".codex/agents/other-package.toml", "Personal unrelated agent.\n")
        self.write()
        self.assertEqual([], SYNC.synchronize(self.root))
        self.put(".codex/agents/clo-obsolete.toml", "Possible stale generated role.\n")
        self.assertIn("unexpected role (preserved): .codex/agents/clo-obsolete.toml", SYNC.synchronize(self.root))
        before = self.snapshot()
        with self.assertRaisesRegex(SYNC.AdapterError, "Unmanaged research role"):
            self.write()
        self.assertEqual(before, self.snapshot())
        self.assertEqual("Personal skill.\n", (self.root / ".agents/skills/local/SKILL.md").read_text())

    def test_rejects_path_escape_symlinks_and_invalid_parents_before_writes(self):
        for name in ("../escape", "/tmp/escape", "framework/../escape", "framework//escape", "framework\\escape"):
            with self.subTest(name=name), self.assertRaises(SYNC.AdapterError):
                SYNC.safe_path(self.root, name)
        (self.root / ".agents").symlink_to(self.root / "elsewhere", target_is_directory=True)
        before = self.snapshot()
        with self.assertRaisesRegex(SYNC.AdapterError, "Symlink"):
            self.write()
        self.assertEqual(before, self.snapshot())
        (self.root / ".agents").unlink()
        self.put(".agents", "Parent path is an ordinary file")
        before = self.snapshot()
        with self.assertRaisesRegex(SYNC.AdapterError, "Parent is not a directory"):
            self.write()
        self.assertEqual(before, self.snapshot())

    def test_rejects_symlink_source_and_output_leaf(self):
        source = self.root / "framework/skills/review/gotchas.md"
        source.unlink()
        source.symlink_to(self.root / "framework/CONTRACT.md")
        with self.assertRaisesRegex(SYNC.AdapterError, "Symlink"):
            self.write()
        source.unlink()
        self.put("framework/skills/review/gotchas.md", "Local source.\n")
        self.write()
        target = self.root / ".agents/skills/review/SKILL.md"
        target.unlink()
        target.symlink_to(self.root / "framework/CONTRACT.md")
        with self.assertRaisesRegex(SYNC.AdapterError, "Symlink"):
            self.write()

    def test_registry_cannot_authorize_protected_file_removal(self):
        self.write()
        for name in ("data/raw/important.csv", ".claude/hooks/protect-files.sh", ".claude/settings.json"):
            self.put(name, "Protected.\n")
            registry_path = self.root / "framework/generated-manifest.json"
            registry = json.loads(registry_path.read_text())
            registry["files"][name] = {"sha256": hashlib.sha256(b"Protected.\n").hexdigest(), "source": "framework/CONTRACT.md"}
            self.put("framework/generated-manifest.json", json.dumps(registry))
            before = self.snapshot()
            with self.subTest(name=name), self.assertRaisesRegex(SYNC.AdapterError, "outside adapter ownership"):
                self.write()
            self.assertEqual(before, self.snapshot())
            del registry["files"][name]
            self.put("framework/generated-manifest.json", json.dumps(registry))

    def test_unknown_registry_schema_refuses_changes(self):
        self.write()
        registry_path = self.root / "framework/generated-manifest.json"
        registry = json.loads(registry_path.read_text())
        registry["schema_version"] = 99
        self.put("framework/generated-manifest.json", json.dumps(registry))
        before = self.snapshot()
        with self.assertRaisesRegex(SYNC.AdapterError, "Unsupported generated manifest schema"):
            self.write()
        self.assertEqual(before, self.snapshot())

    def test_native_role_skill_policy_scopes_and_project_projection(self):
        self.write()
        skill = (self.root / ".agents/skills/promote/SKILL.md").read_text()
        header = skill.split("---", 2)[1]
        self.assertEqual({"name", "description"}, set(load_yaml(header)))
        self.assertIn("`$promote`", skill)
        self.assertIn("request arguments", skill)
        policy = (self.root / ".agents/skills/promote/agents/openai.yaml").read_text()
        self.assertIs(load_yaml(policy)["policy"]["allow_implicit_invocation"], False)
        self.assertFalse((self.root / ".agents/skills/review/agents/openai.yaml").exists())
        claude = (self.root / ".claude/skills/promote/SKILL.md").read_text()
        self.assertIs(load_yaml(claude.split("---", 2)[1])["disable-model-invocation"], True)
        self.assertIn("`/promote`", claude)
        role = (self.root / ".codex/agents/clo-coder.toml").read_text()
        # A TOML parser catches escapes and syntax a JSON-scalar approximation misses.
        fields = tomllib.loads(role)
        self.assertEqual({"name", "description", "developer_instructions"}, set(fields))
        self.assertEqual("clo-coder", fields["name"])
        self.assertIn("`$review`", fields["developer_instructions"])
        self.assertIn("https://example.com/review", fields["developer_instructions"])
        self.assertIn("/review/file.md", fields["developer_instructions"])
        self.assertIn('"results"', fields["developer_instructions"])
        rule = (self.root / ".claude/rules/safety.md").read_text()
        self.assertTrue(rule.startswith('---\npaths:\n  - "data/**"\n---\n'))
        for target in ("CLAUDE.md", "AGENTS.md"):
            entry = (self.root / target).read_text()
            self.assertIn("**Project:** Test Research", entry)
            self.assertIn("Output organization: by-script", entry)
            self.assertIn("Protect raw data.", entry)
            self.assertNotIn("{{", entry)
        self.assertEqual((self.root / "framework/skills/review/templates/report.tex").read_bytes(),
                         (self.root / ".agents/skills/review/templates/report.tex").read_bytes())

    def test_invocation_translation_has_command_boundaries(self):
        text = '`/review` (/promote path) " /review", /review; /review\nhttps://example.com/review /review/file /review.md x/review //.review /reviewer'
        converted = SYNC.codex_text(text, ["review", "promote"])
        self.assertEqual('`$review` ($promote path) " $review", $review; $review\nhttps://example.com/review /review/file /review.md x/review //.review /reviewer', converted)

    def test_markdown_resources_translate_native_invocation(self):
        self.put("framework/skills/review/gotchas.md", "Use `/promote` with `$ARGUMENTS`.\n")
        self.write()
        codex = (self.root / ".agents/skills/review/gotchas.md").read_text()
        claude = (self.root / ".claude/skills/review/gotchas.md").read_text()
        self.assertIn("`$promote` with `request arguments`", codex)
        self.assertIn("`/promote` with `$ARGUMENTS`", claude)
        self.assertIn("framework/skills/review/gotchas.md", codex)

    def test_template_only_skill_is_selected_by_scaffold_script_presence(self):
        self.manifest["skills"][1]["template_only"] = True
        self.save_manifest()
        self.write()
        self.assertFalse((self.root / ".agents/skills/review/SKILL.md").exists())
        self.put("scripts/new_research_project.sh", "#!/bin/sh\n")
        self.write()
        self.assertTrue((self.root / ".agents/skills/review/SKILL.md").exists())
        self.assertTrue((self.root / ".claude/skills/review/templates/report.tex").exists())
        (self.root / "scripts/new_research_project.sh").unlink()
        self.write()
        self.assertFalse((self.root / ".agents/skills/review/SKILL.md").exists())
        self.assertFalse((self.root / ".claude/skills/review/templates/report.tex").exists())

    def test_cli_default_does_not_write_and_exit_codes_identify_drift(self):
        before = self.snapshot()
        command = [sys.executable, str(Path(SYNC.__file__)), "--root", str(self.root)]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertEqual(before, self.snapshot())
        result = subprocess.run(command + ["--write"], capture_output=True, text=True, check=False)
        self.assertEqual(0, result.returncode, result.stderr)
        result = subprocess.run(command + ["--check"], capture_output=True, text=True, check=False)
        self.assertEqual(0, result.returncode, result.stderr)


if __name__ == "__main__":
    unittest.main()
