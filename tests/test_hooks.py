"""Cross-host regression cases for protected writes and native hook dispatch."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from fixture_copy import copy_test_framework
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
import framework_package as package
from framework.runtime.context import Context
from framework.runtime.guard import check
from framework.runtime.paths import patch_changes
from framework.runtime.state import update_state


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='clo hook test ')
        self.root = Path(self.temp.name).resolve()
        for rel in ('scripts', 'framework', 'data/raw', 'data/cleaned', 'data/mirror', 'manuscript/tables', 'manuscript/figures', 'explorations/demo/output', '.claude/state'):
            (self.root / rel).mkdir(parents=True, exist_ok=True)
        (self.root / 'PROJECT.md').write_text('fixture')
        (self.root / 'framework/manifest.json').write_text('{}')
        (self.root / 'data/SOURCES.md').write_text('# Sources\n')
        for name in ('promote.py', 'ingest_raw.py'):
            if (ROOT / 'scripts' / name).exists():
                shutil.copy2(ROOT / 'scripts' / name, self.root / 'scripts' / name)
        (self.root / 'explorations/demo/output/table.tex').write_text('table')
        (self.root / 'source.csv').write_text('id\n1\n')
        self.ctx = Context(self.root, self.root, 'codex', 'actual-session')

    def tearDown(self):
        self.temp.cleanup()

    def guard(self, tool, data, ctx=None):
        return check({'tool_name': tool, 'tool_input': data}, ctx or self.ctx)

    def bash(self, command):
        return self.guard('Bash', {'command': command})

    def test_file_payloads_both_hosts(self):
        for host in ('codex', 'claude'):
            ctx = Context(self.root, self.root, host, 'actual-session')
            for tool in ('Edit', 'Write', 'MultiEdit'):
                self.assertTrue(self.guard(tool, {'file_path': 'data/raw/input.csv'}, ctx))
                self.assertFalse(self.guard(tool, {'file_path': 'data/cleaned/output.csv'}, ctx))
            self.assertTrue(self.guard('NotebookEdit', {'notebook_path': 'manuscript/tables/a.ipynb'}, ctx))

    def test_patch_operations_and_header_text(self):
        for header in ('Add File', 'Update File', 'Delete File'):
            body = '\n+x' if header != 'Delete File' else ''
            patch = f'*** Begin Patch\n*** {header}: data/raw/input.csv{body}\n*** End Patch'
            self.assertTrue(self.guard('apply_patch', {'command': patch}))
        patch = '*** Begin Patch\n*** Update File: scripts/a.py\n*** Move to: manuscript/figures/a.py\n@@\n-x\n+y\n*** End Patch'
        self.assertTrue(self.guard('apply_patch', {'command': patch}))
        patch = '*** Begin Patch\n*** Add File: scripts/a.py\n+*** Delete File: data/raw/x\n*** Add File: scripts/b.py\n+ok\n*** End Patch'
        self.assertEqual(len(patch_changes(patch, self.root)), 2)
        self.assertFalse(self.guard('apply_patch', {'command': patch}))

    def test_malformed_known_payload_fails_closed(self):
        for tool, data in [('Edit', {}), ('apply_patch', {'command': 'nonsense'}), ('Bash', {}), ('Write', 'bad')]:
            self.assertTrue(self.guard(tool, data))

    def test_paths_spaces_subdir_prefix_symlink(self):
        self.assertTrue(self.guard('Edit', {'file_path': '../raw/my input.csv', 'workdir': 'data/cleaned'}))
        self.assertFalse(self.guard('Edit', {'file_path': 'data/raw-backup/my input.csv'}))
        (self.root / 'alias').symlink_to(self.root / 'data/raw', target_is_directory=True)
        self.assertTrue(self.guard('Edit', {'file_path': 'alias/input.csv'}))
        external = self.root / 'external-mirror'; external.mkdir()
        (self.root / '.claude/state/data-mirror.json').write_text(json.dumps({'root': str(external)}))
        self.assertTrue(self.guard('Edit', {'file_path': str(external / 'a.csv')}))

    def test_common_shell_writes(self):
        denied = [
            'echo x > data/raw/x', 'echo x >> manuscript/PROMOTIONS.md',
            'touch "data/raw/my input.csv"', 'cp source.csv data/raw/x',
            'cp -tdata/raw source.csv', 'install -D -tdata/raw source.csv',
            'cp -r backup/. data/', 'cp -R backup/. data/',
            'mv data/raw/x scripts/x', 'rm -r data/', 'mv manuscript/ scripts/old',
            'dd if=source.csv of=data/raw/x', 'tee data/raw/x',
            'cd manuscript && touch tables/x',
            'chmod --reference=source.csv data/raw/x',
            'rsync --remove-source-files data/raw/x scripts/',
            'python3 -c "open(\'data/raw/x\', \'w\').write(\'x\')"',
            'python3 -c "from pathlib import Path; Path(\'data/raw/x\').write_text(\'x\')"',
            'echo x > data/raw/x # scripts/promote.py',
        ]
        for command in denied:
            with self.subTest(command=command):
                self.assertTrue(self.bash(command))

    def test_shell_reads_and_quoted_syntax(self):
        for command in ['cat data/raw/x', 'cp data/mirror/x scripts/x',
                        'echo ">" manuscript/PROMOTIONS.md', 'printf "%s" ">" data/raw/x',
                        'echo "a;b"', 'echo "git reset --hard"', 'echo x # > data/raw/x']:
            with self.subTest(command=command):
                self.assertFalse(self.bash(command))

    def test_heredoc_body_is_data_and_following_commands_are_checked(self):
        literal = "cat > scripts/probe.py <<'PY'\ntext = \"a single ' quote\"\n# > data/raw/fake\nPY\n"
        self.assertFalse(self.bash(literal))
        self.assertTrue(self.bash(literal + 'touch data/raw/real'))
        self.assertTrue(self.bash(literal.replace('scripts/probe.py', 'data/raw/probe.py')))
        self.assertFalse(self.bash("cat <<-\"EOF\"\n\ta ' literal\n\tEOF\necho done"))
        self.assertFalse(self.bash("cat <<'A' <<'B'\none ' quote\nA\ntwo \" quotes\nB\n"))
        self.assertTrue(self.bash("cat <<'END'\nunterminated\n"))
        self.assertFalse(self.bash("echo '<<EOF'"))

    def test_case_aliases_on_case_insensitive_volume(self):
        if not (self.root / 'DATA').exists():
            self.skipTest('Fixture volume is case-sensitive')
        self.assertTrue(self.guard('Write', {'file_path': 'DATA/RAW/input.csv'}))
        self.assertTrue(self.guard('Write', {'file_path': 'scripts/SETTINGS.JSON'}))

    def test_wildcard_protection(self):
        for name in ('settings.json', 'strategy-memo-did.md', 'referee-report-1.md', 'quality-score-run.json'):
            self.assertTrue(self.guard('Write', {'file_path': 'scripts/' + name}))
            self.assertFalse(self.bash('cat scripts/' + name))

    def activate(self, name, data):
        now = time.time()
        update_state(self.ctx, lambda state: state.setdefault('guards', {}).update({name: dict(data, active=True, expires_at=now + 3600)}))

    def test_freeze_scoped_all_write_targets(self):
        self.activate('freeze', {'allowed_paths': [str(self.root / 'scripts')]})
        self.assertFalse(self.guard('Edit', {'file_path': 'scripts/a.py'}))
        for data in ('scripts-other/a.py', '.claude/config', 'explorations/a.py'):
            self.assertTrue(self.guard('Edit', {'file_path': data}))
        self.assertTrue(self.bash('touch other.txt'))
        self.assertTrue(self.bash('mv scripts/a.py explorations/a.py'))
        self.assertTrue(self.bash('python3 scripts/promote.py add explorations/demo/output/table.tex --as tables/t.tex --reason approved'))
        other = Context(self.root, self.root, 'codex', 'different-session')
        self.assertFalse(self.guard('Edit', {'file_path': 'explorations/a.py'}, other))

    def test_careful_tokens(self):
        self.activate('careful', {})
        for command in ('rm -rf work', 'git -C . reset --hard', 'git push --force-with-lease', 'chmod 777 scripts/a'):
            self.assertTrue(self.bash(command))
        self.assertFalse(self.bash('echo "rm -rf work"'))
        self.assertFalse(self.bash('git status'))

    def test_only_exact_standalone_operations(self):
        promotion = 'python3 scripts/promote.py add explorations/demo/output/table.tex --as tables/t.tex --reason approved'
        self.assertFalse(self.bash(promotion))
        mirror = self.root / '.claude/state/data-mirror.json'
        mirror.write_text(json.dumps({'root': str(self.root / 'manuscript')}))
        self.assertTrue(self.bash(promotion))
        mirror.unlink()
        self.assertTrue(self.bash(promotion.replace('approved', '"$(touch data/raw/x; echo PI)"')))
        self.assertFalse(self.bash(promotion.replace('approved', "'cost $5; PI approved'")))
        self.assertTrue(self.bash(promotion + ' && touch data/raw/x'))
        self.assertTrue(self.bash(promotion + ' > data/raw/x'))
        self.assertTrue(self.bash('python3 scripts/promote.py add x --as ../raw/x --reason approved'))
        self.assertTrue(self.bash('echo scripts/promote.py > manuscript/PROMOTIONS.md'))
        ingest = 'python3 scripts/ingest_raw.py add source.csv new.csv --source-id demo --source-url https://example.org --description input --license public'
        self.assertFalse(self.bash(ingest))
        (self.root / 'data/raw/new.csv').write_text('old')
        self.assertTrue(self.bash(ingest))


class NativeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='clo native hook ')
        self.root = Path(self.temp.name).resolve()
        copy_test_framework(ROOT, self.root / 'framework')
        (self.root / 'scripts').mkdir()
        shutil.copy2(ROOT / 'scripts/run_hook.py', self.root / 'scripts/run_hook.py')
        shutil.copy2(ROOT / 'PROJECT.md', self.root / 'PROJECT.md')
        (self.root / 'nested dir').mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self, host, handler, event):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        return subprocess.run([sys.executable, str(self.root / 'scripts/run_hook.py'), '--host', host, '--handler', handler],
                              input=json.dumps(event), text=True, capture_output=True, cwd=self.root / 'nested dir', env=env)

    def test_runner_startup_imports_are_checked_and_required_in_this_release(self):
        # Inspect the real runner in a clean interpreter, before dispatching any event.
        probe = """
