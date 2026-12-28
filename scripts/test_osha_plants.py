#!/usr/bin/env python3
"""The shared plant scripts: their known answers hold, and a batch cannot start on a missing or unknown setting."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent / "osha_plants"


class OshaPlants(unittest.TestCase):
    def run_in(self, batch, *command):
        with tempfile.TemporaryDirectory() as tmp:
            if batch is not None:
                Path(tmp, "batch.json").write_text(json.dumps(batch))
            command = [tmp if c == "BATCH" else c for c in command]
            return subprocess.run([sys.executable, "-B", *command], cwd=HERE, env=os.environ | {"OSHA_BATCH": tmp}, capture_output=True, text=True)

    def test_known_answers(self):
        done = self.run_in({"read": "2026-12-25", "built": "2026-12-27", "reviewed": {}}, "-c", "import check; check.rules()")
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_a_reason_that_no_rule_names_is_refused(self):
        done = self.run_in({"read": "2026-12-25", "built": "2026-12-27", "reviewed": {"ITA-1": ["looks_odd", "x"]}}, "-c", "import build")
        self.assertIn("looks_odd", done.stderr)
        self.assertNotEqual(done.returncode, 0)

    def test_a_folder_without_settings_is_refused(self):
        self.assertNotEqual(self.run_in(None, "run.py", "BATCH", "check").returncode, 0)

    def test_the_result_of_a_script_is_passed_on(self):
        done = self.run_in({"read": "2026-12-25", "built": "2026-12-27", "reviewed": {}}, "run.py", "BATCH", "check", "--base", "HEAD")
        self.assertEqual(done.returncode, 2, done.stderr)   # argparse: --store and --pages are missing


if __name__ == "__main__":
    unittest.main()
