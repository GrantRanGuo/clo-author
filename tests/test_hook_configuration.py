"""Execute the actual configured commands in a relocated fixture without Git."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from fixture_copy import copy_test_framework
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class HookConfigurationTests(unittest.TestCase):
    def test_missing_codex_root_has_explicit_guard_denial(self):
        proposed = os.environ.get('CLO_TEST_HOOK_PROPOSAL')
        path = Path(proposed) / 'codex-config.json' if proposed else ROOT / '.codex/hooks.json'
        config = json.loads(path.read_text())
        with tempfile.TemporaryDirectory(prefix='outside project ') as folder:
            for event, expected in [('PreToolUse', 2), ('SessionStart', 0)]:
                command = config['hooks'][event][-1]['hooks'][0]['command']
                result = subprocess.run(command, shell=True, executable='/bin/bash', cwd=folder, input='{}', text=True, capture_output=True)
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertIn('root unavailable', result.stderr)

    def test_configured_commands_from_nested_directory(self):
        with tempfile.TemporaryDirectory(prefix='clo configured hooks ') as folder:
            root = Path(folder).resolve()
            copy_test_framework(ROOT, root / 'framework')
            (root / 'scripts').mkdir()
            shutil.copy2(ROOT / 'scripts/run_hook.py', root / 'scripts/run_hook.py')
            shutil.copy2(ROOT / 'PROJECT.md', root / 'PROJECT.md')
            (root / 'nested path').mkdir()
            (root / 'scripts/a.do').write_text('use /Users/example/input.dta\n')
            for host in ('claude', 'codex'):
                proposed = os.environ.get('CLO_TEST_HOOK_PROPOSAL')
                path = Path(proposed) / (host + '-config.json') if proposed else ROOT / ('.claude/settings.json' if host == 'claude' else '.codex/hooks.json')
                config = json.loads(path.read_text())
                self.assertNotIn('/Users/', json.dumps(config['hooks']))
                self.assertNotIn('PermissionRequest', config['hooks'])
                env = dict(os.environ, CLAUDE_PROJECT_DIR=str(root), PYTHONDONTWRITEBYTECODE='1')
                for name in ('PreToolUse', 'PostToolUse', 'PreCompact', 'SessionStart', 'SessionEnd'):
                    groups = config['hooks'][name]
                    for group in groups:
                        event = {'hook_event_name': name, 'session_id': host + '-fixture', 'cwd': str(root), 'source': 'compact', 'trigger': 'manual', 'tool_name': 'apply_patch' if host == 'codex' else 'Write', 'tool_input': {'file_path': 'data/raw/input.csv', 'command': '*** Begin Patch\n*** Delete File: data/raw/input.csv\n*** End Patch'}}
                        if name == 'PostToolUse':
                            event['tool_input'] = {'file_path': 'scripts/a.do', 'command': '*** Begin Patch\n*** Add File: scripts/a.do\n+use x\n*** End Patch'}
                        if group.get('matcher') and name in ('PreToolUse', 'PostToolUse'):
                            self.assertTrue(re.search(group['matcher'], event['tool_name']))
                        for hook in group['hooks']:
                            if name == 'SessionEnd':
                                self.assertLessEqual(hook['timeout'], 3)
                            result = subprocess.run(hook['command'], shell=True, executable='/bin/bash', input=json.dumps(event), text=True, capture_output=True, cwd=root / 'nested path', env=env, timeout=hook['timeout'])
                            self.assertEqual(result.returncode, 2 if name == 'PreToolUse' else 0, (host, name, result.stderr))
                            if name == 'PreToolUse':
                                self.assertIn('immutable', result.stderr)
                            elif name == 'PostToolUse':
                                self.assertIn('a.do:1', result.stdout)
                            elif name == 'SessionStart':
                                self.assertIn(host + '-fixture', result.stdout)


if __name__ == '__main__':
    unittest.main()
