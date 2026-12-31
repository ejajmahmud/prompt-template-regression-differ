import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from prompt_template_regression_differ import (
    PromptDiffError,
    diff_prompt_templates,
    estimate_tokens,
    extract_placeholders,
)
from prompt_template_regression_differ.cli import main


class TestPromptTemplateRegressionDiffer(unittest.TestCase):
    def test_identical_templates_have_no_regressions(self):
        t = "Role: {{role}}. You MUST run tests."
        rep = diff_prompt_templates(t, t, [{"fixture_id": "f1", "variables": {"role": "qa"}}])
        self.assertFalse(rep.has_regressions)
        self.assertEqual(rep.template_token_delta, 0)
        self.assertEqual(rep.dropped_instructions, ())

    def test_detects_dropped_and_weakened_instructions(self):
        old_t = "You MUST validate inputs. NEVER print {{secret}}."
        new_t = "You should validate inputs."
        rep = diff_prompt_templates(old_t, new_t)
        self.assertTrue(rep.has_regressions)
        kinds = {c.kind for c in rep.instruction_changes}
        self.assertIn("WEAKENED_INSTRUCTION", kinds)
        self.assertIn("DROPPED_INSTRUCTION", kinds)

    def test_detects_missing_placeholder_in_fixture(self):
        old_t = "Hello {{user}}."
        new_t = "Hello {{user}} in {{region}}."
        rep = diff_prompt_templates(old_t, new_t, [{"fixture_id": "fx", "variables": {"user": "ada"}}])
        self.assertTrue(rep.has_regressions)
        self.assertEqual(rep.added_placeholders, ("region",))
        self.assertEqual(rep.fixture_results[0].missing_in_new, ("region",))
        self.assertTrue(rep.fixture_results[0].unrendered_braces_new)

    def test_extract_placeholders_and_estimate_tokens(self):
        self.assertEqual(extract_placeholders("{{b}} and {{ a }} and {{b}}"), ("a", "b"))
        self.assertGreater(estimate_tokens("hello world!"), 0)
        self.assertEqual(estimate_tokens("   "), 0)

    def test_empty_templates_raise(self):
        with self.assertRaises(PromptDiffError):
            diff_prompt_templates("", "valid")
        with self.assertRaises(PromptDiffError):
            diff_prompt_templates("valid", "   ")

    def test_cli_demo_and_input(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--demo", "--json"])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertTrue(parsed["has_regressions"])

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "diff.json"
            p.write_text(json.dumps({
                "old_template": "Hi {{x}}.",
                "new_template": "Hi {{x}}!",
                "fixtures": [{"fixture_id": "1", "variables": {"x": "bob"}}],
            }), encoding="utf-8")
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = main(["--input", str(p), "--json"])
            self.assertEqual(rc2, 0)
            self.assertFalse(json.loads(buf2.getvalue())["has_regressions"])


if __name__ == "__main__":
    unittest.main()
