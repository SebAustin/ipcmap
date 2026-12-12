import unittest

import fixtures
from fixtures import edge_count


class InversionTraceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = fixtures.analysis(fixtures.INVERSION)

    def test_sampler_sent_the_logger_one_message_per_cycle(self):
        self.assertEqual(
            edge_count(self.result, "control_loop", "sampler", "logger"),
            fixtures.INVERSION_CYCLES,
        )

    def test_planner_also_sent_to_the_logger(self):
        count = edge_count(self.result, "planner", "solve", "logger")

        # One message per 50 ms plan over two seconds, less when it was held up.
        self.assertGreater(count, 15)
        self.assertLessEqual(count, 41)

    def test_processes_are_named_by_program_not_path(self):
        names = {process.name for process in self.result.processes}

        self.assertLessEqual({"control_loop", "logger", "planner"}, names)
        self.assertFalse(any("/" in name for name in names))

    def test_threads_carry_the_priority_they_ran_at(self):
        priorities = {
            (process.name, thread.name): thread.priority
            for process in self.result.processes
            for thread in process.threads
        }

        self.assertEqual(priorities[("control_loop", "sampler")], 40)
        self.assertEqual(priorities[("planner", "solve")], 20)
        # Inheritance is off in this Trace, so the logger never leaves its own.
        self.assertEqual(priorities[("logger", "receive")], 8)

    def test_every_process_on_the_map_takes_part_in_an_edge_or_a_finding(self):
        involved = (
            {e.client.pid for e in self.result.edges}
            | {e.server_pid for e in self.result.edges}
            | {t.pid for f in self.result.findings for t in f.threads}
        )

        self.assertEqual({p.pid for p in self.result.processes}, involved)

    def test_duration_is_what_tracelogger_was_asked_for(self):
        self.assertAlmostEqual(self.result.duration_seconds, 4.0, delta=0.5)

    def test_names_the_trace_and_reports_it_complete(self):
        self.assertEqual(self.result.trace_name, "demo-inversion")
        self.assertTrue(self.result.is_complete)

    def test_a_short_lived_child_is_named_after_its_parent(self):
        self.assertFalse(any(p.name == "" for p in self.result.processes))


class InheritTraceTest(unittest.TestCase):
    def test_sampler_sent_the_logger_one_message_per_cycle(self):
        result = fixtures.analysis(fixtures.INHERIT)

        self.assertEqual(
            edge_count(result, "control_loop", "sampler", "logger"),
            fixtures.INHERIT_CYCLES,
        )


class CycleTraceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = fixtures.analysis(fixtures.CYCLE)

    def test_sampler_sent_the_logger_one_message_per_cycle(self):
        self.assertEqual(
            edge_count(self.result, "control_loop", "sampler", "logger"),
            fixtures.CYCLE_CYCLES,
        )

    def test_gripper_was_asked_until_the_ring_closed(self):
        self.assertEqual(
            edge_count(self.result, "control_loop", "main", "gripper_srv"),
            fixtures.GRIP_REQUESTS,
        )
        self.assertEqual(
            edge_count(self.result, "gripper_srv", "receive", "safety_srv"),
            fixtures.GRIP_REQUESTS,
        )

    def test_safety_asked_gripper_exactly_once(self):
        self.assertEqual(
            edge_count(self.result, "safety_srv", "receive", "gripper_srv"), 1
        )


class OnlyFilterTest(unittest.TestCase):
    def test_keeps_only_edges_between_the_named_processes(self):
        result = fixtures.analysis(fixtures.CYCLE, fixtures.DEMO_PROCESSES)

        self.assertEqual(
            {process.name for process in result.processes},
            set(fixtures.DEMO_PROCESSES),
        )
        self.assertEqual(
            edge_count(result, "control_loop", "sampler", "logger"),
            fixtures.CYCLE_CYCLES,
        )

    def test_a_name_that_matches_nothing_leaves_an_empty_map(self):
        result = fixtures.analysis(fixtures.CYCLE, ("no_such_program",))

        self.assertEqual(result.processes, ())
        self.assertEqual(result.edges, ())
