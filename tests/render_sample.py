"""Writes Reports from the hand-built sample models, for checking by eye.

Usage: PYTHONPATH=src python3 tests/render_sample.py <output-directory>
"""

import sys
from pathlib import Path

from ipcmap.report import write_report

import sample_model


def main() -> int:
    if len(sys.argv) != 2:
        sys.stderr.write(__doc__)
        return 2
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    write_report(sample_model.with_findings(), out / "with-findings.html")
    write_report(sample_model.without_findings(), out / "without-findings.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
