"""Hand-built models used by the tests and by render_sample.py.

These are not Traces. They exist so the Report can be built and checked
before a real Trace is available.
"""

from ipcmap.model import (
    Analysis,
    Edge,
    Finding,
    FindingKind,
    Process,
    Thread,
    ThreadRef,
)

CONTROL = 4102
LOGGER = 4103
PLANNER = 4104
GRIPPER = 4105
SAFETY = 4106

PROCESSES = (
    Process(CONTROL, "control_loop", (Thread(1, "main", 10), Thread(2, "sampler", 40))),
    Process(LOGGER, "logger", (Thread(1, "receive", 8),)),
    Process(PLANNER, "planner", (Thread(1, "main", 10), Thread(2, "solve", 20))),
    Process(GRIPPER, "gripper_srv", (Thread(1, "receive", 15),)),
    Process(SAFETY, "safety_srv", (Thread(1, "receive", 15),)),
)

EDGES = (
    Edge(ThreadRef(CONTROL, 2), LOGGER, 412),
    Edge(ThreadRef(CONTROL, 1), GRIPPER, 38),
    Edge(ThreadRef(PLANNER, 2), LOGGER, 9),
    Edge(ThreadRef(GRIPPER, 1), SAFETY, 37),
    Edge(ThreadRef(SAFETY, 1), GRIPPER, 1),
)

FINDINGS = (
    Finding(
        FindingKind.INVERSION,
        "control_loop thread 2 (priority 40) was blocked on logger thread 1 "
        "(priority 8) while planner thread 2 (priority 20) ran.",
        (ThreadRef(CONTROL, 2), ThreadRef(LOGGER, 1), ThreadRef(PLANNER, 2)),
        (EDGES[0].key,),
    ),
    Finding(
        FindingKind.BLOCKED_CYCLE,
        "gripper_srv thread 1 and safety_srv thread 1 are each blocked on the other.",
        (ThreadRef(GRIPPER, 1), ThreadRef(SAFETY, 1)),
        (EDGES[3].key, EDGES[4].key),
    ),
)


def with_findings() -> Analysis:
    return Analysis(
        trace_name="sample-hand-built",
        processes=PROCESSES,
        edges=EDGES,
        findings=FINDINGS,
        duration_seconds=5.0,
    )


def without_findings() -> Analysis:
    return Analysis(
        trace_name="sample-hand-built",
        processes=PROCESSES[:3],
        edges=(EDGES[0], EDGES[2]),
        duration_seconds=5.0,
    )
