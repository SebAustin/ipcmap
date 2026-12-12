# ipcmap

A host tool for QNX 8.0 that turns a kernel trace into a map of message passing between processes, showing where threads were blocked and why.

**Status:** in development. `ipcmap analyze` builds the Map, measures Blocked Time, and reports Inversions and Blocked Cycles from a real Trace. `ipcmap capture` is not done yet.

## Install

Needs Python 3.10 or newer. No other dependencies.

```bash
pip install git+https://github.com/SebAustin/ipcmap.git
ipcmap --version
```

## Use

Record a Trace on a QNX 8.0 target and convert it to text there:

```sh
tracelogger -w -s 4 -f /dev/shmem/t.kev
traceprinter -f /dev/shmem/t.kev > /dev/shmem/t.txt
```

Copy the text to your machine and analyse it:

```bash
ipcmap analyze t.txt
ipcmap analyze t.txt --only control_loop,logger,planner
```

This prints a summary and writes `t.report.html`, a single file you can open in any browser. `--only` limits the Map to the Edges between the programs you name. The exit status is 0 with no Findings, 1 with Findings, and 2 if the Trace cannot be read.

Three real Traces are in `tests/traces/` to try it on. They were recorded from the [Demo Workload](demo/README.md) on a QNX 8.0 target built as described in [docs/target-setup.md](docs/target-setup.md).

## Develop

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```


## Licence

Apache-2.0. This repository contains no QNX software. QNX SDP 8.0 is available free for non-commercial use through QNX Everywhere.
