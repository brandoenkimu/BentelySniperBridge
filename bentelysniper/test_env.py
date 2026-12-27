import os
import tempfile
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

from .env import load_env


class EnvFileTests(SimpleTestCase):
    def test_values_load_from_the_file_but_real_environment_wins(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / ".env"
            path.write_text("SNIPER_TEST_A=from-file\nSNIPER_TEST_B=from-file\n# a comment\n")
            with mock.patch.dict(os.environ, {"SNIPER_TEST_B": "real"}):
                load_env(path)
                self.assertEqual(os.environ["SNIPER_TEST_A"], "from-file")
                self.assertEqual(os.environ["SNIPER_TEST_B"], "real")

    def test_missing_file_is_fine(self):
        self.assertFalse(load_env("/definitely/not/here/.env"))

    def test_example_files_exist_and_secrets_are_ignored_by_git(self):
        root = Path(__file__).resolve().parent.parent
        self.assertTrue((root / ".env.example").exists())
        self.assertTrue((root / "bridge_agent" / ".env.example").exists())
        self.assertIn(".env", (root / ".gitignore").read_text().splitlines())
        self.assertFalse((root / ".env").exists(), "a real .env must never be shipped in the project")

    def test_example_files_only_use_names_the_code_reads(self):
        root = Path(__file__).resolve().parent.parent
        names = {line.split("=")[0].strip("# ").strip() for line in (root / ".env.example").read_text().splitlines()
                 if "=" in line and not line.startswith("# Make")}
        source = (root / "bentelysniper" / "settings.py").read_text()
        for name in sorted(n for n in names if n.isupper()):
            self.assertIn(name, source, f"{name} is in .env.example but never read by settings.py")
