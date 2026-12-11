"""Lets the tool run as `python -m ipcmap`."""

import sys

from ipcmap.cli import main

if __name__ == "__main__":
    sys.exit(main())
