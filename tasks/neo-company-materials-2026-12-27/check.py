#!/usr/bin/env python3
"""Replay verifier for tasks/neo-company-materials-2026-12-27/ (delegates to scripts/packet_integrator.py)."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

if __name__ == '__main__':
    cmd = [sys.executable, str(ROOT / 'scripts' / 'packet_integrator.py'), 'verify',
           '--task-dir', str(HERE), *sys.argv[1:]]
    raise SystemExit(subprocess.call(cmd))
