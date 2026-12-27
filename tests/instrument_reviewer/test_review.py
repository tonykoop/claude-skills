import copy
from contextlib import redirect_stderr, redirect_stdout
import importlib.util
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

SCRIPTS = Path(__file__).resolve().parents[2] / "plugins/maker/skills/instrument-reviewer/scripts"
sys.path.insert(0, str(SCRIPTS))
import inspect_packet
from review import render, validate


class RegistrationTests(unittest.TestCase):
    def test_author_and_reviewer_status(self):
        # --strict checks the entire manifest, including skills outside the Maker root.
        repo = Path(__file__).resolve().parents[2]
        command = [sys.executable, "-B", "-S", "plugins/coding/skills/skills-meta/scripts/skills-meta.py",
                   "--root", "plugins/maker/skills", "--manifest", "manifest.yaml", "--json"]
        inventory = json.loads(subprocess.check_output(command, cwd=repo))
        for name in ("instrument-maker", "instrument-reviewer"):
            with self.subTest(skill=name):
                records = [row for row in inventory["records"] if row["name"] == name]
                self.assertEqual(len(records), 1, records)
                self.assertEqual(records[0]["status"], "ok", records[0]["issues"])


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

    def test_downgraded_blocker_on_renamed_but_unchanged_sources(self):
        self.doc["findings"][0]["severity"] = "blocker"
        after = copy.deepcopy(self.doc)
        after["sources"] = {"drawing": {"file": "renamed.txt", "sha256": "A" * 64}}
        after["findings"][0].update(status="resolved", severity="minor", retest="trust me")
        report = render(after, self.doc)
        self.assertIn("Closure without new source content", report)
        self.assertIn("original blocker criteria", report)
        self.assertNotIn("MINOR · resolved", report)

    def test_reused_retest_after_changed_sources(self):
        self.doc["findings"][0].update(status="resolved", retest="Measured 120 mm")
        after = copy.deepcopy(self.doc)
        after["sources"]["plan"]["sha256"] = "b" * 64
        after["findings"][0]["retest"] = "  measured   120 MM  "
        self.assertIn("Retest reused", render(after, self.doc))
        after["findings"][0]["retest"] = "Measured 125 mm, drawing B section 2"
        self.assertNotIn("CLOSURE NEEDS REVIEW", render(after, self.doc))

    def test_new_measurement_can_resolve_unchanged_geometry(self):
        after = copy.deepcopy(self.doc)
        after["sources"]["bench"] = {"file": "measurements.csv", "sha256": "b" * 64}
        after["findings"][0].update(status="resolved", retest="Measured 120 mm, bench row 3")
        self.assertNotIn("CLOSURE NEEDS REVIEW", render(after, self.doc))
        self.assertNotIn("CLOSURE NEEDS REVIEW", render(after, copy.deepcopy(after)))

    def test_partial_inventory_cli_without_ocp(self):
        geometry = Mock()
        rows = [dict(id=k, valid=True, solids=1, product="bar") for k in ("A", "B")]
        geometry.inventory.return_value = rows, {"A": 1, "B": 2}
        geometry.pair.side_effect = [RuntimeError("Boolean failed"), dict(gap_mm=2, common_mm3=0)]
        geometry.bounds.return_value = [0, 0, 0, 1, 1, 0]
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "partial.json"
            argv = ["inspect_packet", "--step", __file__, "--out", str(output),
                    "--pair", "A", "typo", "--pair", "A", "B", "--pair", "A", "B",
                    "--section", "A", "z", "nan", "--section", "A", "z", "0"]
            with patch.dict(sys.modules, geometry=geometry), patch.object(sys, "argv", argv):
                with redirect_stderr(StringIO()), redirect_stdout(StringIO()):
                    self.assertEqual(inspect_packet.main(), 1)
            result = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(set(result["errors"]), {"pair[1]", "pair[2]", "section[1]"})
            self.assertIn("typo", result["errors"]["pair[1]"])
            self.assertIn("Boolean failed", result["errors"]["pair[2]"])
            self.assertEqual(result["step"]["parts"], rows)
            self.assertEqual(result["step"]["pairs"][0]["gap_mm"], 2)
            self.assertEqual(result["step"]["sections"][0]["offset_mm"], 0)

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
