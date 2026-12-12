import re
import unittest

from ipcmap.model import Analysis, Edge, Process, Thread, ThreadRef
from ipcmap.report import render_report

import sample_model


class ReportTest(unittest.TestCase):
    def test_names_every_process(self):
        report = render_report(sample_model.with_findings())

        for process in sample_model.PROCESSES:
            self.assertIn(process.name, report)

    def test_makes_no_network_requests(self):
        report = render_report(sample_model.with_findings())

        self.assertIsNone(re.search(r"https?://", report))
        self.assertNotIn("<link", report)
        self.assertIsNone(re.search(r"<script[^>]*\ssrc=", report))

    def test_says_plainly_when_there_are_no_findings(self):
        report = render_report(sample_model.without_findings())

        self.assertIn("No findings", report)

    def test_lists_each_finding_with_its_kind(self):
        report = render_report(sample_model.with_findings())

        self.assertNotIn("No findings", report)
        self.assertIn("Inversion", report)
        self.assertIn("Blocked Cycle", report)
        for finding in sample_model.FINDINGS:
            self.assertIn(finding.summary, report)

    def test_escapes_names_taken_from_the_trace(self):
        hostile = '<script>alert("x")</script>'
        analysis = Analysis(
            hostile,
            (
                Process(1, hostile, (Thread(1, hostile),)),
                Process(2, "server", (Thread(1, "main"),)),
            ),
            (Edge(ThreadRef(1, 1), 2, 1),),
        )

        report = render_report(analysis)

        self.assertNotIn(hostile, report)
        self.assertNotIn("<script>alert", report)

    def test_says_when_the_trace_is_incomplete(self):
        analysis = Analysis("t", (), (), is_complete=False)

        self.assertIn("incomplete", render_report(analysis).lower())

    def test_carries_the_details_of_each_edge(self):
        report = render_report(sample_model.with_findings())

        self.assertIn('data-messages="412"', report)
        self.assertIn('data-server="logger"', report)

    def test_is_one_complete_html_document(self):
        report = render_report(sample_model.with_findings())

        self.assertTrue(report.startswith("<!DOCTYPE html>"))
        self.assertEqual(report.count("<html"), 1)
        self.assertTrue(report.rstrip().endswith("</html>"))


class FindingHighlightTest(unittest.TestCase):
    def test_only_edges_a_finding_runs_along_are_highlighted(self):
        report = render_report(sample_model.with_findings())

        highlighted = re.findall(r'<g class="edge ([a-z -]+)" id="(edge-\d)"', report)

        self.assertEqual(
            highlighted,
            [
                ("inversion", "edge-0"),
                ("blocked-cycle", "edge-3"),
                ("blocked-cycle", "edge-4"),
            ],
        )


class FilteredMapTest(unittest.TestCase):
    def test_says_when_the_map_was_limited_to_some_programs(self):
        analysis = Analysis("t", (), (), only=("logger", "planner"))

        self.assertIn("only the Edges between: logger, planner", render_report(analysis))

    def test_says_nothing_about_a_filter_when_there_is_none(self):
        self.assertNotIn("only the Edges between", render_report(Analysis("t", (), ())))


class RealFindingReportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import fixtures

        cls.inversion = render_report(
            fixtures.analysis(fixtures.INVERSION, fixtures.DEMO_PROCESSES)
        )
        cls.cycle = render_report(fixtures.analysis(fixtures.CYCLE, fixtures.DEMO_PROCESSES))

    def test_an_inversion_is_shown_with_its_facts_and_evidence(self):
        self.assertIn("34 of 70 messages", self.inversion)
        self.assertIn("_NTO_CHF_FIXED_PRIORITY", self.inversion)
        self.assertEqual(self.inversion.count('<svg class="timeline inversion"'), 1)
        self.assertEqual(self.inversion.count('class="row-label"'), 3)

    def test_a_blocked_cycle_is_shown_with_its_ring_and_evidence(self):
        self.assertIn("Stuck behind it", self.cycle)
        self.assertEqual(self.cycle.count('<svg class="timeline blocked-cycle"'), 1)
        self.assertEqual(len(re.findall(r'<g class="edge blocked-cycle"', self.cycle)), 2)

    def test_edges_carry_their_blocked_time(self):
        self.assertIn('data-blocked="1.14 s total, 33.7 ms worst"', self.inversion)
        self.assertIn("Timings are those of the Target", self.inversion)

    def test_real_reports_make_no_network_requests(self):
        for report in (self.inversion, self.cycle):
            self.assertIsNone(re.search(r"https?://", report))


class PriorityRangeReportTest(unittest.TestCase):
    def render(self, logger: Thread) -> str:
        return render_report(
            Analysis(
                "t",
                (Process(1, "client", (Thread(1, "main", 40),)), Process(2, "logger", (logger,))),
                (Edge(ThreadRef(1, 1), 2, 3),),
            )
        )

    def test_a_thread_whose_priority_changed_shows_the_range(self):
        page = self.render(Thread(1, "receive", 40, (8, 40)))

        self.assertIn("prio 8–40", page)

    def test_a_thread_with_a_steady_priority_shows_just_that(self):
        page = self.render(Thread(1, "receive", 8))

        self.assertIn(">prio 8<", page)
