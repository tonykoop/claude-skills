import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[2] / "plugins/maker/skills/engineering-analysis"
sys.path.insert(0, str(SKILL / "scripts"))
import notebook as nb


class Notebook(unittest.TestCase):
    def setUp(self):
        self.source = SKILL / "assets/wolfram/example.json"
        self.data = json.loads(self.source.read_bytes())
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "with spaces" / "study"

    def test_movable_and_no_overwrite(self):
        nb.build(self.source, self.folder)
        moved = self.folder.with_name("copy")
        shutil.copytree(self.folder, moved)
        nb.verify(moved)
        with self.assertRaisesRegex(ValueError, "new output"):
            nb.build(self.source, moved)
        (moved / "Study.wl").write_text("changed")
        with self.assertRaisesRegex(ValueError, "digest"):
            nb.verify(moved)

    def test_modified_table(self):
        nb.build(self.source, self.folder)
        (self.folder / "reference.csv").write_text("changed")
        with self.assertRaisesRegex(ValueError, "Reference"):
            nb.verify(self.folder)

    def test_head_modes_and_scaling(self):
        rows = list(nb.rows(self.data))
        self.assertEqual(len(rows), 12)
        self.assertAlmostEqual(rows[1][5], 213.95809443)
        self.assertAlmostEqual(rows[4][5], 340.90809837)
        self.assertAlmostEqual(rows[1][5] / rows[7][5], 200/160)
        self.assertLess(rows[2][5], rows[0][5])

    def test_other_models(self):
        for model, inputs, expected in [
            ("ring_mass", dict(mean_mm=300, rod_mm=8, density_kg_m3=7850), 371.88669383),
            ("rod_EI", dict(rod_mm=8, modulus_GPa=200), 40.21238597),
            ("bar_EI", dict(width_mm=45, depth_mm=20, modulus_GPa=12.17), 365.1),
            ("open_tube", dict(effective_mm=400, sound_m_s=344.2), 430.25),
            ("string_tension", dict(scale_mm=500, pitch_Hz=200, linear_g_m=1), 40)]:
            with self.subTest(model=model):
                self.assertAlmostEqual(nb.predict(model, inputs), expected)

    def test_signed_series(self):
        case = dict(id="trial", model="series", basis="synthetic", input="t_s",
                    output="p_Pa", points=[[0, -1], [0, 2]])
        self.data["cases"] = [case]
        self.assertEqual([r[-1] for r in nb.rows(self.data)], [-1, 2])
        case["points"][0][1] = float("nan")
        with self.assertRaises(ValueError):
            nb.reference(self.data)

    def test_bad_input(self):
        for change in [dict(low=160), dict(high=150), dict(vary="typo"), dict(model="unsupported"),
                       dict(id="=SUM(A1)"), dict(low=False), dict(basis=""), dict(parameters={})]:
            doc = copy.deepcopy(self.data)
            doc["cases"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                nb.reference(doc)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            nb.parse(b'{"a":1,"a":2}')

    def test_strings_stay_data(self):
        self.data["question"] = 'Get["external.wl"]'
        source = self.folder.parent.parent / "untrusted.json"
        source.write_text(json.dumps(self.data))
        nb.build(source, self.folder)
        for name in ("Study.nb", "Study.wl"):
            self.assertEqual((self.folder / name).read_bytes(), (nb.TEMPLATES / name).read_bytes())
