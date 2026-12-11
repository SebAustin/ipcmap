"""Tests for the ipcmap command line, run the way a user runs it."""

import subprocess
import sys
import unittest

EXIT_UNREADABLE = 2


def run_ipcmap(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "ipcmap", *args],
        capture_output=True,
        text=True,
        check=False,
    )


class VersionTest(unittest.TestCase):
    def test_version_prints_name_and_version_and_exits_zero(self):
        result = run_ipcmap("--version")

        self.assertEqual(result.returncode, 0)
        self.assertRegex(result.stdout, r"^ipcmap \d+\.\d+\.\d+\n$")


class UsageTest(unittest.TestCase):
    def test_no_command_prints_usage_and_exits_non_zero(self):
        result = run_ipcmap()

        self.assertEqual(result.returncode, EXIT_UNREADABLE)
        self.assertIn("usage: ipcmap", result.stderr)

    def test_help_lists_both_commands(self):
        result = run_ipcmap("--help")

        self.assertEqual(result.returncode, 0)
        self.assertIn("analyze", result.stdout)
        self.assertIn("capture", result.stdout)


class NotImplementedYetTest(unittest.TestCase):
    def test_analyze_says_it_is_not_implemented_and_exits_non_zero(self):
        result = run_ipcmap("analyze", "trace.txt")

        self.assertEqual(result.returncode, EXIT_UNREADABLE)
        self.assertIn("analyze is not implemented yet", result.stderr)

    def test_capture_says_it_is_not_implemented_and_exits_non_zero(self):
        result = run_ipcmap("capture")

        self.assertEqual(result.returncode, EXIT_UNREADABLE)
        self.assertIn("capture is not implemented yet", result.stderr)


if __name__ == "__main__":
    unittest.main()
