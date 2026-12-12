"""A thread's history: the states it was in, each with its start and end."""

import unittest

from ipcmap.activity import StateSpan, read_activity
from ipcmap.model import STATE_REPLY_BLOCKED, STATE_RUNNING, ThreadRef
from ipcmap.trace import parse_trace
from test_blocked_time import WORKED_EXAMPLE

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


if __name__ == "__main__":
    unittest.main()
