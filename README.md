# ipcmap

See who is waiting on whom in a QNX 8.0 system, and why a high-priority thread missed its deadline.

`ipcmap` is a host tool for QNX 8.0. It records a kernel trace on a QNX target, then turns it into a single-page report: a map of message passing between processes, how long each client was blocked, and any priority inversion or deadlock it finds, each with a timeline you can check.

![An ipcmap report showing a priority inversion found in a trace of a QNX 8.0 target](docs/images/report-inversion.png)

I built it for the QNX Global Hackathon, in the Developer Tooling & Host Tools category.

## The problem

On QNX, processes talk by synchronous message passing: a client sends and stays blocked until the server replies. That makes timing predictable. It also means one slow or low-priority server can hold up a high-priority client. When a control loop misses a deadline, you want to know what it was waiting on and what was running in its place.

QNX can record the answer. Its instrumented kernel logs every send, receive, reply and thread state change. The result is a flat list, though, and four seconds of a small system is about 290,000 lines of it. `ipcmap` reads that list for you.

## What it finds

`ipcmap` reports two kinds of problem, both read from the trace.

An Inversion is a high-priority thread that waited on a lower-priority server thread while a thread of in-between priority ran. `ipcmap` names the three threads, counts how often it happened and gives the cause. If the trace includes the server creating its channel with `_NTO_CHF_FIXED_PRIORITY`, the flag that turns priority inheritance off, the report says so.

A Blocked Cycle is a deadlock: a ring of threads each waiting on the next. `ipcmap` names every thread in the ring, what each is waiting for, and which other threads are stuck behind it.

Each finding comes with a timeline of the threads involved, so you can check it yourself.

Every report also has the Map, which shows which thread of which process sends to which process and how many messages, and the Blocked Time of each client, split into the wait to be received and the wait for the reply.

## Try it in one minute, without QNX

The repository includes three real traces recorded on a QNX 8.0 target. You need Python 3.10 or newer and nothing else.

```bash
pip install git+https://github.com/SebAustin/ipcmap.git
git clone https://github.com/SebAustin/ipcmap.git && cd ipcmap
ipcmap analyze tests/traces/demo-inversion.txt.gz --only control_loop,logger,planner
```

```
ipcmap: demo-inversion (4.0 s recorded)
  3 processes, 2 edges, 104 messages
  Showing only edges between: control_loop, logger, planner
  Findings: 1
    [Inversion] control_loop / T2 sampler (priority 40) waited on logger / T1 receive (priority 8) while planner / T2 solve (priority 20) ran.
        Happened: 34 of 70 messages
        Time inverted: 968.4 ms in total
        Worst case: 30.6 ms
        Cause: Inheritance is off. This Trace shows logger creating its channel with _NTO_CHF_FIXED_PRIORITY, so its thread stayed at priority 8 while serving a priority 40 Client.

  Busiest edges (of 2)
                                            msgs  worst wait
    control_loop / T2 sampler -> logger       70     33.7 ms
    planner / T2 solve -> logger              34      5.3 ms

  Report: demo-inversion.report.html
```

Open `demo-inversion.report.html` in a browser. Or open the reports already generated from those traces:

| Report | What it shows |
|---|---|
| [demo-inversion.report.html](docs/examples/demo-inversion.report.html) | The Inversion, with inheritance off |
| [demo-inherit.report.html](docs/examples/demo-inherit.report.html) | The same workload with inheritance on: no findings |
| [demo-cycle.report.html](docs/examples/demo-cycle.report.html) | The Blocked Cycle |
| [demo-inversion-whole-system.report.html](docs/examples/demo-inversion-whole-system.report.html) | The same trace without `--only`: all 22 processes on the target |

## Use it on your own target

```bash
ipcmap capture root@192.168.1.50 --seconds 5
ipcmap analyze trace-20261212-071300.txt
```

`capture` connects over SSH, records with `tracelogger` in wide mode, converts the result to text with `traceprinter` on the target, copies the text back, and removes its files from the target.

