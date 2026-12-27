import copy
from contextlib import redirect_stderr
import io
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
        self.child = self.folder.with_name("revision B")

    def test_save_as_and_verify_lineage(self):
        nb.build(self.source, self.folder)
        saved = self.folder.with_name("edited copy.nb")
        saved.write_bytes((self.folder / "Study.nb").read_bytes() + b"\r\n(* edited *)\r\n")
        nb.revise(self.folder, self.child, "B", notebook=saved)
        nb.verify(self.child, parent=self.folder)
        self.assertEqual((self.child / "Study.nb").read_bytes(), saved.read_bytes())
        self.assertEqual(nb.parse((self.child / "inputs.json").read_bytes())["revision"], "B")
        # Another study with the same revision label is not the parent.
        other = self.folder.with_name("other")
        source = other.with_suffix(".json")
        source.write_text(json.dumps(dict(self.data, title="Different study")))
        nb.build(source, other)
        with self.assertRaisesRegex(ValueError, "Parent"):
            nb.verify(self.child, parent=other)
        (self.child / "Study.nb").write_bytes(b"edited again")
        with self.assertRaisesRegex(ValueError, "digest"):
            nb.verify(self.child)

    def test_recover_in_place_save_without_rewriting_original_record(self):
        nb.build(self.source, self.folder)
        original = (self.folder / "Study.nb").read_bytes()
        record = (self.folder / "study-files.json").read_bytes()
        saved = original.replace(b"Workshop", b"Edited")
        (self.folder / "Study.nb").write_bytes(saved)
        warnings = io.StringIO()
        with redirect_stderr(warnings):
            nb.revise(self.folder, self.child, "B")
        self.assertIn("source still fails check", warnings.getvalue())
        nb.verify(self.child)
        self.assertEqual((self.child / "Study.nb").read_bytes(), saved)
        self.assertEqual((self.folder / "Study.nb").read_bytes(), saved)
        self.assertEqual((self.folder / "study-files.json").read_bytes(), record)
        with self.assertRaisesRegex(ValueError, "digest"):
            nb.verify(self.folder)
        (self.folder / "Study.nb").write_bytes(original)
        nb.verify(self.child, parent=self.folder)

    def test_revision_with_new_inputs_recalculates(self):
        nb.build(self.source, self.folder)
        inputs = self.folder.with_name("edited.json")
        self.data["cases"][0]["parameters"]["diameter_mm"] = 162
        inputs.write_text(json.dumps(self.data))
        nb.revise(self.folder, self.child, "B", inputs=inputs)
        nb.verify(self.child, self.folder)
        result = (self.child / "reference.csv").read_bytes()
        self.assertNotEqual(result, (self.folder / "reference.csv").read_bytes())
        self.assertEqual(result, nb.reference(self.data))

    def test_no_silent_rebaseline(self):
        nb.build(self.source, self.folder)
        for name in ("Study.wl", "inputs.json", "reference.csv"):
            path = self.folder / name
            old = path.read_bytes()
            path.write_bytes(old + b"\n")
            with self.subTest(name=name), self.assertRaises(ValueError):
                nb.revise(self.folder, self.child, "B")
            self.assertFalse(self.child.exists())
            path.write_bytes(old)
        (self.folder / "Study.nb").write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "Empty"):
            nb.revise(self.folder, self.child, "B")
        self.assertFalse(self.child.exists())

    def test_revision_requires_distinct_id_and_folder(self):
        nb.build(self.source, self.folder)
        for revision in (" ", self.data["revision"], self.data["revision"] + " "):
            with self.assertRaisesRegex(ValueError, "revision"):
                nb.revise(self.folder, self.child, revision)
        for out in (self.folder, self.folder / "nested", self.folder.parent):
            with self.assertRaisesRegex(ValueError, "new output"):
                nb.revise(self.folder, out, "B")
        nb.verify(self.folder)

    def test_single_observation_table_only(self):
        self.data["cases"] = [dict(id="stress", model="series", basis="synthetic",
                                   input="load_N", output="stress_MPa", points=[[100, 4.5]])]
        source = self.folder.with_name("audit.json")
        source.parent.mkdir()
        source.write_text(json.dumps(self.data))
        with self.assertRaisesRegex(ValueError, "table-only"):
            nb.build(source, self.folder)
        nb.build(source, self.folder, table_only=True)
        nb.verify(self.folder)
        self.assertEqual({p.name for p in self.folder.iterdir()},
                         {"inputs.json", "reference.csv", "study-files.json", ".gitattributes"})
        self.assertEqual(len((self.folder / "reference.csv").read_text().splitlines()), 2)
        (self.folder / "Study.nb").write_bytes(b"stale")
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            nb.verify(self.folder)

    def test_table_checks_and_missing_notebook(self):
        nb.build(self.source, self.folder, table_only=True)
        (self.folder / "reference.csv").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Reference"):
            nb.verify(self.folder)
        nb.build(self.source, self.child)
        (self.child / "Study.nb").unlink()
        with self.assertRaisesRegex(ValueError, "Study.nb"):
            nb.verify(self.child)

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
