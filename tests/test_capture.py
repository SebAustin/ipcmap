import subprocess
import tempfile
import unittest
from pathlib import Path

from ipcmap.capture import CaptureError, CaptureOptions, capture

TRACE_TEXT = "TRACEPRINTER version 1.02\n -- KERNEL EVENTS -- \n"


class FakeTarget:
    """Stands in for ssh: records each remote command and plays a Target."""

    def __init__(self, has_tracelogger=True, traceprinter="/usr/bin/traceprinter"):
        self.has_tracelogger = has_tracelogger
        self.traceprinter = traceprinter
        self.unreachable = False
        self.fail_recording = False
        self.output = TRACE_TEXT
        self.commands = []
        self.ssh_args = []
        self.uploads = []

    def __call__(self, args, stdin=None, stdout=None, **_):
        self.ssh_args.append(list(args[:-1]))
        command = args[-1]
        self.commands.append(command)
        if self.unreachable:
            return subprocess.CompletedProcess(args, 255, "", "ssh: connect refused")
        if "command -v" in command:
            found = []
            if self.has_tracelogger:
                found.append("tracelogger=/system/bin/tracelogger")
            if self.traceprinter:
                found.append(f"traceprinter={self.traceprinter}")
            return subprocess.CompletedProcess(args, 0, "\n".join(found) + "\n", "")
        if command.startswith("cat >"):
            self.uploads.append(stdin.read())
            return subprocess.CompletedProcess(args, 0, "", "")
        if "tracelogger -w" in command:
            code = 1 if self.fail_recording else 0
            return subprocess.CompletedProcess(args, code, "", "tracelogger: no space")
        if command.startswith("rm -f"):
            return subprocess.CompletedProcess(args, 0, "", "")
        if "traceprinter" in command and "tracelogger" not in command:
            stdout.write(self.output.encode())
            return subprocess.CompletedProcess(args, 0, "", "")
        return subprocess.CompletedProcess(args, 0, "", "")


class CaptureTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.output = self.folder / "trace.txt"
        self.target = FakeTarget()

    def options(self, **changes):
        values = dict(host="10.0.0.5", output=self.output, seconds=3)
        values.update(changes)
        return CaptureOptions(**values)

    def test_records_converts_and_saves_the_trace_text(self):
        path = capture(self.options(), run=self.target)

        self.assertEqual(path, self.output)
        self.assertEqual(self.output.read_text(), TRACE_TEXT)

    def test_records_in_wide_mode_for_the_requested_time(self):
        capture(self.options(seconds=7), run=self.target)

        recording = next(c for c in self.target.commands if "tracelogger -w" in c)

        self.assertIn("-s 7", recording)

    def test_removes_its_files_from_the_target_afterwards(self):
        capture(self.options(), run=self.target)

        self.assertTrue(self.target.commands[-1].startswith("rm -f /dev/shmem/ipcmap-"))

    def test_removes_its_files_even_when_recording_fails(self):
        self.target.fail_recording = True

        with self.assertRaisesRegex(CaptureError, "no space"):
            capture(self.options(), run=self.target)

        self.assertTrue(self.target.commands[-1].startswith("rm -f /dev/shmem/ipcmap-"))
        self.assertFalse(self.output.exists())

    def test_an_unreachable_target_is_reported_as_such(self):
        self.target.unreachable = True

        with self.assertRaisesRegex(CaptureError, "cannot reach 10.0.0.5"):
            capture(self.options(), run=self.target)

    def test_a_target_without_tracelogger_is_reported(self):
        target = FakeTarget(has_tracelogger=False)

        with self.assertRaisesRegex(CaptureError, "tracelogger"):
            capture(self.options(), run=target)

    def test_a_target_without_traceprinter_says_how_to_supply_it(self):
        target = FakeTarget(traceprinter=None)

        with self.assertRaisesRegex(CaptureError, "--push-traceprinter"):
            capture(self.options(), run=target)

    def test_a_local_traceprinter_can_be_pushed_and_is_removed_afterwards(self):
        target = FakeTarget(traceprinter=None)
        local = self.folder / "traceprinter"
        local.write_bytes(b"\x7fELF-binary")

        capture(self.options(push_traceprinter=local), run=target)

        self.assertEqual(target.uploads, [b"\x7fELF-binary"])
        self.assertIn("ipcmap-traceprinter-", target.commands[-1])

    def test_a_command_can_be_run_on_the_target_while_recording(self):
        capture(self.options(run_command="./run_demo.sh inversion 2"), run=self.target)

        recording = next(c for c in self.target.commands if "tracelogger -w" in c)

        self.assertIn("./run_demo.sh inversion 2", recording)
        self.assertIn("wait", recording)

    def test_port_user_and_identity_are_passed_to_ssh(self):
        key = self.folder / "id_target"
        capture(
            self.options(port=2222, user="root", identity=key), run=self.target
        )

        args = self.target.ssh_args[0]

        self.assertIn("root@10.0.0.5", args)
        self.assertEqual(args[args.index("-p") + 1], "2222")
        self.assertEqual(args[args.index("-i") + 1], str(key))

    def test_output_that_is_not_a_trace_is_rejected_and_not_saved(self):
        self.target.output = "traceprinter: cannot open file\n"

        with self.assertRaisesRegex(CaptureError, "did not produce a trace"):
            capture(self.options(), run=self.target)

        self.assertFalse(self.output.exists())

    def test_seconds_must_be_positive(self):
        with self.assertRaisesRegex(CaptureError, "seconds"):
            capture(self.options(seconds=0), run=self.target)