from pathlib import Path
import runpy, sys
root = Path.cwd()
runpy.run_path('scripts/run_hook.py')
for module in list(sys.modules.values()):
    source = getattr(module, '__file__', None)
    if source and Path(source).resolve().is_relative_to(root):
        print(Path(source).resolve().relative_to(root).as_posix())
"""
        result = subprocess.run([sys.executable, '-I', '-B', '-c', probe], cwd=self.root,
                                capture_output=True, text=True, check=True, timeout=5)
        files = set(result.stdout.splitlines()) | {'scripts/run_hook.py'}
        self.assertIn('framework/project_layout.py', files)
        self.assertIn('framework/runtime/overleaf.py', files)
        self.assertNotIn('framework/runtime/receipts.py', files)
        self.assertEqual(files, package.HOOK_RUNNER_FILES)
        manifest = json.loads((ROOT / 'framework/distribution.json').read_text())
        required = {'framework/runtime/' + name for name in package.RUNTIME}
        required.update('scripts/' + name for name in package.SCRIPTS)
        required.update(manifest['required_files'])
        self.assertFalse(files - required)
        self.assertFalse(files - package.load_release(ROOT).keys())

    def test_native_denial_exit_contract(self):
        for host in ('claude', 'codex'):
            result = self.invoke(host, 'guard', {'session_id': 'real', 'cwd': str(self.root), 'hook_event_name': 'PreToolUse', 'tool_name': 'apply_patch', 'tool_input': {'command': '*** Begin Patch\n*** Delete File: data/raw/a.csv\n*** End Patch'}})
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn('immutable', result.stderr)
            self.assertEqual(result.stdout, '')

    def test_native_source_and_advisory_lint(self):
        result = self.invoke('codex', 'lifecycle', {'session_id': 'actual', 'cwd': str(self.root), 'hook_event_name': 'SessionStart', 'source': 'startup'})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('actual', result.stdout)
        (self.root / 'scripts/test.do').write_text('use /Users/example/input.dta\n')
        result = self.invoke('codex', 'lint', {'session_id': 'actual', 'cwd': str(self.root), 'tool_name': 'apply_patch', 'tool_input': {'command': '*** Begin Patch\n*** Add File: scripts/test.do\n+use x\n*** End Patch'}})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('test.do:1', json.loads(result.stdout)['hookSpecificOutput']['additionalContext'])


if __name__ == '__main__':
    unittest.main()
