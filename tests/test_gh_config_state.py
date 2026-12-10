import json
import tempfile
import unittest
from pathlib import Path

from tests.helpers import FakeGh
from pilot.gh import GhError, require_login
from pilot.config import load_config
from pilot.state import cached_result, load_state, record_result, save_state


class LoginTests(unittest.TestCase):
    def test_wrong_login_raises(self):
        gh = FakeGh({"api user --jq .login": "PeterStoica\n"})
        with self.assertRaises(GhError) as ctx:
            require_login(gh, "StefanB-Qadna")
        self.assertIn("PeterStoica", str(ctx.exception))

    def test_right_login_passes(self):
        require_login(FakeGh({"api user --jq .login": "StefanB-Qadna\n"}), "StefanB-Qadna")


class ConfigTests(unittest.TestCase):
    def test_config_defaults_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            cfg = load_config(path)
            self.assertEqual(cfg.repos, ["Valorpix/contacto", "QA-DNA/onebdo", "QA-DNA/astra-moments"])
            self.assertEqual(cfg.login, "StefanB-Qadna")
            self.assertEqual(cfg.size_limit, 1000)
            self.assertEqual(cfg.first_run_days, 7)
            self.assertTrue(path.exists())

    def test_config_reads_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps({"repos": ["a/b"]}))
            cfg = load_config(path)
            self.assertEqual(cfg.repos, ["a/b"])
            self.assertEqual(cfg.login, "StefanB-Qadna")
            self.assertEqual(cfg.size_limit, 1000)


class StateTests(unittest.TestCase):
    def test_state_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            state = load_state(path)
            self.assertIsNone(state["lastRun"])
            record_result(state, "a/b", 5, "abc", "decision", "2026-12-10")
            save_state(path, state)
            loaded = load_state(path)
            self.assertEqual(cached_result(loaded, "a/b", 5, "abc"), "decision")
            self.assertIsNone(cached_result(loaded, "a/b", 5, "def"))


if __name__ == "__main__":
    unittest.main()