| Option | What it does |
|---|---|
| `--seconds N` | How long to record. Default 5. |
| `--run 'COMMAND'` | Run a command on the target while recording. |
| `--push-traceprinter FILE` | Copy a `traceprinter` binary to the target for this capture. The default QNX image has `tracelogger` but not `traceprinter`; it ships in the SDP under `target/qnx/<arch>/usr/bin/`. |
| `-p PORT`, `-i KEY` | SSH port and private key. |
| `--no-host-key-check` | Skip host key verification, for throwaway local targets. |

`analyze` takes the trace text, plain or gzip-compressed.

| Option | What it does |
|---|---|
| `-o FILE` | Where to write the report. Default `<trace name>.report.html`. |
| `--only a,b,c` | Keep only the edges between the named programs. A real trace includes every process on the target; this cuts it down to the ones you care about. |

The exit status is 0 with no findings, 1 with at least one finding, and 2 if the trace cannot be read or the target cannot be reached. You can use `ipcmap analyze` to fail an automated test run.

## Build and run the demo on QNX 8.0

The [Demo Workload](demo/README.md) is a small robot arm controller written in C for QNX 8.0. I wrote it to cause an Inversion and a Blocked Cycle on purpose, so there is something to find.

| | |
|---|---|
| QNX version | QNX SDP 8.0. The target reports `QNX 8.0.0`, kernel 2.8.0. |
| Target | QEMU, `virt-7.2` machine, `cortex-a57`, 2 CPUs, architecture `aarch64le`, built with `mkqnximage`. |
| Toolchain | `qcc` 12.2.0 from the QNX SDP Host Tools (Linux 64-bit). |
| Host used | macOS on Apple Silicon. The toolchain runs in a `linux/amd64` container, because QNX SDP 8.0 does not support macOS or ARM hosts. |

