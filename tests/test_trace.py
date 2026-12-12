import gzip
import tempfile
import unittest
from pathlib import Path

from ipcmap.events import MessageSent, ProcessNamed, ThreadState
from ipcmap.model import STATE_RUNNING
from ipcmap.trace import TraceError, parse_trace, read_trace

import fixtures


class ReadRealTraceTest(unittest.TestCase):
    def test_reads_the_clock_rate_from_the_header(self):
        self.assertEqual(fixtures.trace(fixtures.INVERSION).cycles_per_second, 62_500_000)

    def test_decodes_the_kernel_events_it_uses(self):
        events = fixtures.trace(fixtures.INVERSION).events

        self.assertGreater(len(events), 10_000)
        self.assertTrue(any(isinstance(e, MessageSent) for e in events))

    def test_spans_every_event_including_the_ones_it_does_not_use(self):
        trace = fixtures.trace(fixtures.INVERSION)

        self.assertLessEqual(trace.start, trace.events[0].time)
        self.assertGreaterEqual(trace.end, trace.events[-1].time)

    def test_fields_on_following_lines_belong_to_their_event(self):
        events = fixtures.trace(fixtures.INVERSION).events

        named = [e for e in events if isinstance(e, ProcessNamed) and e.name == "control_loop"]

        self.assertEqual(len(named), 1)

    def test_thread_state_events_carry_priority(self):
        events = fixtures.trace(fixtures.INVERSION).events

        running = next(e for e in events if isinstance(e, ThreadState) and e.state == STATE_RUNNING)

        self.assertIsInstance(running.priority, int)

    def test_a_whole_trace_is_complete(self):
        self.assertTrue(fixtures.trace(fixtures.INVERSION).is_complete)

    def test_the_trace_is_named_after_its_file(self):
        self.assertEqual(fixtures.trace(fixtures.INVERSION).name, "demo-inversion")


class DamagedTraceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(fixtures.INVERSION, "rt") as handle:
            cls.text = handle.read()

    def test_a_trace_cut_off_mid_line_is_read_but_incomplete(self):
        cut = self.text[: len(self.text) // 2]
        cut = cut[: cut.rindex("\n") + 20]

        trace = parse_trace(cut.splitlines(keepends=True), "cut")

        self.assertFalse(trace.is_complete)
        self.assertGreater(len(trace.events), 10_000)

    def test_a_trace_with_a_missing_buffer_is_incomplete(self):
        lines = self.text.splitlines(keepends=True)
        starts = [i for i, line in enumerate(lines) if ":BUFFER " in line and "CPU:00" in line]
        without_one_buffer = lines[: starts[10]] + lines[starts[11] :]

        trace = parse_trace(without_one_buffer, "gap")

        self.assertFalse(trace.is_complete)

    def test_empty_input_is_not_a_trace(self):
        with self.assertRaisesRegex(TraceError, "empty"):
            parse_trace([], "empty")

    def test_text_that_is_not_traceprinter_output_is_not_a_trace(self):
        with self.assertRaisesRegex(TraceError, "traceprinter"):
            parse_trace(["hello\n", "world\n"], "prose")

    def test_a_header_with_no_events_is_not_a_trace(self):
        header = self.text[: self.text.index(" -- KERNEL EVENTS -- ")]

        with self.assertRaisesRegex(TraceError, "no events"):
            parse_trace(header.splitlines(keepends=True), "header-only")

    def test_an_event_with_an_unreadable_number_is_a_trace_error(self):
        bad = self.text.replace(" priority:10 ", " priority:high ", 1)
        self.assertNotEqual(bad, self.text)

        with self.assertRaisesRegex(TraceError, "priority"):
            parse_trace(bad.splitlines(keepends=True), "bad-number")

    def test_a_send_that_does_not_name_its_server_is_a_trace_error(self):
        lines = self.text.splitlines(keepends=True)
        at = next(i for i, line in enumerate(lines) if ":SND_MESSAGE" in line)
        lines[at] = lines[at][: lines[at].index(":SND_MESSAGE") + len(":SND_MESSAGE")] + "\n"
        while lines[at + 1][:1].isspace():
            del lines[at + 1]

        with self.assertRaisesRegex(TraceError, "SND_MESSAGE"):
            parse_trace(lines, "no-server")

    def test_a_missing_file_is_reported_as_a_trace_error(self):
        with self.assertRaisesRegex(TraceError, "cannot read"):
            read_trace(Path("no-such-trace.txt"))

    def test_a_binary_trace_file_is_rejected_with_advice(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "t.kev"
            path.write_bytes(b"\x00\x01\x02TRACE\xff\xfe" * 50)

            with self.assertRaisesRegex(TraceError, "traceprinter"):
                read_trace(path)
