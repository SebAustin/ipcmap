"""Tests for the ipcmap command line, run the way a user runs it."""

import gzip
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
TRACES = Path(__file__).resolve().parent / "traces"
INVERSION = TRACES / "demo-inversion.txt.gz"
INHERIT = TRACES / "demo-inherit.txt.gz"
CYCLE = TRACES / "demo-cycle.txt.gz"
EXIT_FINDINGS = 1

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


class CaptureCommandTest(unittest.TestCase):
    def test_capture_needs_a_target(self):
        result = run_ipcmap("capture")

        self.assertEqual(result.returncode, EXIT_UNREADABLE)
        self.assertIn("target", result.stderr)

    def test_an_unreachable_target_exits_two_with_a_message(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "trace.txt"

            # Port 1 on this machine: nothing listens there.
            result = run_ipcmap(
                "capture", "127.0.0.1", "--port", "1", "--seconds", "1", "-o", str(output)
            )

            self.assertEqual(result.returncode, EXIT_UNREADABLE)
            self.assertIn("cannot reach 127.0.0.1", result.stderr)
            self.assertFalse(output.exists())


class AnalyzeTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.report = Path(self.folder.name) / "report.html"

    def analyze(self, trace, *extra):
        return run_ipcmap("analyze", str(trace), "-o", str(self.report), *extra)

    def test_writes_a_report_and_exits_zero_when_there_are_no_findings(self):
        result = self.analyze(INHERIT)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("control_loop", self.report.read_text(encoding="utf-8"))

    def test_prints_a_summary_with_the_busiest_edges(self):
        result = self.analyze(INHERIT)

        self.assertIn("demo-inherit", result.stdout)
        self.assertRegex(result.stdout, r"control_loop / T2 sampler -> logger +134")
        self.assertIn("Findings: none", result.stdout)
        self.assertIn(str(self.report), result.stdout)

    def test_an_inversion_exits_one_and_is_named_in_the_summary(self):
        result = self.analyze(INVERSION)

        self.assertEqual(result.returncode, EXIT_FINDINGS, result.stderr)
        self.assertIn("[Inversion] control_loop / T2 sampler", result.stdout)
        self.assertIn("Inversion", self.report.read_text(encoding="utf-8"))

    def test_a_blocked_cycle_exits_one_and_is_named_in_the_summary(self):
        result = self.analyze(CYCLE)

        self.assertEqual(result.returncode, EXIT_FINDINGS, result.stderr)
        self.assertIn("[Blocked Cycle]", result.stdout)

    def test_only_limits_the_map_to_the_named_programs(self):
        result = self.analyze(INHERIT, "--only", "control_loop,logger,planner")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("3 processes", result.stdout)

    def test_a_missing_trace_exits_two_with_a_message(self):
        result = self.analyze(Path(self.folder.name) / "missing.txt")

        self.assertEqual(result.returncode, EXIT_UNREADABLE)
        self.assertIn("cannot read", result.stderr)
        self.assertFalse(self.report.exists())

    def test_a_file_that_is_not_a_trace_exits_two_with_a_message(self):
        prose = Path(self.folder.name) / "notes.txt"
        prose.write_text("these are not the events you are looking for\n")

        result = self.analyze(prose)

        self.assertEqual(result.returncode, EXIT_UNREADABLE)
        self.assertIn("not traceprinter output", result.stderr)

    def test_an_incomplete_trace_is_analysed_and_flagged(self):
        with gzip.open(INHERIT, "rt") as handle:
            text = handle.read()
        cut = Path(self.folder.name) / "cut.txt"
        cut.write_text(text[: len(text) // 4])

        result = self.analyze(cut)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("incomplete", result.stdout)
        self.assertIn("incomplete", self.report.read_text(encoding="utf-8").lower())

    def test_the_report_is_named_after_the_trace_by_default(self):
        result = subprocess.run(
            [sys.executable, "-m", "ipcmap", "analyze", str(INHERIT)],
            capture_output=True,
            text=True,
            check=False,
            cwd=self.folder.name,
            env={**os.environ, "PYTHONPATH": str(SRC)},
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((Path(self.folder.name) / "demo-inherit.report.html").exists())


class UnexpectedEventTest(unittest.TestCase):
    def test_an_event_that_cannot_be_read_exits_two_and_names_the_event(self):
        with gzip.open(INVERSION, "rt") as handle:
            text = handle.read()
        with tempfile.TemporaryDirectory() as folder:
            trace = Path(folder) / "bad.txt"
            trace.write_text(text.replace(" priority:10 ", " priority:high ", 1))

            result = run_ipcmap("analyze", str(trace), "-o", str(Path(folder) / "r.html"))

        self.assertEqual(result.returncode, EXIT_UNREADABLE)
        self.assertIn("priority", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
