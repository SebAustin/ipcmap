"""Real Traces of the Demo Workload, recorded on a QNX 8.0 Target.

Each was captured while run_demo.sh ran in one mode. The numbers the
programs printed during that run are recorded here, so tests can check
the analysis against something the Target itself reported.
"""

import functools
from pathlib import Path

from ipcmap.analyze import analyze
from ipcmap.model import Analysis
from ipcmap.trace import Trace, read_trace

TRACES = Path(__file__).parent / "traces"
INVERSION = TRACES / "demo-inversion.txt.gz"
INHERIT = TRACES / "demo-inherit.txt.gz"
CYCLE = TRACES / "demo-cycle.txt.gz"

# "control_loop: N cycles", printed by the Target during each capture.
INVERSION_CYCLES = 70
INHERIT_CYCLES = 134
CYCLE_CYCLES = 178
# "N missed the 5000 us deadline, worst W us", from the same output.
DEADLINE_US = 5000
INVERSION_MISSES = 34
INVERSION_WORST_US = 33774
INHERIT_WORST_US = 2408
# run_demo.sh closes the ring on the tenth gripper request.
GRIP_REQUESTS = 10

DEMO_PROCESSES = ("control_loop", "logger", "planner", "gripper_srv", "safety_srv")


@functools.lru_cache(maxsize=None)
def trace(path: Path) -> Trace:
    return read_trace(path)


@functools.lru_cache(maxsize=None)
def analysis(path: Path, only: tuple[str, ...] = ()) -> Analysis:
    return analyze(trace(path), only=only)


def edge_count(result: Analysis, client: str, thread: str, server: str) -> int:
    """Messages on the Edge from a named Client thread to a named Server."""
    total = 0
    for edge in result.edges:
        process = result.process(edge.client.pid)
        if (
            process.name == client
            and result.thread(edge.client).name == thread
            and result.process(edge.server_pid).name == server
        ):
            total += edge.message_count
    return total
