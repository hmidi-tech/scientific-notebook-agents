#!/usr/bin/env python3
"""Launch read-only diagnostics from an uninstalled checkout."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from scientific_notebook_agents.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(["preflight", *sys.argv[1:]]))