You need your own QNX SDP 8.0 licence, free for non-commercial use through [QNX Everywhere](https://www.qnx.com/getqnx). This repository contains no QNX software.

The full steps, with every package needed, are in [docs/target-setup.md](docs/target-setup.md). In short:

```bash
tools/qnx make -C demo ARCH=aarch64le        # build the Demo Workload with qcc
tools/run-target                             # boot the QEMU target
scp -P 2222 -i target-vm/id_target demo/build/aarch64le/* demo/run_demo.sh root@127.0.0.1:/data/demo/

ipcmap capture root@127.0.0.1 -p 2222 -i target-vm/id_target --no-host-key-check \
    --seconds 4 --run 'cd /data/demo && ./run_demo.sh inversion 2' \
    --push-traceprinter ~/qnx800/target/qnx/aarch64le/usr/bin/traceprinter \
    -o inversion.txt
ipcmap analyze inversion.txt --only control_loop,logger,planner
```

`run_demo.sh` has three modes: `inversion` (inheritance off), `inherit` (inheritance on, for comparison) and `cycle`.

## How ipcmap uses QNX

`ipcmap` depends on QNX-specific interfaces throughout. This table says where each one is used:

| QNX interface | Where | What for |
|---|---|---|
| `tracelogger -w`, `traceprinter` | [`src/ipcmap/capture.py`](src/ipcmap/capture.py), `_Session.record` and `fetch_text` | Records the instrumented kernel's events on the target and converts them to text. |
| `traceprinter` text format | [`src/ipcmap/trace.py`](src/ipcmap/trace.py), `parse_trace` | Reads the lines, the clock rate from `TRACE_CYCLES_PER_SEC`, and buffer sequence numbers to detect dropped events. |
| `traceprinter` event and field names | [`src/ipcmap/events.py`](src/ipcmap/events.py), `decode` | The one place that knows how traceprinter spells the events below. An event it uses but cannot read is reported as an error (exit status 2). |
| `COMM` events `SND_MESSAGE`, `REC_MESSAGE`, `REPLY_MESSAGE`, `MSG_ERROR` | [`src/ipcmap/events.py`](src/ipcmap/events.py) decodes them; [`src/ipcmap/activity.py`](src/ipcmap/activity.py), `read_activity` | Pairs each send with its receive and reply. |
| `THREAD` events `THRUNNING`, `THREADY`, `THSEND`, `THREPLY`, `THRECEIVE`, with priority | [`src/ipcmap/events.py`](src/ipcmap/events.py) decodes them; [`src/ipcmap/activity.py`](src/ipcmap/activity.py), `read_activity` | Each thread's history of states and priorities. |
| `PROCESS` events `PROCCREATE_NAME`, `PROCCREATE`, `PROCTHREAD_NAME` | [`src/ipcmap/events.py`](src/ipcmap/events.py) decodes them; [`src/ipcmap/activity.py`](src/ipcmap/activity.py), `read_activity` | Names of processes and threads. |
| `KER_CALL` `CHANNEL_CREATE` flags, `_NTO_CHF_FIXED_PRIORITY` | [`src/ipcmap/events.py`](src/ipcmap/events.py), `ChannelCreated`; [`src/ipcmap/activity.py`](src/ipcmap/activity.py), `read_activity` | Detects a channel created with priority inheritance off. |
| Priority inheritance over message passing | [`src/ipcmap/inversion.py`](src/ipcmap/inversion.py), `find_inversions` | Finds server threads left at low priority while serving a high-priority client. |
| Send-blocked and reply-blocked states | [`src/ipcmap/cycle.py`](src/ipcmap/cycle.py), `find_rings` | Finds rings of threads waiting on each other. |
| `ChannelCreate`, `ConnectAttach`, `MsgSend`, `MsgReceive`, `MsgReply`, `ThreadCtl(_NTO_TCTL_RUNMASK)` | [`demo/`](demo/), all five programs | The Demo Workload, native QNX C built with `qcc`. |
| `mkqnximage`, `qcc`, `qnxsdp-env.sh` | [`tools/qnx`](tools/qnx), [`tools/run-target`](tools/run-target), [docs/target-setup.md](docs/target-setup.md) | Building for and booting the target. |

The traces in [`tests/traces/`](tests/traces/) were recorded on that target. Their headers show it: `TRACE_SYSNAME:: QNX`, `TRACE_SYS_RELEASE:: 8.0.0`, `TRACE_MACHINE:: QEMU_virt`.

## How I know the numbers are right

The Demo Workload measures itself on the target and prints the result. `ipcmap` never sees that output. It only reads the trace. The two agree:

| Measure, inheritance off | Printed by the target | Found by `ipcmap` in the trace |
|---|---|---|
| Messages from the sampler to the logger | 70 | 70 |
| Messages that took longer than the 5 ms deadline | 34 | 34 |
| Messages with an Inversion | not measured | 34 |
| Longest wait | 33,774 µs | 33,711 µs |

With inheritance on, the target printed 0 missed deadlines and `ipcmap` reports no findings. These checks are part of the test suite.

The two counts in the middle rows usually match but are not guaranteed to. A deadline can also be missed for another reason, such as queueing behind another client's message, and an inverted stretch shorter than 0.5 ms is ignored. In one of seven captures of this workload the target counted 35 missed deadlines and `ipcmap` found 32 inversions.

## Limits

- Timings come from an emulated target. QEMU ran in pure emulation here, so durations are not what real hardware would give. Who waited on whom, and in what order, is unaffected. Nothing here measures QNX itself.
- Inversions are detected through message passing only. A high-priority thread held up by a mutex or semaphore is not reported.
- A stretch of inversion shorter than 0.5 ms is ignored, to keep trivial preemptions out of the report.
- A thread that spent real time at more than one priority shows its lowest and highest priority on the Map. A priority held for under 1% of the thread's time is left out, and that cut-off was chosen from the three recorded traces.
- The full map of a whole system is crowded. Use `--only`.
- Analysis is after the fact. There is no live view.
- I tested it on one target configuration, the one described above. The unit tests run on Python 3.10 to 3.14 in CI.

## Develop

```bash
tools/check          # lint, format check, type check, tests, example Reports
tools/smoke-target   # end to end against the real QEMU Target
```

`tools/check` needs `ruff` and `mypy`. To run only the tests, with nothing installed:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

The tests run against the real traces. The vocabulary used in the code and the report is defined in [GLOSSARY.md](GLOSSARY.md), and what a reviewer looks for is in [CODING_STANDARDS.md](CODING_STANDARDS.md).

## Licence

Apache-2.0. See [LICENSE](LICENSE).
