#!/usr/bin/env python3
"""Check batch 4 with the shared plant scripts: python3 -B check.py --base <commit> --store DIR --pages DIR ..."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.exit(subprocess.run([sys.executable, "-B", HERE.parents[1] / "scripts/osha_plants/run.py", HERE, "check", *sys.argv[1:]]).returncode)
