"""Check published measurements, the explorer and the log against their sources."""
import csv
import json
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent


def records(name):
    with (ROOT / name).open() as file:
        return list(csv.DictReader(file))


class PublishedRecords(unittest.TestCase):
    def test_bindings(self):
        for name in ("bindings.csv", "bindings-repeat.csv"):
            with self.subTest(name=name):
                self.check_burst(records(name))

    def check_burst(self, rows):
        self.assertEqual(len(rows), 24)
        self.assertEqual(len({(r["node"], r["device"]) for r in rows}), 24)
        for size in (10, 125, 1250):
            burst = [r for r in rows if int(r["nodes"]) == size]
            self.assertEqual({r["pod"] for r in burst}, {f"batch-{size}-{i}" for i in range(8)})
            last = max(float(r["observed_seconds"]) for r in burst)
            self.assertIn(f"| {last:.3f} s | {8/last:.2f} |", (ROOT / "LIVE.md").read_text())

    def test_trials(self):
        expected = {(n, n*8, slot, i) for n in (10, 125, 1250)
                    for slot in ("any", "gpu-7") for i in range(1, 1501)}
        for path in ("samples.csv", "repeat.csv"):
            rows = records(path)
            self.assertEqual(len(rows), len(expected))
            self.assertEqual({(int(r["nodes"]), int(r["devices"]), r["selector"], int(r["trial"]))
                              for r in rows if int(r["elapsed_ns"]) > 0}, expected)

    def test_explorer(self):
        html = (ROOT / "explorer.html").read_text()
        data = json.loads(re.search(r"const records=(.*);", html).group(1))
        log = (ROOT / "RESULTS.md").read_text()
        self.assertEqual(sum(len(group) for group in data.values()), 110)
        for row in records("fragmentation.csv"):
            self.assertIn("| " + " | ".join(row.values()) + " |", log)
            self.assertEqual(data[row["layout"]][row["width"]],
                             [int(row[key]) for key in ("eligible_nodes", "placed_claims", "stranded_devices")])

    def test_links(self):
        for path in ROOT.glob("*.md"):
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text()):
                if not link.startswith(("https://", "#")):
                    self.assertTrue((ROOT / link.split("#")[0]).is_file(), (path.name, link))
        for path in ROOT.glob("*.svg"):
            ET.parse(path)


class RepeatedBursts(unittest.TestCase):
    def test_repeated_bursts(self):
        from statistics import median
        data = records("bursts.csv")
        self.assertEqual(len(data), 9)
        for i, row in enumerate(data):
            size = (10, 125, 1250)[i // 3]
            self.assertEqual([int(row[k]) for k in ("nodes", "devices", "trial", "prior_claims", "bound")],
                             [size, 8*size, i % 3 + 1, 16*i, 16])
            self.assertGreaterEqual(int(row["successful_attempts"]), 16)
            self.assertGreater(float(row["mean_attempt_ms"]), 0)
            # Both the duration and rate are rounded in the job summary.
            self.assertAlmostEqual(16 / float(row["observed_bindings_per_second"]),
                                   float(row["observed_seconds"]), delta=0.0006)
        for i in range(0, 9, 3):
            rows = data[i:i+3]
            elapsed = [float(r["observed_seconds"]) for r in rows]
            summary = f'| {rows[0]["nodes"]} | 48 | {median(elapsed):.3f} | {min(elapsed):.3f}–{max(elapsed):.3f} |'
            self.assertIn(summary, (ROOT / "LIVE.md").read_text())
