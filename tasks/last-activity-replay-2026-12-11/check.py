"""Replay the 2026-12-11 activity correction against the pre-pass site shards."""
import csv
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "3dc405711b7e41acd178f382180931398faab641"
sys.path.insert(0, str(ROOT / "scripts"))
from regions import PIC18
from test_derive_last_activity import activity_drift, dl


def check(data):
    ohio = data / "sites_OH.csv"
    old = subprocess.check_output(["git", "show", BASE + ":data/sites_OH.csv"], cwd=ROOT)
    files = sorted(data.glob("sites_*.csv"))
    hashes = []
    for path in [*files, dl.INSPECTION, dl.ITA]:
        raw = old if path == ohio else path.read_bytes()
        name = "data/" + path.name if path in files else path.relative_to(ROOT).as_posix()
        hashes.append(f"{hashlib.sha256(raw).hexdigest()}  {name}")
    if hashes != (HERE / "INPUTS.sha256").read_text().splitlines():
        raise SystemExit("Pre-pass shards or OSHA inputs differ from INPUTS.sha256")

    with (HERE / "DELTA.csv").open(encoding="utf-8", newline="") as f:
        header, *delta = csv.reader(f)
    if header != ["site_id", "old_date", "old_source", "new_date", "new_source"]:
        raise SystemExit("Wrong delta header")
    withdrawn = {row[0] for row in delta if not row[3]}
    if (len(delta) != 13 or sum(not row[1] for row in delta) != 10
            or withdrawn != {"SITE-001416", "SITE-001725"}):
        raise SystemExit("Expected ten gains, one refresh and both withdrawals")

    # The writer preserves each line through the comma before the derived pair.
    before = old.splitlines(keepends=True)
    after = ohio.read_bytes().splitlines(keepends=True)
    if len(before) != len(after) or before[0] != after[0]:
        raise SystemExit("Ohio row count or header changed")
    header = next(csv.reader([before[0].decode()]))
    actual, planted = [], []
    for left, right in zip(before, after):
        if left == right:
            planted.append(right)
            continue
        prefix, *was = left.decode().rstrip("\n").rsplit(",", 2)
        now, *pair = right.decode().rstrip("\n").rsplit(",", 2)
        row = dict(zip(header, next(csv.reader([right.decode()]))))
        sid = row["site_id"]
        if prefix != now or row["state"] != "OH" or row["county"] not in PIC18:
            raise SystemExit(f"{sid}: change outside PIC-18 activity columns")
        actual.append([sid, *was, *pair])
        planted.append(left if sid in withdrawn else right)
    if sorted(actual) != delta:
        raise SystemExit(f"Ohio changes disagree with DELTA.csv: {actual}")
    drift = list(activity_drift(data))
    if drift:
        raise SystemExit(f"Stored pairs disagree with derivation: {drift[:15]}")

    with tempfile.TemporaryDirectory() as tmp:
        for path in files:
            (Path(tmp) / path.name).write_bytes(b"".join(planted) if path == ohio else path.read_bytes())
        caught = sorted(activity_drift(Path(tmp)))
    if caught != [tuple(row) for row in delta if row[0] in withdrawn]:
        raise SystemExit(f"Expected just the two planted stale pairs, got {caught}")
    print(f"PASS: {len(files)} site shards replayed, {len(actual)} PIC-18 pairs changed, both stale withdrawals caught")


if __name__ == "__main__":
    check(ROOT / "data")
