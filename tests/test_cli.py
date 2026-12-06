"""End to end: the command line, as a user would meet it."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from tests.helpers import SCARRED_HISTORY, make_repo

ROOT = Path(__file__).resolve().parents[1]


def run(*args: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    return subprocess.run(
        [sys.executable, "-m", "cambium", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        env=env,
    )


class CliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.repo = make_repo(os.path.join(cls.tmp.name, "specimen"), SCARRED_HISTORY)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_report(self) -> None:
        result = run("report", self.repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CAMBIUM FIELD REPORT", result.stdout)
        self.assertIn(f"source        {self.repo}", result.stdout)
        self.assertIn("2019", result.stdout)
        self.assertIn("missing", result.stdout)
        self.assertIn("wound", result.stdout)
        self.assertIn("UTC author date", result.stdout)
        self.assertIn("not health or productivity measures", result.stdout)
        self.assertIn("normalized within this repository", result.stdout)
        self.assertIn("merge commits are excluded by default", result.stdout)

    def test_ring_writes_svg_and_archive(self) -> None:
        svg_path = os.path.join(self.tmp.name, "plate.svg")
        json_path = os.path.join(self.tmp.name, "plate.json")
        result = run("ring", self.repo, "-o", svg_path, "--json", json_path)
        self.assertEqual(result.returncode, 0, result.stderr)
        ET.parse(svg_path)
        record = json.loads(Path(json_path).read_text())
        self.assertEqual(record["format"], "cambium/1")
        self.assertEqual(record["name"], "specimen")

    def test_archived_record_can_be_rendered_without_the_repo(self) -> None:
        json_path = os.path.join(self.tmp.name, "archive.json")
        self.assertEqual(run("json", self.repo, "-o", json_path).returncode, 0)
        result = run("report", json_path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CAMBIUM FIELD REPORT", result.stdout)

    def test_rwl_output_is_parsable(self) -> None:
        result = run("rwl", self.repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        header = result.stdout.splitlines()[0]
        self.assertEqual(header[6:10], "2014")
        self.assertTrue(result.stdout.strip().endswith("999"))

    def test_rwl_can_be_read_back_as_a_specimen(self) -> None:
        rwl_path = os.path.join(self.tmp.name, "core.rwl")
        self.assertEqual(run("rwl", self.repo, "-o", rwl_path).returncode, 0)
        result = run("report", rwl_path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("bare width series", result.stdout)
        self.assertIn("widths", result.stdout)

    def test_crossdate_self_is_secure(self) -> None:
        result = run("crossdate", self.repo, self.repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("DATED", result.stdout)
        self.assertIn("secure", result.stdout)
        self.assertIn("does not account for autocorrelation", result.stdout)

    def test_missing_specimen_is_an_error_not_a_traceback(self) -> None:
        result = run("report", os.path.join(self.tmp.name, "does-not-exist"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("cambium:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_version(self) -> None:
        result = run("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn("cambium 0.1.0", result.stdout)


if __name__ == "__main__":
    unittest.main()
