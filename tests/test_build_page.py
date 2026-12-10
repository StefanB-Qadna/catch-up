import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "catch-up" / "scripts" / "build_page.py"


def decision(**overrides):
    d = {"repo": "Valorpix/contacto", "number": 632, "url": "https://github.com/Valorpix/contacto/pull/632",
         "title": "Close open crm policies", "reasons": ["database"], "what": "It locks the tables.",
         "why": "Anyone could write to them.", "found": "Nothing wrong.", "question": "Merge it?",
         "recommendation": "Yes, after the staging check."}
    d.update(overrides)
    return d


def build(data):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "data.json"
        out = Path(tmp) / "page.html"
        src.write_text(json.dumps(data))
        proc = subprocess.run([sys.executable, "-I", str(SCRIPT), str(src), str(out)], capture_output=True, text=True)
        return proc, out.read_text() if out.exists() else ""


class BuildPageTests(unittest.TestCase):
    def test_minimal_data_builds(self):
        proc, html = build({"meta": {"date": "2026-12-10", "scope": "all"}, "decisions": [decision()]})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Close open crm policies", html)
        self.assertNotIn("__DATA__", html)

    def test_missing_question_fails(self):
        d = decision()
        del d["question"]
        proc, _ = build({"meta": {"date": "2026-12-10", "scope": "all"}, "decisions": [d]})
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("question", proc.stderr)

    def test_missing_scope_fails(self):
        proc, _ = build({"meta": {"date": "2026-12-10"}})
        self.assertNotEqual(proc.returncode, 0)

    def test_bad_url_fails(self):
        proc, _ = build({"meta": {"date": "2026-12-10", "scope": "all"}, "decisions": [decision(url="javascript:alert(1)")]})
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("url", proc.stderr)

    def test_bad_url_in_other_lists_fails(self):
        row = {"repo": "a/b", "number": 1, "url": "http://evil", "title": "x"}
        proc, _ = build({"meta": {"date": "2026-12-10", "scope": "all"}, "done": [row]})
        self.assertNotEqual(proc.returncode, 0)

    def test_html_in_strings_is_escaped(self):
        proc, html = build({"meta": {"date": "2026-12-10", "scope": "all"},
                            "decisions": [decision(title="<b>x</b></script><script>alert(1)</script>")]})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("</script><script>alert(1)", html)
        self.assertIn("esc(", html)


if __name__ == "__main__":
    unittest.main()
