#!/usr/bin/env python3
"""Run the current typed fixture from the original First Impression test path."""

# XANA: 12-07-2026 Share the current First Impression loader fixture (ChatGPT)
import os
from pathlib import Path
import subprocess
import sys

fixture = Path(__file__).resolve().parents[1] / "first-impression-typed" / "check.py"
command = [sys.executable, str(fixture)]
if "FIRST_SOURCE" in os.environ:
    command += ["--source", os.environ["FIRST_SOURCE"]]
command += sys.argv[1:]
raise SystemExit(subprocess.call(command))
# XANA: 12-07-2026 Share the current First Impression loader fixture (ChatGPT)
