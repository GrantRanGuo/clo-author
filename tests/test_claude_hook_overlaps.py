import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import claude_hook_overlaps as overlaps


class ClaudeHookOverlapTests(unittest.TestCase):
    def setUp(self):
        self.defaults = (ROOT / "framework/distribution/claude-defaults.json").read_bytes()
        self.settings = json.loads(self.defaults)
        self.files = {}

    def wrapper(self, event, name, matcher=None):
        path = ".claude/hooks/" + name
        self.files[path] = {"data": (ROOT / path).read_bytes()}
        prefix = "python3 " if name.endswith(".py") else ""
        timeout = overlaps.WRAPPERS[event][name][0]
        hook = {"type": "command", "command": prefix + '"$CLAUDE_PROJECT_DIR"/' + path, "timeout": timeout}
        group = {"hooks": [hook]}
        if matcher is not None:
            group["matcher"] = matcher
        self.settings["hooks"][event].insert(0, group)
        return group

    def inspect(self):
        raw = json.dumps(self.settings).encode()
        return overlaps.inspect(raw, self.defaults, self.files)

    def test_two_guards_shared_groups_and_repeated_direct_registration(self):
        self.settings["permissions"] = {"deny": ["Write(private/**)"]}
        self.wrapper("PreToolUse", "protect-files.sh", "Edit|Write")
        self.wrapper("PreToolUse", "session-guard.py", "Edit|Write|Bash")
        self.wrapper("PostToolUse", "post-edit-lint.sh", "Edit|Write")
        prec = self.wrapper("PreCompact", "pre-compact.py")
        sibling = {"type": "command", "command": "project-audit"}
        prec["hooks"].append(sibling)
        self.wrapper("SessionStart", "post-compact-restore.py", "compact|resume")
        self.settings["hooks"]["SessionEnd"][0]["hooks"] *= 2
        after, findings = self.inspect()
        self.assertEqual(6, len(findings))
        self.assertTrue(all(f["fixable"] for f in findings))
        want = json.loads(self.defaults)
        want["permissions"] = self.settings["permissions"]
        want["hooks"]["PreCompact"].insert(0, {"hooks": [sibling]})
        self.assertEqual(want, json.loads(after))
        self.assertEqual((after, []), overlaps.inspect(after, self.defaults, self.files))

    def test_conditional_partial_custom_and_disabled_declarations(self):
        group = self.wrapper("PreToolUse", "protect-files.sh", "Write")
        raw = copy.deepcopy(group)
        path = ".claude/hooks/protect-files.sh"
        for change, expected in [({"matcher": "Write|Read"}, "review"), ({"matcher": "Read"}, "absent"),
                                 ({"matcher": "^Write$"}, "review"), ({"matcher": ["Write"]}, "review"),
                                 ({"disabled": True}, "absent"),
                                 ({"enabled": False}, "absent"), ({"customGroupOption": True}, "review")]:
            with self.subTest(change=change):
                group.clear()
                group.update(raw, **change)
                original = json.dumps(self.settings).encode()
                after, rows = self.inspect()
                self.assertEqual(original, after)
                self.assertEqual([False] if expected == "review" else [], [r["fixable"] for r in rows])
        group.clear()
        group.update(copy.deepcopy(raw))
        for fields in [{"if": "Write(*.py)"}, {"async": True}, {"timeout": 45}]:
            group["hooks"][0] = dict(raw["hooks"][0], **fields)
            self.assertEqual([False], [r["fixable"] for r in self.inspect()[1]])
        group.update(copy.deepcopy(raw))
        self.files[path] = {"data": b"project-specific hook"}
        self.assertEqual([False], [r["fixable"] for r in self.inspect()[1]])
        del self.files[path]
        self.assertEqual([False], [r["fixable"] for r in self.inspect()[1]])
        self.settings["disableAllHooks"] = True
        self.assertEqual([], self.inspect()[1])

    def test_direct_handler_must_be_enabled_and_cover_the_event(self):
        self.wrapper("SessionStart", "post-compact-restore.py", "compact|resume")
        direct = self.settings["hooks"]["SessionStart"][1]
        direct["hooks"][0]["disabled"] = True
        self.assertEqual([], self.inspect()[1])
        del direct["hooks"][0]["disabled"]
        direct["matcher"] = "startup"
        self.assertEqual([], self.inspect()[1])
        direct["matcher"] = "resume"
        self.assertEqual([False], [r["fixable"] for r in self.inspect()[1]])
