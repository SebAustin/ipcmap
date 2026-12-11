import unittest

from ipcmap.model import Analysis, Edge, Process, Thread, ThreadRef

CLIENT = Process(1, "client", (Thread(1, "main"),))
SERVER = Process(2, "server", (Thread(1, "main"),))


class AnalysisValidationTest(unittest.TestCase):
    def test_rejects_edge_to_unknown_server_process(self):
        with self.assertRaisesRegex(ValueError, "unknown server process"):
            Analysis("t", (CLIENT,), (Edge(ThreadRef(1, 1), 2, 1),))

    def test_rejects_edge_from_unknown_client_thread(self):
        with self.assertRaisesRegex(ValueError, "unknown client thread"):
            Analysis("t", (CLIENT, SERVER), (Edge(ThreadRef(1, 9), 2, 1),))

    def test_rejects_edge_with_no_messages(self):
        with self.assertRaisesRegex(ValueError, "at least one message"):
            Analysis("t", (CLIENT, SERVER), (Edge(ThreadRef(1, 1), 2, 0),))

    def test_rejects_two_processes_with_the_same_pid(self):
        with self.assertRaisesRegex(ValueError, "same pid"):
            Analysis("t", (CLIENT, CLIENT), ())

    def test_message_count_is_the_sum_over_edges(self):
        analysis = Analysis(
            "t",
            (CLIENT, SERVER),
            (Edge(ThreadRef(1, 1), 2, 3), Edge(ThreadRef(2, 1), 1, 4)),
        )

        self.assertEqual(analysis.message_count, 7)

    def test_rejects_finding_along_an_unknown_edge(self):
        from ipcmap.model import Finding, FindingKind

        with self.assertRaisesRegex(ValueError, "unknown edge"):
            Analysis(
                "t",
                (CLIENT, SERVER),
                (),
                (Finding(FindingKind.INVERSION, "s", (), ((ThreadRef(1, 1), 2),)),),
            )
