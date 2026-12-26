import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[2] / "plugins/maker/skills/instrument-reviewer/scripts"
sys.path.insert(0, str(SCRIPTS))
from review import render, validate


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.doc = dict(instrument="Bar", revision="A", scope="Length", limitations="No build",
                        next_test="Check supports", maturity="L1",
                        sources={"plan": {"file": "bar.txt", "sha256": "a" * 64}},
                        findings=[dict(id="B1", title="Length", severity="major", status="open",
                                       location="Page 1", evidence="100 mm stock for 120 mm bar",
                                       impact="Short by 20 mm", action="Change stock",
                                       test="Measure finished length")])

    def test_unverified_and_reopened(self):
        old = copy.deepcopy(self.doc)
        old["findings"][0].update(status="resolved", retest="Verified 120 mm")
        self.assertIn("REOPENED", render(self.doc, old))
        self.doc["findings"].clear()
        self.assertIn("Unverified this round", render(self.doc, old))

    def test_no_silent_closure_or_promotion(self):
        self.doc["findings"][0]["status"] = "resolved"
        with self.assertRaisesRegex(ValueError, "retest"):
            validate(self.doc)
        self.doc["findings"][0]["retest"] = "Measured"
        self.doc["maturity"] = "L3"
        with self.assertRaisesRegex(ValueError, "physical_evidence"):
            validate(self.doc)

    def test_unique_ids(self):
        self.doc["findings"] *= 2
        with self.assertRaisesRegex(ValueError, "repeated"):
            validate(self.doc)

    def test_missing_input_and_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out.json"
            command = [sys.executable, str(SCRIPTS / "inspect_packet.py"), "--pdf",
                       str(Path(tmp) / "missing.pdf"), "--out", str(output)]
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)
            initial = output.read_bytes()
            self.assertIn("pdf", json.loads(initial)["errors"])
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 2)
            self.assertEqual(initial, output.read_bytes())


@unittest.skipUnless(importlib.util.find_spec("OCP"), "Install the STEP dependency")
class GeometryTests(unittest.TestCase):
    def test_gap_contact_and_overlap(self):
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
        from OCP.gp import gp_Pnt
        from geometry import pair, bounds, section

        def cube(x):
            return BRepPrimAPI_MakeBox(gp_Pnt(x, 0, 0), 10, 10, 10).Shape()

        base = cube(0)
        for x, gap, common in [(12, 2, 0), (10, 0, 0), (9, 0, 100)]:
            result = pair(base, cube(x))
            self.assertAlmostEqual(result["gap_mm"], gap)
            self.assertAlmostEqual(result["common_mm3"], common)
        self.assertIsNone(bounds(section(base, "x", 20)))
        self.assertAlmostEqual(bounds(section(base, "x", 5))[0], 5, places=5)
