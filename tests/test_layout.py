import itertools
import unittest

import sample_model
from ipcmap.layout import layout_map
from ipcmap.model import Analysis, Edge, Process, Thread, ThreadRef


def _box(layout, pid):
    return next(node for node in layout.nodes if node.pid == pid)


def _overlap(a, b):
    return (
        a.x < b.x + b.width
        and b.x < a.x + a.width
        and a.y < b.y + b.height
        and b.y < a.y + a.height
    )


class LayoutTest(unittest.TestCase):
    def test_a_client_is_placed_left_of_its_server(self):
        layout = layout_map(sample_model.without_findings())

        self.assertLess(
            _box(layout, sample_model.CONTROL).x, _box(layout, sample_model.LOGGER).x
        )

    def test_every_process_is_placed_once(self):
        analysis = sample_model.with_findings()

        layout = layout_map(analysis)

        self.assertEqual(
            sorted(node.pid for node in layout.nodes),
            sorted(process.pid for process in analysis.processes),
        )

    def test_no_two_processes_overlap(self):
        layout = layout_map(sample_model.with_findings())

        for a, b in itertools.combinations(layout.nodes, 2):
            self.assertFalse(_overlap(a, b), f"{a.pid} overlaps {b.pid}")

    def test_every_process_fits_inside_the_map(self):
        layout = layout_map(sample_model.with_findings())

        for node in layout.nodes:
            self.assertGreaterEqual(node.x, 0)
            self.assertGreaterEqual(node.y, 0)
            self.assertLessEqual(node.x + node.width, layout.width)
            self.assertLessEqual(node.y + node.height, layout.height)

    def test_two_processes_that_message_each_other_are_both_placed(self):
        layout = layout_map(sample_model.with_findings())

        self.assertNotEqual(
            _box(layout, sample_model.GRIPPER).x, _box(layout, sample_model.SAFETY).x
        )

    def test_every_edge_gets_a_route_for_both_states(self):
        analysis = sample_model.with_findings()

        layout = layout_map(analysis)

        self.assertEqual(len(layout.routes), len(analysis.edges))
        for route in layout.routes:
            self.assertTrue(route.expanded_path.startswith("M"))
            self.assertTrue(route.collapsed_path.startswith("M"))

    def test_a_process_that_messages_itself_gets_a_route(self):
        analysis = Analysis(
            "t",
            (Process(1, "solo", (Thread(1, "main"), Thread(2, "worker"))),),
            (Edge(ThreadRef(1, 2), 1, 5),),
        )

        layout = layout_map(analysis)

        self.assertEqual(len(layout.routes), 1)
        self.assertGreater(layout.width, _box(layout, 1).x + _box(layout, 1).width)

    def test_the_same_model_always_gives_the_same_layout(self):
        self.assertEqual(
            layout_map(sample_model.with_findings()),
            layout_map(sample_model.with_findings()),
        )

    def test_an_empty_model_gives_an_empty_map(self):
        layout = layout_map(Analysis("t", (), ()))

        self.assertEqual(layout.nodes, ())
        self.assertEqual(layout.routes, ())
