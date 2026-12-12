import unittest

import fixtures
from ipcmap.model import (
    STATE_READY,
    STATE_REPLY_BLOCKED,
    STATE_RUNNING,
    STATE_SEND_BLOCKED,
    FindingKind,
)


def names(result, finding):
    """The threads of a Finding as (program, thread name) pairs."""
    return [
        (result.process(ref.pid).name, result.thread(ref).name)
        for ref in finding.threads
    ]


def facts(finding):
    return dict(finding.facts)


def row(result, finding, program):
    return next(
        r for r in finding.evidence.rows if result.process(r.thread.pid).name == program
    )


def time_in(segments, state, start, end):
    return sum(
        min(s.end_us, end) - max(s.start_us, start)
        for s in segments
        if s.state == state and min(s.end_us, end) > max(s.start_us, start)
    )


class InversionFindingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = fixtures.analysis(fixtures.INVERSION, fixtures.DEMO_PROCESSES)

    def test_the_inheritance_off_trace_has_exactly_one_inversion(self):
        self.assertEqual([f.kind for f in self.result.findings], [FindingKind.INVERSION])

    def test_it_names_the_blocked_thread_the_server_thread_and_the_one_that_ran(self):
        (finding,) = self.result.findings

        self.assertEqual(
            names(self.result, finding),
            [("control_loop", "sampler"), ("logger", "receive"), ("planner", "solve")],
        )
        self.assertIn("priority 40", finding.summary)
        self.assertIn("priority 8", finding.summary)
        self.assertIn("priority 20", finding.summary)

    def test_every_missed_deadline_was_an_inversion(self):
        (finding,) = self.result.findings

        self.assertEqual(
            facts(finding)["Happened"],
            f"{fixtures.INVERSION_MISSES} of {fixtures.INVERSION_CYCLES} messages",
        )

    def test_the_cause_is_read_from_the_channel_creation_in_the_trace(self):
        (finding,) = self.result.findings

        cause = facts(finding)["Cause"]

        self.assertIn("Inheritance is off", cause)
        self.assertIn("_NTO_CHF_FIXED_PRIORITY", cause)

    def test_it_runs_along_the_sampler_to_logger_edge(self):
        (finding,) = self.result.findings
        (key,) = finding.edges

        self.assertEqual(self.result.thread(key[0]).name, "sampler")
        self.assertEqual(self.result.process(key[1]).name, "logger")

    def test_the_inverted_time_cannot_exceed_the_time_the_sampler_was_blocked(self):
        (finding,) = self.result.findings
        evidence = finding.evidence

        inverted = sum(end - start for start, end in evidence.highlights)

        self.assertLessEqual(inverted, fixtures.INVERSION_WORST_US)
        self.assertGreater(inverted, 20_000)

    def test_evidence_shows_the_three_threads_doing_what_the_finding_says(self):
        (finding,) = self.result.findings
        evidence = finding.evidence
        start, end = evidence.highlights[0][0], evidence.highlights[-1][1]
        span = end - start

        sampler = row(self.result, finding, "control_loop").segments
        logger = row(self.result, finding, "logger").segments
        planner = row(self.result, finding, "planner").segments

        self.assertEqual(len(evidence.rows), 3)
        # The sampler is blocked throughout, the logger wants the CPU, and
        # the planner has it.
        blocked = time_in(sampler, STATE_REPLY_BLOCKED, start, end) + time_in(
            sampler, STATE_SEND_BLOCKED, start, end
        )
        self.assertGreater(blocked, 0.95 * span)
        self.assertGreater(time_in(logger, STATE_READY, start, end), 0.9 * span)
        self.assertGreater(time_in(planner, STATE_RUNNING, start, end), 0.9 * span)

    def test_evidence_stays_inside_its_window(self):
        (finding,) = self.result.findings
        evidence = finding.evidence

        for timeline_row in evidence.rows:
            for segment in timeline_row.segments:
                self.assertGreaterEqual(segment.start_us, evidence.start_us)
                self.assertLessEqual(segment.end_us, evidence.end_us)
                self.assertLess(segment.start_us, segment.end_us)


class NoInversionTest(unittest.TestCase):
    def test_with_inheritance_on_there_are_no_findings(self):
        self.assertEqual(fixtures.analysis(fixtures.INHERIT).findings, ())
        self.assertEqual(
            fixtures.analysis(fixtures.INHERIT, fixtures.DEMO_PROCESSES).findings, ()
        )

    def test_the_cycle_trace_has_no_inversion(self):
        kinds = {f.kind for f in fixtures.analysis(fixtures.CYCLE).findings}

        self.assertNotIn(FindingKind.INVERSION, kinds)


class WholeSystemInversionTest(unittest.TestCase):
    def test_without_a_filter_the_demo_inversion_is_still_the_first_finding(self):
        result = fixtures.analysis(fixtures.INVERSION)

        self.assertEqual(
            names(result, result.findings[0])[:2],
            [("control_loop", "sampler"), ("logger", "receive")],
        )

    def test_every_thread_in_a_finding_is_on_the_map(self):
        result = fixtures.analysis(fixtures.INVERSION)
        on_map = {(p.pid, t.tid) for p in result.processes for t in p.threads}

        for finding in result.findings:
            for ref in finding.threads:
                self.assertIn((ref.pid, ref.tid), on_map)


class BlockedCycleFindingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = fixtures.analysis(fixtures.CYCLE)

    def test_the_cycle_trace_has_exactly_one_blocked_cycle(self):
        self.assertEqual(
            [f.kind for f in self.result.findings], [FindingKind.BLOCKED_CYCLE]
        )

    def test_the_ring_is_the_two_servers_and_not_the_client_stuck_behind_them(self):
        (finding,) = self.result.findings
        ring = {(self.result.process(c.pid).name) for c, _ in finding.edges}

        self.assertEqual(ring, {"gripper_srv", "safety_srv"})
        self.assertEqual(facts(finding)["Stuck behind it"], "control_loop / T1 main")

    def test_it_says_what_each_thread_in_the_ring_is_waiting_for(self):
        (finding,) = self.result.findings
        waits = [value for key, value in finding.facts if key.startswith("Wait")]

        self.assertEqual(
            sorted(waits),
            [
                "gripper_srv / T1 receive sent to safety_srv, which received "
                "the message and never replied",
                "safety_srv / T1 receive sent to gripper_srv, which never "
                "received the message",
            ],
        )

    def test_it_lasted_to_the_end_of_the_trace(self):
        (finding,) = self.result.findings

        self.assertIn("to the end of the Trace", facts(finding)["Lasted"])

    def test_it_runs_along_both_edges_of_the_ring(self):
        (finding,) = self.result.findings

        self.assertEqual(len(finding.edges), 2)

    def test_evidence_shows_the_ring_threads_blocked_once_it_has_formed(self):
        (finding,) = self.result.findings
        evidence = finding.evidence
        ((start, end),) = evidence.highlights

        gripper = row(self.result, finding, "gripper_srv").segments
        safety = row(self.result, finding, "safety_srv").segments

        self.assertEqual(time_in(gripper, STATE_REPLY_BLOCKED, start, end), end - start)
        self.assertGreater(
            time_in(safety, STATE_SEND_BLOCKED, start, end), 0.95 * (end - start)
        )


class NoBlockedCycleTest(unittest.TestCase):
    def test_the_other_traces_have_no_blocked_cycle(self):
        for path in (fixtures.INVERSION, fixtures.INHERIT):
            kinds = {f.kind for f in fixtures.analysis(path).findings}

            self.assertNotIn(FindingKind.BLOCKED_CYCLE, kinds)
