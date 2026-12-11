# ipcmap

A host tool for QNX 8.0 that turns a kernel trace into a map of message passing between processes, showing where threads were blocked and why.

**Status:** early development. The commands exist but do not do anything yet.

## Install

Needs Python 3.10 or newer. No other dependencies.

```bash
pip install git+https://github.com/SebAustin/ipcmap.git
ipcmap --version
```

## Develop

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

To see the Report built from a hand-written sample (not a real trace):

```bash
PYTHONPATH=src python3 tests/render_sample.py out
```

## Licence

Apache-2.0. This repository contains no QNX software. QNX SDP 8.0 is available free for non-commercial use through QNX Everywhere.
