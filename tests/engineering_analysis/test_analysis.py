import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[2] / "plugins/maker/skills/engineering-analysis"
sys.path.insert(0, str(SKILL / "scripts"))
from evidence import audit
from compare import study, flute


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "case"
        shutil.copytree(SKILL / "assets/example", self.root)
        self.path = self.root / "manifest.json"
        self.doc = json.loads(self.path.read_text(encoding="utf8"))
        self.a = self.doc["analyses"][0]

    def check(self):
        self.path.write_text(json.dumps(self.doc), encoding="utf8")
        return audit(self.root)["claims"][0]

    def test_ceiling(self):
        self.a["credibility"]["overall"] = "E5"
        self.assertEqual(self.check()["packet_ceiling"], "E2")
        self.a["acceptance"][0]["set_before_solving"] = False
        self.assertEqual(self.check()["outcome"], "exploratory (met)")

    def test_invalid_inputs(self):
        for obj, field, value in [(self.a, "geometry_sha256", "b"*64),
                                  (self.a, "materials", ["unknown"]),
                                  (self.a["credibility"], "verification", True),
                                  (self.a["results"][0], "value", float("inf")),
                                  (self.a["acceptance"][0], "unit", "kg"),
                                  (self.a["acceptance"][0], "limit", 100),
                                  (self.doc["files"][0], "path", "../dimensions.csv")]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                old, obj[field] = obj[field], value
                self.check()
            obj[field] = old

    def test_hash(self):
        (self.root / "results.csv").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.check()

    def test_deck_must_match_result_mesh(self):
        shutil.copyfile(self.root / "dimensions.csv", self.root / "case.inp")
        self.doc["files"].append(dict(self.doc["files"][0], path="case.inp", role="solver input"))
        self.a["mesh"] = dict(id="medium", input_file="case.inp")
        self.a["solver"]["access"] = "open_source"
        self.a["boundary_conditions"] = [{"name": "support"}]
        self.a["credibility"]["overall"] = "E3"
        for mesh, ceiling in (("fine", "E2"), ("medium", "E3")):
            self.a["results"][0]["mesh_id"] = mesh
            self.assertEqual(self.check()["packet_ceiling"], ceiling)
        self.a["results"][0]["singular"] = "false"
        with self.assertRaises(ValueError):
            self.check()

    def test_ring_only(self):
        data = json.loads((SKILL / "assets/study.json").read_text(encoding="utf8"))
        v = {(n, k): float(x) for _, n, k, x, _ in study({"ring": data["ring"]})}
        self.assertAlmostEqual(v["Aluminum", "equal_EI_rod_mm"], 10.44, delta=0.01)
        self.assertAlmostEqual(v["Aluminum", "equal_EI_mass_g"], 218, delta=1)

    def test_singular(self):
        self.a["results"][0]["singular"] = True
        with self.assertRaisesRegex(ValueError, "undetermined"):
            self.check()
        self.a["acceptance"][0]["outcome"] = "undetermined"
        self.assertIn("singular", self.check()["outcome"])

    def test_intervals_and_duplicates(self):
        self.a["results"][0].update(value=None, low=170, high=210)
        self.a["acceptance"][0]["outcome"] = "undetermined"
        self.assertEqual(self.check()["outcome"], "undetermined")
        self.a["results"] *= 2
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.check()

    def test_study(self):
        data = json.loads((SKILL / "assets/study.json").read_text(encoding="utf8"))
        v = {(n, k): float(x) for _, n, k, x, _ in study(data)}
        self.assertAlmostEqual(v["Douglas-fir", "mass_g"], 183.6)
        self.assertAlmostEqual(v["Steel", "tension_N"]/v["Nylon", "tension_N"], 7850/1150, places=5)
        self.assertAlmostEqual(v["Steel", "EI_Nm2"]/v["Aluminum", "EI_Nm2"], 200/69, places=5)
        data["bar"]["width_mm"] = -1
        with self.assertRaises(ValueError):
            list(study(data))

    def test_flute(self):
        row = dict(instrument_id="a", fundamental_hz=500, end_correction_total_in=1,
                   sounding_length_embouchure_to_foot_fired_in=12)
        result, = flute([row], 330.2)
        self.assertEqual(result[3], 0)
        self.assertLess(result[4], 0)
