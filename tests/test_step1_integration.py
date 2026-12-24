"""Exercise real dual-host scaffolding and regeneration in disposable projects."""

from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest


REPOSITORY = Path(__file__).resolve().parents[1]


class Step1IntegrationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="clo step1 integration ")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.name = "Energy Finance Research"
        self.field = "Energy Finance"
        self.institution = "Research Laboratory"
        self.project = self.base / self.name
        result = subprocess.run(
            ["bash", str(REPOSITORY / "scripts/new_research_project.sh"), self.name,
             "--dest", str(self.base), "--field", self.field,
             "--institution", self.institution, "--no-git"],
            cwd=str(REPOSITORY), capture_output=True, text=True, timeout=30, check=False,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def synchronize(self, *arguments):
        return subprocess.run(
            [sys.executable, str(self.project / "scripts/sync_adapters.py"), *arguments],
            cwd=str(self.project), capture_output=True, text=True, timeout=15, check=False,
        )

    def assert_clean(self):
        result = self.synchronize("--check")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("Adapters match canonical sources.", result.stdout)

    def snapshot_adapters(self):
        roots = [self.project / name for name in (".claude", ".agents", ".codex")]
        snapshot = {path.relative_to(self.project).as_posix(): path.read_bytes()
                    for root in roots for path in root.rglob("*")
                    if path.is_file() and not path.is_symlink()}
        for name in ("CLAUDE.md", "AGENTS.md", "framework/generated-manifest.json"):
            snapshot[name] = (self.project / name).read_bytes()
        return snapshot

    def test_real_scaffold_metadata_native_inventory_and_relocation(self):
        self.assertFalse((self.project / ".git").exists())
        for name in ("PROJECT.md", "CLAUDE.md", "AGENTS.md"):
            entry = (self.project / name).read_text(encoding="utf-8")
            for key, value in (("Project", self.name), ("Field", self.field),
                               ("Institution", self.institution)):
                self.assertIn("**{}:** {}".format(key, value), entry, name)
        for directory in (".claude", ".agents"):
            skills = {path.parent.name for path in (self.project / directory / "skills").glob("*/SKILL.md")}
            self.assertEqual(17, len(skills), (directory, sorted(skills)))
            self.assertNotIn("scaffold", skills)
            self.assertIn("promote", skills)
        claude_roles = list((self.project / ".claude/agents").glob("*.md"))
        codex_roles = list((self.project / ".codex/agents").glob("*.toml"))
        self.assertEqual(22, len(claude_roles))
        self.assertEqual(22, len(codex_roles))
        self.assertEqual({"clo-" + path.stem for path in claude_roles}, {path.stem for path in codex_roles})
        self.assertTrue((self.project / ".codex/agents/clo-coder.toml").is_file())
        self.assertIn("allow_implicit_invocation: false", (self.project / ".agents/skills/promote/agents/openai.yaml").read_text())
        claude_promote = (self.project / ".claude/skills/promote/SKILL.md").read_text()
        self.assertIn("disable-model-invocation: true", claude_promote.split("---", 2)[1])
        self.assert_clean()

        before = self.snapshot_adapters()
        relocated_parent = self.base / "Relocated project parent"
        relocated_parent.mkdir()
        relocated = relocated_parent / "Research folder with spaces"
        shutil.move(str(self.project), str(relocated))
        self.project = relocated
        self.assert_clean()
        self.assertEqual(before, self.snapshot_adapters())
        result = self.synchronize("--write")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("Adapters already synchronized.", result.stdout)
        self.assertEqual(before, self.snapshot_adapters())

    def test_finance_prose_reaches_both_hosts_without_personal_calibration(self):
        rule = "framework/rules/content-standards.md"
        profile = "framework/references/personal-style-guide.md"
        for name in (rule, ".claude/rules/content-standards.md", profile,
                     ".claude/references/personal-style-guide.md"):
            self.assertIn("Journal of Finance", (self.project / name).read_text(), name)
        for name in (".agents/skills/write/SKILL.md", ".claude/skills/write/SKILL.md",
                     ".codex/agents/clo-writer.toml", ".claude/agents/writer.md"):
            writer = (self.project / name).read_text()
            self.assertIn("Journal of Finance", writer, name)
            self.assertIn(rule, writer, name)
        for name in (".codex/agents/clo-writer-critic.toml", ".claude/agents/writer-critic.md"):
            critic = (self.project / name).read_text()
            self.assertIn("Journal of Finance", critic, name)
            self.assertIn("N/A", critic, name)
        sample = self.project / "manuscript/sample.tex"
        sample.write_text("We study loan maturity.")
        result = subprocess.run(
            [sys.executable, "-B", "scripts/style_metrics.py", "manuscript/sample.tex", "--json"],
            cwd=self.project, capture_output=True, text=True, timeout=15)
        self.assertEqual(0, result.returncode, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual("not_set", report["resources"][profile]["calibration"])
        self.assertIsNone(report["metrics"]["sentence_length"]["style_guide_median"])

    def test_scaffold_includes_relocatable_hook_dependencies(self):
        for relative in ('scripts/run_hook.py', 'scripts/session_guards.py', 'scripts/ingest_raw.py',
                         'scripts/promote.py', 'framework/runtime/state.py', '.codex/hooks.json',
                         '.codex/hooks/session-guard.py'):
            self.assertTrue((self.project / relative).is_file(), relative)
        self.assertFalse((self.project / '.clo-author/state').exists())
        relocated = self.base / 'Relocated hooks with spaces'
        shutil.move(str(self.project), str(relocated))
        self.project = relocated
        nested = relocated / 'scripts/nested cwd'
        nested.mkdir()
        for host, config in [('claude', '.claude/settings.json'), ('codex', '.codex/hooks.json')]:
            command = json.loads((relocated / config).read_text())['hooks']['PreToolUse'][-1]['hooks'][0]['command']
            event = {'hook_event_name': 'PreToolUse', 'cwd': str(relocated), 'session_id': 'scaffold-fixture',
                     'tool_name': 'Write', 'tool_input': {'file_path': 'data/raw/protected.csv'}}
            result = subprocess.run(command, shell=True, executable='/bin/bash', cwd=nested,
                                    input=json.dumps(event), capture_output=True, text=True, timeout=5,
                                    env=dict(os.environ, CLAUDE_PROJECT_DIR=str(relocated), PYTHONDONTWRITEBYTECODE='1'))
            self.assertEqual(2, result.returncode, (host, result.stderr))
            self.assertIn('immutable', result.stderr)

    def test_canonical_profiles_update_host_views_and_native_edits_are_preserved(self):
        profiles = ("domain-profile.md", "personal-style-guide.md")
        markers = {}
        for name in profiles:
            marker = "Integration calibration for {}".format(name)
            source = self.project / "framework/references" / name
            source.write_text(source.read_text(encoding="utf-8") + "\n" + marker + "\n", encoding="utf-8")
            markers[name] = marker
        result = self.synchronize("--check")
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        result = self.synchronize("--write")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        for name, marker in markers.items():
            # Claude consumes the generated compatibility view. Codex's native
            # writer points directly to the same editable shared profile.
            self.assertIn(marker, (self.project / ".claude/references" / name).read_text())
            codex_writer = (self.project / ".codex/agents/clo-writer.toml").read_text()
            self.assertIn("framework/references/" + name, codex_writer)
            self.assertIn(marker, (self.project / "framework/references" / name).read_text())
        self.assert_clean()

        native = self.project / ".claude/references/domain-profile.md"
        native.write_text(native.read_text() + "\nLocal native customization must survive.\n")
        source = self.project / "framework/references/personal-style-guide.md"
        source.write_text(source.read_text() + "\nAnother canonical style update.\n")
        before = self.snapshot_adapters()
        result = self.synchronize("--write")
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        self.assertIn("No files written", result.stderr)
        self.assertIn("Local or unmanaged file: .claude/references/domain-profile.md", result.stderr)
        self.assertEqual(before, self.snapshot_adapters())
        self.assertIn("Local native customization must survive.", native.read_text())


if __name__ == "__main__":
    unittest.main()
