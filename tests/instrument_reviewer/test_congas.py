"""Regression for the two original external files. Set CONGA_FIXTURES to their directory."""
from collections import Counter
import math
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins/maker/skills/instrument-reviewer/scripts"))
from inspect_packet import fingerprint, pdf_pages

MM = 25.4
STEP_SHA = "88754d38cfb4d2d090c14e8d6809e2f3d3ebe743bc0a4fff9c8aab472bd46fc0"
PDF_SHA = "8096bcb0acab8830a908f39e5776580df90e5f36da0f69b09c0acb0bc5165da1"


@unittest.skipUnless(os.environ.get("CONGA_FIXTURES"), "External conga baseline not configured")
class Congas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ["CONGA_FIXTURES"])
        step = base / "three-stave-congas-and-their-jigs.step"
        pdf = base / "three-stave-congas-and-their-jigs-plans.pdf"
        if fingerprint(step)["sha256"] != STEP_SHA or fingerprint(pdf)["sha256"] != PDF_SHA:
            raise ValueError("Different revision. Re-identify geometry before using occurrence IDs.")
        import geometry
        cls.rows, cls.shapes = geometry.inventory(step)
        cls.pages = [" ".join(page.split()) for page in pdf_pages(pdf)]

    def test_readers_and_assembly(self):
        self.assertEqual(len(self.pages), 42)
        self.assertEqual(len(self.rows), 301)
        self.assertTrue(all(r["valid"] and r["solids"] for r in self.rows))
        self.assertEqual(len({r["path"][1] for r in self.rows}), 7)

    def test_stock_states(self):
        self.assertIn("Mark 80 stave blanks", self.pages[5])
        self.assertIn("Stave (make 21)", self.pages[3])
        staves = Counter(r["path"][1] for r in self.rows if r["product"] in ("Stave", "Lug stave"))
        self.assertEqual(staves, dict(quinto=24, conga=24, tumba=24, glue=20, bevel=1))
        counts = Counter(r["product"] for r in self.rows)
        self.assertEqual((counts["Straight stave blank"], counts["Bent stave blank"]), (8, 3))
        self.assertEqual((counts["Lower clamp ring"], counts["Upper clamp ring"]), (1, 1))
        self.assertEqual(counts["Foot stop"], 1)
        self.assertIn("Make two, one for each end", self.pages[15])

    def test_first_edge_reconstruction(self):
        from geometry import bounds, section
        self.assertIn("32 × 2-1/4 × 5/8 in", self.pages[3])
        self.assertIn("Leave the wedge out", self.pages[37])
        # The fence reverses end for end. Use its original foot section, whose
        # bed height is unchanged under reversal on a longitudinally level bed.
        fence = self.shapes["1.5.5"]
        foot = bounds(fence)[0] + MM
        bed = bounds(section(fence, "x", foot))[2] / MM
        plate = bounds(section(self.shapes["1.5.17"], "y", -2.6 * MM))[2] / MM
        self.assertAlmostEqual(bed, 2.967515, places=5)
        self.assertAlmostEqual(plate, 4.75, places=5)
        self.assertIn("7.5° off square", self.pages[17])
        gap = plate - bed - 2.25 * math.cos(math.radians(7.5))
        self.assertAlmostEqual(gap, -0.44827, places=4)
        # One inch inward, sample the solid plate three inches ahead of
        # the cutter. Its cross section must span the high stock corner.
        from OCP.BRepClass3d import BRepClass3d_SolidClassifier
        from OCP.TopAbs import TopAbs_IN
        from OCP.gp import gp_Pnt
        inward = bounds(section(fence, "x", foot + MM))[2] / MM
        height = inward + 2.25 * math.cos(math.radians(7.5))
        self.assertAlmostEqual(plate - height, -0.4145, places=4)
        probe = gp_Pnt(80 * MM, -2.4 * MM, (height - 0.02) * MM)
        self.assertEqual(BRepClass3d_SolidClassifier(self.shapes["1.5.17"], probe, 1e-6).State(), TopAbs_IN)
        self.assertAlmostEqual(bounds(self.shapes["1.5.16"])[5] / MM, 4.5, places=5)

    def test_hardware_and_bearing(self):
        from geometry import explore, pair
        from OCP.BRepAdaptor import BRepAdaptor_Surface
        from OCP.GeomAbs import GeomAbs_Torus
        from OCP.TopAbs import TopAbs_FACE
        from OCP.TopoDS import TopoDS
        self.assertIn("outer edge to about 1/4 in", self.pages[39])
        for group, stave, head, crown, bolt in [(1, 1, 25, 27, 46), (2, 31, 55, 57, 13), (3, 31, 55, 57, 13)]:
            with self.subTest(group=group):
                wood, hide, rim, shank = [self.shapes[f"1.{group}.{i}"] for i in (stave, head, crown, bolt)]
                faces = [BRepAdaptor_Surface(TopoDS.Face(f)) for f in explore(wood, TopAbs_FACE)]
                radii = [f.Torus().MinorRadius() / MM for f in faces if f.GetType() == GeomAbs_Torus]
                self.assertAlmostEqual(max(radii), 0.383072, places=5)
                self.assertAlmostEqual(pair(hide, rim)["gap_mm"] / MM, 0.012, places=5)
                self.assertAlmostEqual(pair(wood, shank)["common_mm3"] / MM**3, 0.00012412, places=7)

    def test_upper_clamp_sample(self):
        from geometry import pair
        overlap = pair(self.shapes["1.6.1"], self.shapes["1.6.22"])["common_mm3"]
        self.assertAlmostEqual(overlap / MM**3, 0.00253744, places=6)


if __name__ == "__main__":
    unittest.main()
