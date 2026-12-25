"""Exercise real dual-host scaffolding and regeneration in disposable projects."""

from pathlib import Path
import json
import os
import shlex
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

    def test_installed_analysis_history_and_verification_report(self):
        for resource in ("analyze/references/specification-history.md",
                         "tools/references/stata-reproduce.md",
                         "submit/templates/verification-report.md"):
            for base in ("framework/skills", ".agents/skills", ".claude/skills"):
                self.assertTrue((self.project / base / resource).is_file(), (base, resource))
        for host, command in ((".agents", "$tools"), (".claude", "/tools")):
            tools = (self.project / host / "skills/tools/SKILL.md").read_text()
            self.assertIn(command + " stata-reproduce CONFIG --run DIR", tools)
            self.assertIn("references/stata-reproduce.md", tools)
        self.assertTrue((self.project / "framework/stata_evidence.py").is_file())
        for args in (["scripts/spec_history.py"], ["scripts/stata_reproduce.py"],
                     ["-m", "framework.verification_report"],
                     ["-m", "framework.quality_gate"]):
            result = subprocess.run([sys.executable, "-B", *args, "--help"], cwd=self.project,
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(0, result.returncode, result.stderr)
        self.assert_clean()

    def test_headline_guidance_installed_without_development_fixtures(self):
        skills = self.project / "framework/skills"
        resource = "write/templates/claim-source-map.md"
        source = (skills / resource).read_text()
        self.assertIn("## Headline findings", source)
        for host in (".agents", ".claude"):
            installed = self.project / host / "skills"
            self.assertIn(source.strip(), (installed / resource).read_text())
            for workflow in ("write", "talk"):
                self.assertIn("claim-source-map.md", (installed / workflow / "SKILL.md").read_text())
        for name in ("reviewer_calibration", "test_reviewer_calibration.py", "stage-b-2026-12-24"):
            self.assertFalse(list(self.project.rglob(name)), name)
        self.assert_clean()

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

    @staticmethod
    def planner_examples(path):
        """Extract installer examples as arguments. Never run a documentation block as shell."""
        text = path.read_text(encoding="utf-8").replace("\\\n", " ")
        return [shlex.split(line)[2:] for line in text.splitlines()
                if line.startswith('python3 "$RELEASE/scripts/apply_clo_author.py" plan ')]

    def test_installed_host_examples_preview_the_same_gap_from_a_complete_release(self):
        missing = self.project / "reference/VERIFICATION.md"
        missing.rename(self.base / "original verification.md")
        self.assertFalse((self.project / "scaffold").exists())
        before = self.snapshot_adapters()
        previews = []
        for host in (".claude", ".agents"):
            examples = self.planner_examples(self.project / host / "skills/tools/SKILL.md")
            self.assertEqual([["plan", "--source", "$RELEASE", "--project", "$PROJECT",
                               "--scaffold-only", "--scaffold-groups", "data,explorations,reference"]], examples)
            paths = {"$RELEASE": str(REPOSITORY), "$PROJECT": str(self.project)}
            args = [paths.get(arg, arg) for arg in examples[0]]
            result = subprocess.run(
                [sys.executable, "-B", str(REPOSITORY / "scripts/apply_clo_author.py"), *args],
                cwd=self.project, capture_output=True, text=True, timeout=30)
            self.assertEqual(0, result.returncode, result.stderr)
            previews.append(json.loads(result.stdout))
        self.assertEqual(previews[0], previews[1])
        self.assertEqual("scaffold-only", previews[0]["operation"])
        self.assertEqual(0, previews[0]["changed_files"])
        coverage = previews[0]["research_scaffold"]
        self.assertFalse(coverage["apply_enabled"])
        self.assertEqual(["reference/VERIFICATION.md"], coverage["missing_files"])
        self.assertEqual(1, coverage["proposed_files"])
        self.assertFalse(missing.exists())
        self.assertEqual(before, self.snapshot_adapters())

    def test_documented_completion_keeps_the_preview_scope_when_staged(self):
        expected = ["plan", "--source", "$RELEASE", "--project", "$PROJECT",
                    "--scaffold-only", "--scaffold-groups", "data,explorations,reference"]
        for doc in ("README.md", "framework/distribution/INSTALLATION.md", "guide/user-guide.qmd"):
            with self.subTest(doc=doc):
                examples = self.planner_examples(REPOSITORY / doc)
                self.assertIn(expected, examples)
                if doc != "README.md":
                    self.assertIn(expected + ["--stage", "$STAGE"], examples)
                    self.assertIn(expected[:5] + ["--mode", "adopt"], examples)
                self.assertIn("--framework-only", (REPOSITORY / doc).read_text())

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
