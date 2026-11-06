"""Parse the current exported host records independently of their renderer."""

import json
from pathlib import Path
import unittest

from metadata_parsers import frontmatter, load_yaml, tomllib, yaml


ROOT = Path(__file__).resolve().parents[1]


class NativeMetadataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((ROOT / "framework/manifest.json").read_text(encoding="utf-8"))

    def test_codex_roles_parse_as_toml_and_inherit_host_model(self):
        for record in self.manifest["agents"]:
            name = "clo-" + record["name"]
            with self.subTest(role=name):
                path = ROOT / ".codex/agents" / (name + ".toml")
                role = tomllib.loads(path.read_text(encoding="utf-8"))
                self.assertEqual({"name", "description", "developer_instructions"}, set(role))
                self.assertEqual(name, role["name"])
                for key in ("description", "developer_instructions"):
                    self.assertIsInstance(role[key], str)
                    self.assertTrue(role[key].strip(), (name, key))

    def test_claude_roles_parse_as_yaml_and_inherit_host_model(self):
        for record in self.manifest["agents"]:
            name = record["name"]
            with self.subTest(role=name):
                role = frontmatter(ROOT / ".claude/agents" / (name + ".md"))
                self.assertEqual(name, role["name"])
                self.assertIsInstance(role["description"], str)
                self.assertTrue(role["description"].strip())
                self.assertIn(role.get("model", "inherit"), ("inherit",))
                self.assertNotIn("reasoning_effort", role)

    def test_skill_headers_have_native_types_and_matching_identity(self):
        for record in self.manifest["skills"]:
            name = record["name"]
            for host in (".claude", ".agents"):
                with self.subTest(host=host, skill=name):
                    metadata = frontmatter(ROOT / host / "skills" / name / "SKILL.md")
                    self.assertEqual(name, metadata["name"])
                    self.assertIsInstance(metadata["description"], str)
                    self.assertTrue(metadata["description"].strip())
                    if host == ".agents":
                        self.assertEqual({"name", "description"}, set(metadata))
                    else:
                        for key in ("user-invocable", "disable-model-invocation"):
                            if key in metadata:
                                self.assertIs(type(metadata[key]), bool, (name, key))

    def test_explicit_invocation_policy_survives_native_boolean_parsing(self):
        for record in self.manifest["skills"]:
            name = record["name"]
            claude = frontmatter(ROOT / ".claude/skills" / name / "SKILL.md")
            policy_path = ROOT / ".agents/skills" / name / "agents/openai.yaml"
            explicit = claude.get("disable-model-invocation", False)
            with self.subTest(skill=name):
                if explicit:
                    policy = load_yaml(policy_path.read_text(encoding="utf-8"))
                    self.assertIs(policy["policy"]["allow_implicit_invocation"], False)
                else:
                    self.assertFalse(policy_path.exists())

    def test_claude_rule_scopes_parse_as_lists_of_paths(self):
        for source in (ROOT / "framework/rules").glob("*.md"):
            with self.subTest(rule=source.name):
                exported = ROOT / ".claude/rules" / source.name
                if not source.read_text(encoding="utf-8").startswith("---\n"):
                    self.assertFalse(exported.read_text(encoding="utf-8").startswith("---\n"))
                    continue
                source_metadata = frontmatter(source)
                metadata = frontmatter(exported)
                self.assertEqual(source_metadata, metadata)
                self.assertIsInstance(metadata["paths"], list)
                self.assertTrue(metadata["paths"])
                for pattern in metadata["paths"]:
                    self.assertIsInstance(pattern, str)
                    self.assertTrue(pattern)

    def test_hook_defaults_parse_without_importing_local_settings(self):
        expected_events = {"PreToolUse", "PostToolUse", "PreCompact", "SessionStart", "SessionEnd"}
        for host, native in (("claude", ".claude/settings.json"), ("codex", ".codex/hooks.json")):
            default = ROOT / "framework/distribution" / (host + "-defaults.json")
            for path in (default, ROOT / native):
                with self.subTest(path=str(path.relative_to(ROOT))):
                    config = json.loads(path.read_text(encoding="utf-8"))
                    if path == default:
                        self.assertEqual({"hooks"}, set(config))
                    self.assertTrue(expected_events.issubset(config["hooks"]))
                    for event in expected_events:
                        self.assertIsInstance(config["hooks"][event], list)
                        self.assertTrue(config["hooks"][event])
                        for group in config["hooks"][event]:
                            self.assertIsInstance(group["hooks"], list)
                            self.assertTrue(group["hooks"])
                            for hook in group["hooks"]:
                                self.assertEqual("command", hook["type"])
                                self.assertIsInstance(hook["command"], str)
                                self.assertTrue(hook["command"].strip())
                                self.assertIs(type(hook["timeout"]), int)
                                self.assertGreater(hook["timeout"], 0)

    def test_parsers_reject_ambiguous_keys_and_invalid_serialization(self):
        for text in ('name: first\nname: second\n', 'name: [unterminated\n'):
            with self.subTest(text=text), self.assertRaises(yaml.YAMLError):
                load_yaml(text)
        for text in ('name = "first"\nname = "second"\n', 'name = "bad\\q"\n'):
            with self.subTest(text=text), self.assertRaises(tomllib.TOMLDecodeError):
                tomllib.loads(text)


if __name__ == "__main__":
    unittest.main()
