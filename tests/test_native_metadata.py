"""Parse the current exported host records independently of their renderer."""

import json
from pathlib import Path
import re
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
                    self.assertNotRegex(metadata["description"], r"(?i)\breplaces\b|context-status")
                    if host == ".agents":
                        self.assertEqual({"name", "description"}, set(metadata))
                    else:
                        self.assertEqual(record.get("claude_metadata", {}).get("argument-hint"),
                                         metadata.get("argument-hint"))
                        for key in ("user-invocable", "disable-model-invocation"):
                            if key in metadata:
                                self.assertIs(type(metadata[key]), bool, (name, key))

    def test_coherence_preapproves_only_the_three_diagnostics_in_claude(self):
        skill = next(s for s in self.manifest["skills"] if s["name"] == "coherence")
        expected = (
            "Read,Grep,Glob,"
            "Bash(python3 scripts/project_layout.py show),"
            "Bash(python3 scripts/paper_coherence.py --help),"
            "Bash(python3 scripts/paper_coherence.py --json)"
        )
        claude = frontmatter(ROOT / ".claude/skills/coherence/SKILL.md")
        codex = frontmatter(ROOT / ".agents/skills/coherence/SKILL.md")
        self.assertEqual(expected, skill["claude_metadata"]["allowed-tools"])
        self.assertEqual(expected, claude["allowed-tools"])
        self.assertEqual({"name": "coherence", "description": skill["description"]}, codex)

    def test_explain_preapproves_only_the_status_command_in_claude(self):
        skill = next(s for s in self.manifest["skills"] if s["name"] == "explain")
        expected = (
            "Read,Grep,Glob,Bash(python3 scripts/explainer_status.py check "
            "quality_reports/explainers/*/evidence.json --script * --json),Task"
        )
        claude = frontmatter(ROOT / ".claude/skills/explain/SKILL.md")
        codex = frontmatter(ROOT / ".agents/skills/explain/SKILL.md")
        self.assertEqual(expected, skill["claude_metadata"]["allowed-tools"])
        self.assertEqual(expected, claude["allowed-tools"])
        self.assertEqual({"name": "explain", "description": skill["description"]}, codex)

    def test_review_preapproves_only_reads_search_and_delegation_in_claude(self):
        skill = next(s for s in self.manifest["skills"] if s["name"] == "review")
        expected = "Read,Grep,Glob,Task"
        claude = frontmatter(ROOT / ".claude/skills/review/SKILL.md")
        codex = frontmatter(ROOT / ".agents/skills/review/SKILL.md")
        self.assertEqual(expected, skill["claude_metadata"]["allowed-tools"])
        self.assertEqual(expected, claude["allowed-tools"])
        self.assertEqual({"name": "review", "description": skill["description"]}, codex)

    def test_tools_preapproves_only_reads_search_and_delegation_in_claude(self):
        skill = next(s for s in self.manifest["skills"] if s["name"] == "tools")
        expected = "Read,Grep,Glob,Task"
        claude = frontmatter(ROOT / ".claude/skills/tools/SKILL.md")
        codex = frontmatter(ROOT / ".agents/skills/tools/SKILL.md")
        self.assertEqual(expected, skill["claude_metadata"]["allowed-tools"])
        self.assertEqual(expected, claude["allowed-tools"])
        self.assertEqual({"name": "tools", "description": skill["description"]}, codex)

    def test_installation_routes_match_the_host_and_keep_scaffold_template_only(self):
        for host, entry, command in ((".claude", "CLAUDE.md", "/tools"), (".agents", "AGENTS.md", "$tools")):
            with self.subTest(host=host):
                route = command + " install --scaffold-only"
                self.assertIn(route, (ROOT / entry).read_text())
                for skill in ("scaffold", "tools"):
                    workflow = (ROOT / host / "skills" / skill / "SKILL.md").read_text()
                    self.assertIn(route, workflow)
                    self.assertIn("--framework-only", workflow)
                    self.assertIn("--scaffold-groups data,explorations,reference", workflow)
                    self.assertIn("status --project", workflow)
                    self.assertIn("framework/distribution/INSTALLATION.md", workflow)
                tools = (ROOT / host / "skills/tools/SKILL.md").read_text()
                for option in ("--mode new", "--mode adopt", "--mode migrate", "--mode upgrade",
                               "--stage", "--expect-sha256", "plan_sha256", "research_scaffold"):
                    self.assertIn(option, tools)
        scaffold = next(s for s in self.manifest["skills"] if s["name"] == "scaffold")
        self.assertTrue(scaffold["template_only"])

    def test_discovery_hints_match_documented_commands(self):
        def hint(name):
            return frontmatter(ROOT / ".claude/skills" / name / "SKILL.md")["argument-hint"]

        def workflow(name):
            return (ROOT / "framework/skills" / name / "workflow.md").read_text(encoding="utf-8")

        # Ignore flags in examples that call internal helper scripts.
        options = {
            "checkpoint": workflow("checkpoint").split("## Flags", 1)[1].split("## ", 1)[0],
            "review": workflow("review").split("## Comprehensive Review", 1)[0],
        }
        for name, documentation in options.items():
            with self.subTest(skill=name):
                flags = r"--[a-z][a-z0-9-]*"
                self.assertEqual(set(re.findall(flags, documentation)), set(re.findall(flags, hint(name))))
        for name, usage in (("review", "--peer --r2"), ("analyze", "--dual language1,language2"),
                            ("promote", "revoke <target> [--reason")):
            with self.subTest(skill=name):
                self.assertIn(usage, hint(name))

        write_input = next(line for line in workflow("write").splitlines() if line.startswith("**Input"))
        modes = re.findall(r"`([a-z][a-z-]*)[\s`]", write_input)
        self.assertTrue({"data", "model"}.issubset(modes))
        for mode in modes:
            with self.subTest(mode=mode):
                self.assertRegex(hint("write"), rf"\b{mode}\b")
        headings = "\n".join(line for line in workflow("tools").splitlines() if line.startswith("### "))
        commands = set(re.findall(r"`/tools ([a-z-]+)", headings))
        self.assertIn("dashboard", commands)
        self.assertIn("context", commands)
        self.assertEqual(commands, set(re.findall(r"[a-z-]+", hint("tools").split("]")[0])))

    def test_codex_entrypoint_distinguishes_related_skills(self):
        entry = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for first, second in (("scaffold", "new-project"), ("explain", "analyze"), ("coherence", "review")):
            with self.subTest(pair=(first, second)):
                self.assertTrue(any("$" + first in line and "$" + second in line for line in entry.splitlines()))
        self.assertRegex(entry, r"(?i)template[^\n]*\$scaffold|\$scaffold[^\n]*template")

    def test_explicit_invocation_policy_survives_native_boolean_parsing(self):
        explicit_skills = set()
        for record in self.manifest["skills"]:
            name = record["name"]
            claude = frontmatter(ROOT / ".claude/skills" / name / "SKILL.md")
            policy_path = ROOT / ".agents/skills" / name / "agents/openai.yaml"
            explicit = claude.get("disable-model-invocation", False)
            with self.subTest(skill=name):
                if explicit:
                    explicit_skills.add(name)
                    self.assertIs(claude.get("user-invocable"), True)
                    policy = load_yaml(policy_path.read_text(encoding="utf-8"))
                    self.assertIs(policy["policy"]["allow_implicit_invocation"], False)
                else:
                    self.assertFalse(policy_path.exists())
        self.assertEqual({"promote"}, explicit_skills)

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
