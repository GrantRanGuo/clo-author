import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import codex_role_duplicates as roles
import sync_adapters as adapters


class CodexRoleDuplicateTests(unittest.TestCase):
    def setUp(self):
        self.name = "sample"
        self.skills = ["review", "write"]
        self.description = 'Review the "sample" with /review.'
        self.body = "Read /review and /write. Preserve output/inputs and /review.md.\n"
        self.managed = adapters.codex_role(self.name, self.description, self.body, self.skills)
        self.instructions = adapters.marked_markdown(adapters.runtime_prefix("AGENTS") + self.body,
                                                      "framework/agents/sample.md")

    def alias(self, instructions=None, *, multiline=None, **fields):
        data = {"name": self.name, "description": self.description,
                "developer_instructions": self.instructions if instructions is None else instructions}
        data.update(fields)
        rendered = []
        for key, value in data.items():
            value = json.dumps(value, ensure_ascii=False)
            if key == "developer_instructions" and multiline:
                value = multiline + "\n" + data[key] + multiline
            rendered.append(key + " = " + value)
        return ("\n".join(rendered) + "\n").encode()

    def matches(self, data, reference=None):
        return roles.equivalent(data, self.managed if reference is None else reference, self.name, self.skills)

    def test_importer_formats_and_renderer_name_variant(self):
        for delimiter in (None, '"""', "'''"):
            for ending in ("\n", "\r\n"):
                with self.subTest(delimiter=delimiter, ending=ending):
                    alias = self.alias(self.instructions.rstrip("\n"), multiline=delimiter)
                    self.assertTrue(self.matches(alias.replace(b"\n", ending.encode())))
        simple = self.managed.replace(b'name = "clo-sample"', b'name = "sample"', 1)
        self.assertTrue(self.matches(simple))

    def test_literal_backslashes_and_unicode_match_the_generated_reference(self):
        body = self.body + "Preserve \\alpha and café.\n"
        reference = adapters.codex_role(self.name, self.description, body, self.skills)
        literal = adapters.runtime_prefix("AGENTS") + body
        self.assertTrue(self.matches(self.alias(literal, multiline="'''"), reference))
        self.assertTrue(self.matches(self.alias(literal), reference))
        self.assertFalse(self.matches(self.alias(literal, multiline='"""'), reference))

    def test_custom_behavior_is_preserved_for_review(self):
        changes = [
            self.alias(name="other"),
            self.alias(description="A locally changed description"),
            self.alias(self.instructions + "\nRequire an extra review."),
            self.alias(model="custom-model"),
            self.alias(self.instructions.replace("output/inputs", "private/inputs")),
            self.alias(self.instructions.replace("/review.md", "/other.md")),
            self.alias() + b'name = "sample"\n',
            self.alias() + b'[mcp_servers.extra]\ncommand = "custom"\n',
            self.alias().replace(b'description = ', b'other = ', 1),
            self.alias().replace(b'name = "sample"', b"name = 'sample'", 1),
            self.alias().replace(b"name =", b"name\x0b="),
            self.alias().replace(b"name =", "name\u00a0=".encode()),
            self.alias().replace(b"developer_instructions = ", b"developer_instructions =\n"),
            self.alias() + b"\r",
            b"not TOML",
            b"\xff",
        ]
        for alias in changes:
            with self.subTest(alias=alias[:90]):
                self.assertFalse(self.matches(alias))

    def test_invalid_multiline_or_json_escapes_are_never_repaired(self):
        for value in ['"""missing', "'''abc''' trailing", '"""abc"""\nmodel = "custom"',
                      '"""first""" middle"""', '"""first\x00last"""', r'"bad\/escape"',
                      r'"\ud800"', r'"\ud834\udd1e"']:
            prefix = b'name = "sample"\ndescription = "test"\ndeveloper_instructions = '
            with self.subTest(value=value), self.assertRaises(ValueError):
                roles.definition(prefix + value.encode(), self.name)


if __name__ == "__main__":
    unittest.main()
