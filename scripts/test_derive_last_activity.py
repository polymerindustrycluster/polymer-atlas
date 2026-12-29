#!/usr/bin/env python3
"""Test the activity street rule and replay all current site shards read-only.
Run from the repo root with python3 -m unittest scripts/test_derive_last_activity.py.
"""
import csv
import importlib.util
import shutil
import tempfile
import unittest
from unittest import mock
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("derive_last_activity", HERE / "derive_last_activity.py")
dl = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dl)


def activity_drift(data):
    """Yield stored and expected pairs, including dates that must be cleared."""
    best, _, _, files, _ = dl.derive(data)
    seen = set()
    for path in files:
        with path.open(encoding="utf-8", newline="") as f:
            before = len(seen)
            for row in csv.DictReader(f):
                sid = row["site_id"]
                if not sid or sid in seen:
                    raise ValueError(f"{path}: missing or duplicate site_id {sid!r}")
                seen.add(sid)
                hit = best.get(sid)
                expected = (hit[0].isoformat(), hit[1]) if hit else ("", "")
                stored = row["last_activity_date"], row["last_activity_source"]
                if stored != expected:
                    yield (sid, *stored, *expected)
            if len(seen) == before:
                raise ValueError(f"{path}: empty site shard")


class Derive(unittest.TestCase):
    def test_current_site_shards(self):
        self.assertEqual(list(activity_drift(dl.ROOT / "data")), [],
                         "Replay scripts/derive_last_activity.py after site street changes.")

    def test_defaults_and_explicit_replacements(self):
        data = dl.ROOT / "data"
        old = dl.derive(data, dl.INSPECTION, dl.ITA)[0]
        current = dl.derive(data)[0]
        self.assertEqual(old["SITE-001437"][0], date(2021, 12, 31))
        self.assertEqual(current["SITE-001437"][0], date(2025, 12, 31))
        self.assertEqual(current["SITE-001531"], (date(2026, 6, 2), "osha_inspection", True))
        with open(dl.SIZED / "effects.csv", newline="") as f:
            sized = {r["site_id"]: r["before_date"] for r in csv.DictReader(f)}
        self.assertEqual(len(sized), 167)
        new = set()
        for batch in (dl.NEW_PLANTS, dl.NEW_PLANTS_2, dl.NEW_PLANTS_3, dl.NEW_PLANTS_4):
            with open(batch / "supplement_ita.csv", newline="") as f:
                new |= {r["record_id"] for r in csv.DictReader(f)}  # plants added with their filing, so each has a date from the start
        self.assertEqual(current.keys() - old.keys(), {
            "SITE-000608", "SITE-001531", "SITE-001578", "SITE-001856", "SITE-001966"} | {s for s, before in sized.items() if not before} | new)
        with mock.patch.dict(dl.DEFAULTS, {k: v[:2] for k, v in dl.DEFAULTS.items()}):
            earlier = dl.derive(data)[0]
            self.assertEqual(earlier.keys() - old.keys(), {
                "SITE-000608", "SITE-001531", "SITE-001578", "SITE-001856", "SITE-001966"})
            self.assertEqual(dl.derive(data, inspection=dl.INSPECTION)[0],
                             {k: v for k, v in earlier.items() if k != "SITE-001531"})
            self.assertEqual(dl.derive(data, ita=dl.ITA)[0], {**old, "SITE-001531": earlier["SITE-001531"]})
        self.assertEqual({s for s in current if current[s] != earlier.get(s)}, set(sized) | new)

    def test_bad_default_never_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            for shard in (dl.ROOT / "data").glob("sites_*.csv"):
                shutil.copyfile(shard, Path(tmp) / shard.name)
            path = Path(tmp) / "replacement.csv"
            for kind, pair in dl.DEFAULTS.items():
                for supplement, _digest in pair[1:]:
                    with self.assertRaises(SystemExit):
                        dl.derive(dl.ROOT / "data", **{kind: supplement})
                shutil.copyfile(pair[1][0], path)
                with (self.subTest(copied=kind),
                      mock.patch("sys.argv", ["derive", "--data-dir", tmp, "--" + kind, str(path)]),
                      mock.patch.object(Path, "write_bytes") as write):
                    with self.assertRaisesRegex(SystemExit, "a supplement cannot replace"):
                        dl.main()
                    write.assert_not_called()
                for i, (source, digest) in enumerate(pair):
                    raw = source.read_bytes()
                    for bad in (None, b"", raw[:raw.rfind(b"\n", 0, -1) + 1], raw.replace(b"SITE-", b"SWAP-")):
                        path.unlink(missing_ok=True)
                        if bad is not None:
                            with path.open("wb") as f:
                                f.write(bad)
                        inputs = list(pair)
                        inputs[i] = (path, digest)
                        with (mock.patch.dict(dl.DEFAULTS, {kind: inputs}),
                              mock.patch("sys.argv", ["derive", "--data-dir", tmp]),
                              mock.patch.object(Path, "write_bytes") as write):
                            with self.assertRaises((FileNotFoundError, SystemExit)):
                                dl.main()
                            write.assert_not_called()

    def test_replacement_format_and_tie(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sites_OH.csv").write_text("site_id,street_address\nSITE-1,1 Elm St\n")
            ins, ita = root / "inspection.csv", root / "ita.csv"
            header = "record_id,street_as_printed,match_tier,witness_date_latest\n"
            ins.write_text(header + "SITE-1,1 Elm St,A,2020-12-31\n")
            ita.write_text(header + "SITE-1,1 Elm St,A,2020\n")
            self.assertEqual(dl.derive(root, ins, ita)[0]["SITE-1"], (date(2020, 12, 31), "osha_inspection", True))
            for bad in ("", header, header + "SITE-1,1 Elm St,A\n", header.replace("record_id", "match_tier"),
                        header + "SITE-1,1 Elm St,A,2020-12-31\n"):
                ita.write_text(bad)
                with self.assertRaises(SystemExit):
                    dl.derive(root, ins, ita)

    def test_only_same_street_rows_apply(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "data").mkdir()
            with open(tmp / "data/sites_OH.csv", "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["site_id", "street_address", "last_activity_date", "last_activity_source"])
                for sid, st in (("SITE-1", "10 Main St"), ("SITE-2", "20 Oak Ave"), ("SITE-3", ""), ("SITE-4", "5 Elm Rd")):
                    w.writerow([sid, st, "", ""])
            cols = ["record_id", "street_as_printed", "witness_date_latest", "match_tier"]
            ex = tmp / "ex.csv"
            with open(ex, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(cols)
                w.writerow(["SITE-1", "10 MAIN STREET", "2024-05-01", "A"])       # same street: applied
                w.writerow(["SITE-2", "99 OAK AVENUE", "2024-05-01", "A"])        # other number: rejected
                w.writerow(["SITE-3", "1 ANY ST", "2024-05-01", "A"])             # blank site street: rejected
                w.writerow(["SITE-4", "5 ELM ROAD", "2024-05-01", "B"])           # tier B: excluded
            ita = tmp / "ita.csv"
            with open(ita, "w", newline="") as f:
                csv.writer(f).writerows([cols, ["SITE-2", "20 OAK AVE", "2023", "A"]])   # ITA: year precision
            with open(tmp / "data/sites_OH.csv", "a", newline="") as f:
                csv.writer(f).writerow(["SITE-5", "2560 White Oak Circle Suite 140", "", ""])
            with open(ex, "a", newline="") as f:
                csv.writer(f).writerow(["SITE-5", "2560 White Oak Circle Suite 140", "2022-05-13", "A"])   # same suite: applied
            with open(ita, "a", newline="") as f:
                csv.writer(f).writerow(["SITE-5", "2560 White Oak Circle Suite 120", "2023", "A"])        # other suite: rejected
            best, stats, rejected, _files, _streets = dl.derive(tmp / "data", ex, ita)
            self.assertEqual(set(best), {"SITE-1", "SITE-2", "SITE-5"})
            self.assertEqual(best["SITE-5"][:2], (date(2022, 5, 13), "osha_inspection"))
            self.assertEqual(best["SITE-1"][0], date(2024, 5, 1))
            self.assertEqual(best["SITE-2"][:2], (date(2023, 12, 31), "osha_ita"))
            self.assertEqual(sorted(r[0] for r in rejected if r[1] == "inspection"), ["SITE-2", "SITE-3"])
            self.assertEqual(stats["inspection"], (2, 1, 2))


if __name__ == "__main__":
    unittest.main()
