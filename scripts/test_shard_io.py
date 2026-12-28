#!/usr/bin/env python3
"""append_sorted writes atomically: a write cut short must leave the original shard byte-identical."""
import os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import shard_io

ORIGINAL = b"evidence_id,note\nEVD-000001,a\nEVD-000002,b\n"


class AppendSortedAtomic(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "evidence_x.csv"; self.path.write_bytes(ORIGINAL)

    def test_append_works(self):
        shard_io.append_sorted(self.path, [{"evidence_id": "EVD-000003", "note": "c"}], "evidence_id")
        self.assertEqual(self.path.read_bytes(), ORIGINAL + b"EVD-000003,c\n")
        self.assertEqual(os.listdir(self.tmp.name), ["evidence_x.csv"])

    def test_higher_numbers_leave_every_held_line_alone(self):
        for held in (b'evidence_id,note\nEVD-000005,"a"\nEVD-000002,b\n', b'evidence_id,note\nEVD-000005,"a"\nEVD-000002,b'):  # out of order, quoted without need, no last newline
            self.path.write_bytes(held)
            shard_io.append_sorted(self.path, [{"evidence_id": "EVD-000007", "note": "d"}, {"evidence_id": "EVD-000006", "note": "c"}], "evidence_id")
            self.assertEqual(self.path.read_bytes(), held.rstrip(b"\n") + b"\nEVD-000006,c\nEVD-000007,d\n")

    def test_a_lower_number_is_sorted_in(self):
        self.path.write_bytes(b"evidence_id,note\nEVD-000001,a\nEVD-000003,c\n")
        shard_io.append_sorted(self.path, [{"evidence_id": "EVD-000002", "note": "b"}, {"evidence_id": "EVD-000004", "note": "d"}], "evidence_id")
        self.assertEqual(self.path.read_bytes(), b"evidence_id,note\nEVD-000001,a\nEVD-000002,b\nEVD-000003,c\nEVD-000004,d\n")

    def test_write_cut_short_leaves_original_intact(self):
        def cut(fd): raise OSError("simulated short write")
        with patch.object(shard_io.os, "fsync", side_effect=cut):
            with self.assertRaises(OSError):
                shard_io.append_sorted(self.path, [{"evidence_id": "EVD-000003", "note": "c"}], "evidence_id")
        self.assertEqual(self.path.read_bytes(), ORIGINAL)
        self.assertEqual(os.listdir(self.tmp.name), ["evidence_x.csv"], "temp file must be cleaned up")

    def test_truncating_write_leaves_original_intact(self):
        real_open = open
        def short_open(f, mode="r", *a, **k):
            fh = real_open(f, mode, *a, **k)
            if str(f).endswith(".tmp"):
                w = fh.write
                def short(data): w(data[: len(data) // 2]); raise OSError("short write")
                fh.write = short
            return fh
        with patch("builtins.open", short_open):
            with self.assertRaises(OSError):
                shard_io.append_sorted(self.path, [{"evidence_id": "EVD-000003", "note": "c"}], "evidence_id")
        self.assertEqual(self.path.read_bytes(), ORIGINAL)


if __name__ == "__main__":
    unittest.main()
