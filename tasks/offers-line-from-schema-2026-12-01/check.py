"""Run the offer validator and binding plants from the repository test suite."""
import subprocess
import sys
from pathlib import Path

subprocess.run([sys.executable, "-m", "unittest",
                "test_validate.ValidatorMutationTests.test_v70_line_offer_pairs",
                "test_check_evidence_binding.WebProofs.test_line_offer_requires_an_archived_replaying_quote"],
               cwd=Path(__file__).resolve().parents[2] / "scripts", check=True)
