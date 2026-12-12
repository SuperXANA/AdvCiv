#!/usr/bin/env python3
from pathlib import Path
import runpy

driver = Path(__file__).resolve().parents[1] / 'summon-weights' / 'check.py'
runpy.run_path(str(driver))['run'](Path(__file__).with_suffix('.cpp'))
