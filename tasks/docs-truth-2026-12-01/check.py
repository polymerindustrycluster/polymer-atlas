#!/usr/bin/env python3
"""Check the registry against the shared raw-store manifest."""
import argparse
import csv
import re
from collections import defaultdict
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
PRIVATE_FOLDER = "sba-eidl"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", required=True, type=Path)
    parser.add_argument("--manifest", type=Path, help="Override the manifest for a local test")
    parser.add_argument("--registry", type=Path, default=ROOT / "docs/sources_registry.csv")
    args = parser.parse_args()
    raw = args.store / "raw"
    manifest = args.manifest or raw / "MANIFEST.sha256"
    print("Local check only. The shared store is unavailable to CI.")
    folders = set()
    locations = defaultdict(lambda: defaultdict(list))
    registered = set()
    try:
        # A test manifest must not turn an unreadable store into a pass.
        if args.manifest:
            with (raw / "MANIFEST.sha256").open("rb") as actual:
                if not actual.read(1):
                    raise ValueError("Shared store manifest is empty")
        for lineno, line in enumerate(manifest.read_text().splitlines(), 1):
            match = re.fullmatch(r"[0-9a-fA-F]{64} [ *](.+)", line)
            if match is None:
                raise ValueError(f"Malformed manifest entry at line {lineno}")
            path = PurePosixPath(match[1])
            if path.is_absolute() or ".." in path.parts or len(path.parts) < 2:
                raise ValueError(f"Invalid manifest path at line {lineno}")
            if path.parts[0] != PRIVATE_FOLDER:
                folders.add(path.parts[0])
        if not folders:
            raise ValueError("Manifest contains no in-scope raw folders")
        with args.registry.open(newline="") as handle:
            rows = csv.DictReader(handle, strict=True)
            required = {"source_id", "status", "raw_location"}
            if not required.issubset(rows.fieldnames or []):
                raise ValueError("Registry is missing required columns")
            seen = set()
            for row in rows:
                source, status, location = (row[key] for key in ("source_id", "status", "raw_location"))
                if not source or not status or source in seen or None in row or location is None:
                    raise ValueError(f"Invalid registry row at line {rows.line_num}")
                seen.add(source)
                paths = set()
                for entry in location.strip().split("; "):
                    if entry.startswith(str(raw) + "/"):
                        entry = "STORE/raw/" + entry.removeprefix(str(raw) + "/")
                    if entry.startswith("STORE/raw/"):
                        relative = PurePosixPath(entry.removeprefix("STORE/raw/"))
                        if not relative.parts or relative.is_absolute() or ".." in relative.parts:
                            raise ValueError(f"Invalid store location at registry line {rows.line_num}")
                        registered.add(relative.parts[0])
                        paths.add(f"STORE/raw/{relative}")
                if not paths and location.startswith(("~/", "/", "raw/", "working/", "Laptop ", "laptop ")):
                    paths.add(location.strip().rstrip("/"))
                for path in paths:
                    locations[path][status].append(source)
    except (OSError, UnicodeError, csv.Error, ValueError) as error:
        print(f"FAIL: {error}")
        return 1

    missing = folders - registered
    conflicts = [sorted(source for sources in statuses.values() for source in sources)
                 for statuses in locations.values() if len(statuses) > 1]
    for folder in sorted(missing):
        print(f"FAIL: no registry raw_location for manifest folder {folder}")
    for sources in sorted(conflicts):
        print(f"FAIL: conflicting statuses for shared raw_location: {', '.join(sources)}")
    if missing or conflicts:
        return 1
    print(f"PASS: {len(folders)} in-scope manifest folders covered and no conflicting raw locations.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
