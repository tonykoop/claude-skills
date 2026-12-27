"""Pinned regression targets. Look up products afresh on every import."""
import math
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins/maker/skills/instrument-reviewer/scripts"))
from inspect_packet import fingerprint
from interfaces import screen
from test_congas import STEP_SHA, MM

REVISED = "06ea60f355c4e665d711d238a5a35c2012f4e3e0cf14f8aed97544b61e5d6a9b"


@unittest.skipUnless(os.getenv("CONGA_FIXTURES") and os.getenv("CONGA_REVISED"), "Set both revision paths")
class Revisions(unittest.TestCase):
    def test_compare(self):
        from geometry import inventory, bounds, section, pair
        original = Path(os.environ["CONGA_FIXTURES"]) / "three-stave-congas-and-their-jigs.step"
        revised = Path(os.environ["CONGA_REVISED"])
        for path, sha, count, rings, gap, candidates, overlap in [
                (original, STEP_SHA, 301, 2, -0.4483, 120, 0.0001241),
                (revised, REVISED, 468, 6, 0.1767, 168, 0)]:
            with self.subTest(file=path.name):
                self.assertEqual(fingerprint(path)["sha256"], sha)
                rows, shapes = inventory(path)
                self.assertEqual(len(rows), count)
                self.assertFalse([r["id"] for r in rows if not r["valid"]])
                self.assertEqual(sum("clamp ring" in r["product"].lower() for r in rows), rings)

                def unique(product):
                    row, = [r for r in rows if r["product"] == product]
                    return shapes[row["id"]]

                carriage, fence = unique("Router carriage"), unique("Curved fence")
                bottom = min(bounds(section(carriage, "y", bounds(carriage)[1] + t * MM))[2]
                             for t in (1.5, 2, 3))
                bed = max(bounds(section(fence, "x", x))[2]
                          for x in (bounds(fence)[0] + MM, bounds(fence)[3] - MM))
                margin = (bottom - bed) / MM - 2.25 * math.cos(math.radians(7.5))
                self.assertAlmostEqual(margin, gap, delta=0.0001)
                rules = [dict(group=d, left=["Shell bolt"], right=["Stave", "Lug stave"],
                              margin_mm=1, intent="clearance") for d in ("quinto", "conga", "tumba")]
                errors = {}
                checks = screen(rows, shapes, rules, pair, errors)
                self.assertFalse(errors, errors)
                self.assertEqual([c["right"] for c in checks], [24]*3)
                self.assertEqual(sum(len(c["measurements"]) for c in checks), candidates)
                for c in checks:
                    worst = max(m["common_mm3"] for m in c["measurements"]) / MM**3
                    self.assertAlmostEqual(worst, overlap, delta=0.0000001)
