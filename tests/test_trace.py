import gzip
import tempfile
import unittest
from pathlib import Path

import fixtures
from ipcmap.trace import TraceError, parse_trace, read_trace


class ReadRealTraceTest(unittest.TestCase):
    def test_reads_the_clock_rate_from_the_header(self):
        self.assertEqual(fixtures.trace(fixtures.INVERSION).cycles_per_second, 62_500_000)

    def test_events_are_in_the_order_recorded(self):
        events = fixtures.trace(fixtures.INVERSION).events

        self.assertGreater(len(events), 50_000)
        self.assertEqual(events[0].cls, "CONTROL")

    def test_fields_on_following_lines_belong_to_their_event(self):
        events = fixtures.trace(fixtures.INVERSION).events

        named = [
            e
            for e in events
            if e.name == "PROCCREATE_NAME" and e.fields["name"].endswith("control_loop")
        ]

        self.assertEqual(len(named), 1)
        self.assertIn("pid", named[0].fields)
        self.assertIn("ppid", named[0].fields)

    def test_thread_state_events_carry_priority(self):
        events = fixtures.trace(fixtures.INVERSION).events

        running = next(e for e in events if e.name == "THRUNNING")

        self.assertTrue(running.fields["priority"].isdigit())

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
        starts = [
            i for i, line in enumerate(lines) if ":BUFFER " in line and "CPU:00" in line
        ]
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

    def test_a_missing_file_is_reported_as_a_trace_error(self):
        with self.assertRaisesRegex(TraceError, "cannot read"):
            read_trace(Path("no-such-trace.txt"))

    def test_a_binary_trace_file_is_rejected_with_advice(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "t.kev"
            path.write_bytes(b"\x00\x01\x02TRACE\xff\xfe" * 50)

            with self.assertRaisesRegex(TraceError, "traceprinter"):
                read_trace(path)
