"""A thread's history: the states it was in, each with its start and end."""

import unittest

from ipcmap.activity import StateSpan, read_activity
from ipcmap.model import STATE_REPLY_BLOCKED, STATE_RUNNING, ThreadRef
from ipcmap.trace import parse_trace
from test_blocked_time import WORKED_EXAMPLE

import fixtures

CLIENT = ThreadRef(10, 1)
SERVER = ThreadRef(20, 1)
TRACE_END = 0xBB8


class ThreadHistoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        trace = parse_trace(WORKED_EXAMPLE.splitlines(keepends=True), "worked")
        cls.activity = read_activity(trace)

    def test_each_state_lasts_until_the_next_one(self):
        self.assertEqual(
            self.activity.spans(CLIENT)[:2],
            (
                StateSpan(0x64, 0xC9, STATE_RUNNING, 30),
                StateSpan(0xC9, 0x3E9, STATE_REPLY_BLOCKED, 30),
            ),
        )

    def test_the_last_state_lasts_to_the_end_of_the_trace(self):
        last = self.activity.spans(CLIENT)[-1]

        self.assertEqual(last, StateSpan(0x7D1, TRACE_END, STATE_REPLY_BLOCKED, 30))

    def test_spans_leave_no_gap_between_them(self):
        spans = self.activity.spans(SERVER)

        for before, after in zip(spans, spans[1:], strict=False):
            self.assertEqual(before.end, after.start)

    def test_a_thread_never_seen_has_no_history(self):
        self.assertEqual(self.activity.spans(ThreadRef(99, 1)), ())

    def test_usual_priority_is_the_one_held_longest(self):
        self.assertEqual(self.activity.usual_priority(CLIENT), 30)
        self.assertEqual(self.activity.usual_priority(SERVER), 5)

    def test_a_thread_never_seen_has_no_usual_priority(self):
        self.assertIsNone(self.activity.usual_priority(ThreadRef(99, 1)))


# Thread 20/1 spends half the Trace at priority 5 and half at 30.
# Thread 30/1 is at priority 10 for 5 cycles in 1000, then at 20.
CHANGING_PRIORITIES = """\
TRACEPRINTER version 1.02
  TRACE_CYCLES_PER_SEC:: 1000000
 -- KERNEL EVENTS --
t:0x0 CPU:00 THREAD          :THRUNNING          pid:20 tid:1 priority:5 policy:1
t:0x0 CPU:01 THREAD          :THRUNNING          pid:30 tid:1 priority:10 policy:1
t:0x5 CPU:01 THREAD          :THRUNNING          pid:30 tid:1 priority:20 policy:1
t:0x1f4 CPU:00 THREAD          :THREADY            pid:20 tid:1 priority:30 policy:1
t:0x3e8 CPU:00 THREAD          :THRUNNING          pid:20 tid:1 priority:30 policy:1
"""


class PriorityRangeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        trace = parse_trace(CHANGING_PRIORITIES.splitlines(keepends=True), "changing")
        cls.activity = read_activity(trace)

    def test_a_thread_that_spends_real_time_at_two_priorities_has_a_range(self):
        self.assertEqual(self.activity.priority_range(ThreadRef(20, 1)), (5, 30))

    def test_a_priority_held_only_briefly_is_left_out(self):
        self.assertIsNone(self.activity.priority_range(ThreadRef(30, 1)))

    def test_a_thread_never_seen_has_no_range(self):
        self.assertIsNone(self.activity.priority_range(ThreadRef(99, 1)))


class RealPriorityRangeTest(unittest.TestCase):
    def logger(self, path):
        analysis = fixtures.analysis(path, only=fixtures.DEMO_PROCESSES)
        process = next(p for p in analysis.processes if p.name == "logger")
        return next(t for t in process.threads if t.name == "receive")

    def test_with_inheritance_on_the_logger_ranges_from_its_own_priority_to_the_clients(self):
        self.assertEqual(self.logger(fixtures.INHERIT).priority_range, (8, 40))

    def test_with_inheritance_off_the_logger_stays_at_its_own_priority(self):
        logger = self.logger(fixtures.INVERSION)

        self.assertIsNone(logger.priority_range)
        self.assertEqual(logger.priority, 8)


if __name__ == "__main__":
    unittest.main()
