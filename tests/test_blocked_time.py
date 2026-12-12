import unittest

from ipcmap.activity import read_activity
from ipcmap.analyze import analyze
from ipcmap.model import WaitStats
from ipcmap.trace import parse_trace

import fixtures

# A miniature Trace in traceprinter's format, with a clock of one cycle per
# microsecond so the arithmetic can be checked by eye. Not a recording.
#
#   200  client sends          Send Wait  = 400 - 200  = 200
#   400  server receives       Reply Wait = 1000 - 400 = 600
#   1000 server replies        Blocked    = 1000 - 200 = 800
#
#   2000 client sends again    Send Wait  = 2100 - 2000 = 100
#   2100 server receives       never answered
WORKED_EXAMPLE = """\
TRACEPRINTER version 1.02
  TRACE_CYCLES_PER_SEC:: 1000000
 -- KERNEL EVENTS --
t:0x64 CPU:00 THREAD          :THRUNNING          pid:10 tid:1 priority:30 policy:1
t:0xc8 CPU:00 COMM            :SND_MESSAGE        rcvid:0x00000005 pid:20
t:0xc9 CPU:00 THREAD          :THREPLY            pid:10 tid:1 priority:30 policy:1
t:0x12c CPU:00 THREAD          :THRUNNING          pid:20 tid:1 priority:5 policy:1
t:0x190 CPU:00 COMM            :REC_MESSAGE        rcvid:0x00000005 pid:20
t:0x3e8 CPU:00 COMM            :REPLY_MESSAGE      tid:1 pid:10
t:0x3e9 CPU:00 THREAD          :THRUNNING          pid:10 tid:1 priority:30 policy:1
t:0x7d0 CPU:00 COMM            :SND_MESSAGE        rcvid:0x00000005 pid:20
t:0x7d1 CPU:00 THREAD          :THREPLY            pid:10 tid:1 priority:30 policy:1
t:0x7d2 CPU:00 THREAD          :THRUNNING          pid:20 tid:1 priority:5 policy:1
t:0x834 CPU:00 COMM            :REC_MESSAGE        rcvid:0x00000005 pid:20
t:0xbb8 CPU:00 THREAD          :THRUNNING          pid:20 tid:1 priority:5 policy:1
"""


def sampler_edge(result):
    return next(
        edge
        for edge in result.edges
        if result.process(edge.client.pid).name == "control_loop"
        and result.thread(edge.client).name == "sampler"
        and result.process(edge.server_pid).name == "logger"
    )


class WorkedExampleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        trace = parse_trace(WORKED_EXAMPLE.splitlines(keepends=True), "worked")
        (cls.edge,) = analyze(trace).edges

    def test_send_wait_runs_from_send_to_receive(self):
        self.assertEqual(self.edge.send_wait, WaitStats(count=2, total_us=300, worst_us=200))

    def test_reply_wait_runs_from_receive_to_reply(self):
        self.assertEqual(self.edge.reply_wait, WaitStats(count=1, total_us=600, worst_us=600))

    def test_blocked_time_is_the_whole_wait_of_an_answered_message(self):
        self.assertEqual(self.edge.blocked, WaitStats(count=1, total_us=800, worst_us=800))

    def test_a_message_never_answered_is_counted_not_dropped(self):
        self.assertEqual(self.edge.message_count, 2)
        self.assertEqual(self.edge.unanswered, 1)


class InversionTraceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.edge = sampler_edge(fixtures.analysis(fixtures.INVERSION))

    def test_every_sampler_message_was_answered(self):
        self.assertEqual(self.edge.blocked.count, fixtures.INVERSION_CYCLES)
        self.assertEqual(self.edge.unanswered, 0)

    def test_worst_blocked_time_matches_what_the_target_measured(self):
        # The program timed its own send; the Trace sees slightly less.
        self.assertLessEqual(self.edge.blocked.worst_us, fixtures.INVERSION_WORST_US)
        self.assertGreater(self.edge.blocked.worst_us, fixtures.INVERSION_WORST_US * 0.98)

    def test_the_time_was_lost_waiting_to_be_received(self):
        self.assertGreater(self.edge.send_wait.worst_us, 10 * self.edge.reply_wait.worst_us)

    def test_as_many_messages_overran_the_deadline_as_the_target_counted(self):
        activity = read_activity(fixtures.trace(fixtures.INVERSION))
        names = activity.process_names

        overran = sum(
            activity.microseconds(x.replied - x.sent) > fixtures.DEADLINE_US
            for x in activity.exchanges
            if names.get(x.client.pid) == "control_loop"
            and activity.thread_names.get(x.client) == "sampler"
            and names.get(x.server_pid) == "logger"
        )

        self.assertEqual(overran, fixtures.INVERSION_MISSES)


class InheritTraceTest(unittest.TestCase):
    def test_with_inheritance_the_sampler_never_waits_long(self):
        edge = sampler_edge(fixtures.analysis(fixtures.INHERIT))

        self.assertLessEqual(edge.blocked.worst_us, fixtures.INHERIT_WORST_US)
        self.assertLess(edge.blocked.worst_us, fixtures.DEADLINE_US)


class CycleTraceTest(unittest.TestCase):
    def test_the_three_messages_in_and_behind_the_ring_are_never_answered(self):
        result = fixtures.analysis(fixtures.CYCLE, fixtures.DEMO_PROCESSES)

        unanswered = {
            (result.process(e.client.pid).name, result.process(e.server_pid).name)
            for e in result.edges
            if e.unanswered
        }

        self.assertEqual(
            unanswered,
            {
                ("control_loop", "gripper_srv"),
                ("gripper_srv", "safety_srv"),
                ("safety_srv", "gripper_srv"),
            },
        )
