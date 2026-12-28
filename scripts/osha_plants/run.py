#!/usr/bin/env python3
"""Run one of the three plant scripts for a batch: run.py tasks/<folder> check|build|pages [its own arguments].

A batch's check.py is these lines, and the batch writes no other code:

    import subprocess, sys
    from pathlib import Path
    HERE = Path(__file__).resolve().parent
    sys.exit(subprocess.run([sys.executable, "-B", HERE.parents[1] / "scripts/osha_plants/run.py", HERE, "check", *sys.argv[1:]]).returncode)
"""
import os
import subprocess
import sys
from pathlib import Path

if len(sys.argv) < 3 or sys.argv[2] not in ("check", "build", "pages") or not Path(sys.argv[1], "batch.json").is_file():
    sys.exit(__doc__)
sys.exit(subprocess.run([sys.executable, "-B", Path(__file__).with_name(sys.argv[2] + ".py"), *sys.argv[3:]], env=os.environ | {"OSHA_BATCH": str(Path(sys.argv[1]).resolve())}).returncode)
