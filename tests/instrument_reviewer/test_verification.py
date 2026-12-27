"""Synthetic controls. No private drawings, paths or production limits."""

import hashlib
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "plugins/maker/skills/instrument-reviewer/scripts"
)
sys.path.insert(0, str(SCRIPTS))
import checks  # noqa: E402
import evidence  # noqa: E402
from compare_step import compare  # noqa: E402
import review  # noqa: E402


class Shop(unittest.TestCase):
    def test_stock_with_kerf_and_holding_waste(self):
        self.assertEqual(checks.stock(100, [45, 45], 3, 2, 5)["margin_mm"], -1)
        self.assertFalse(checks.stock(102, [45, 45], 3, 2, 5)["shortfall"])

    def test_curved_stave_corner(self):
        self.assertLess(checks.segment(12, 110, 100, 98, 112)["inner_corner_mm"], 0)
        self.assertFalse(checks.segment(12, 110, 100, 95, 112)["shortfall"])

    def test_seating_access_and_bottoming(self):
        self.assertFalse(checks.bore(5, 4, 0)["shortfall"])
        self.assertTrue(checks.bore(5, 4, 1)["shortfall"])
        self.assertTrue(checks.fastener(30, 12, 10, 16)["shortfall"])
        self.assertTrue(checks.fastener(20, 12, 10)["shortfall"])
        self.assertFalse(checks.fastener(25, 12, 10, 16)["shortfall"])
        self.assertTrue(checks.travel(60, 48)["shortfall"])

    def test_load_across_gap_and_reversed_pull(self):
        f = dict(N=[0, -10, 0], at_mm=[110, 0, 0], gap_mm=0.1, expected=[0, 1, 0])
        out = checks.loads([f], [10, 0, 0])
        self.assertEqual(out["moment_Nm"], [0, 0, -1])
        self.assertEqual(len(out["flags"]), 2)
        f.update(gap_mm=0, expected=[0, -1, 0])
        balanced = checks.loads([f, dict(N=[0, 10, 0], at_mm=f["at_mm"])], [0, 0, 0])
        self.assertEqual(
            balanced, dict(moment_Nm=[0] * 3, resultant_N=[0] * 3, flags=[])
        )

    def test_acoustics(self):
        self.assertEqual(checks.string(0.5, 200, 0.001)["tension_N"], 40)
        self.assertEqual(checks.column(0.5, 340, "closed-open")["frequency_hz"], 170)
        self.assertEqual(checks.column(0.5, 340, "open-open")["frequency_hz"], 340)
        self.assertAlmostEqual(
            checks.membrane(0.2, 100, 0.25)["frequency_hz"], 38.274, places=2
        )
        for mode in ("free-free", "cantilever"):

            def f(length):
                return checks.beam(length, 0.01, 12e9, 700, mode)["frequency_hz"]

            self.assertAlmostEqual(f(0.15) / f(0.3), 4)

    def test_invalid(self):
        for x in (-1, True, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                checks.string(x, 220, 0.001)
        with self.assertRaises(ValueError):
            checks.run(
                [
                    dict(
                        id="x",
                        kind="travel",
                        inputs=dict(required_mm=2, available_mm=1),
                    )
                ]
                * 2
            )


class Files(unittest.TestCase):
    def test_step_delta(self):
        a = b"ISO-10303-21;\nFILE_NAME('x','2026-10-12T08:00:00',());\n#1=NEXT_ASSEMBLY_USAGE_OCCURRENCE('1','foo','',#2,#3,$);\nEND-ISO-10303-21;\n"
        b = a.replace(b"foo", b"new").replace(b"08:", b"09:")
        self.assertEqual(compare(a, a)["status"], "identical")
        self.assertEqual(compare(a, b)["status"], "metadata_only")
        for c in [b.replace(b"#2", b"#5"), b.replace(b"END-", b"#5=X();\nEND-")]:
            self.assertEqual(compare(a, c)["status"], "inspect_changes")

    def test_manifest_mutation_and_escape(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            r = p / "packet"
            r.mkdir()
            f = r / "a file"
            f.write_bytes(b"1")
            m = r / "files.sha256"
            h = hashlib.sha256(b"1").hexdigest()
            m.write_text(h + "  a file\n")
            self.assertEqual(evidence.manifest(r, m), 1)
            f.write_bytes(b"2")
            with self.assertRaises(ValueError):
                evidence.manifest(r, m)
            (p / "outside").write_bytes(b"1")
            (r / "link").symlink_to(p / "outside")
            for path in ["link", "../outside", str(p / "outside")]:
                with self.assertRaises(ValueError):
                    evidence.local(r, path)

    def test_coverage(self):
        row = dict(item="jig", depth="not checked", detail="Missing part")
        c = dict(expected=["jig"], rows=[row])
        self.assertIn("Missing part", evidence.coverage(dict(coverage=c)))
        for rows in [[], [row, row], [dict(row, depth="pass")]]:
            with self.assertRaises(ValueError):
                evidence.coverage(dict(coverage=dict(c, rows=rows)))

    def test_new_id_cannot_arrive_closed(self):
        a = dict(
            instrument="test",
            revision="A",
            scope="one",
            limitations="none",
            next_test="check",
            maturity="L1",
            sources=dict(p=dict(file="drawing", sha256="a" * 64)),
            findings=[],
        )
        f = dict(
            id="X",
            severity="major",
            status="resolved",
            title="T",
            location="P",
            evidence="E",
            impact="I",
            test="original criterion",
            action="adjust",
            retest_source="p",
            retest="checked",
            source_ids=["p"],
            basis="measured",
        )
        b = dict(
            a,
            revision="B",
            sources=dict(p=dict(file="new", sha256="b" * 64)),
            findings=[f],
        )
        self.assertTrue(review.report(b, [a])[1])
        self.assertIn("original criterion", review.author_handoff(b, [a]))
        f.update(source_ids=["ghost"])
        with self.assertRaises(ValueError):
            review.validate(b)


@unittest.skipUnless(importlib.util.find_spec("OCP"), "Needs Open CASCADE")
class Geometry(unittest.TestCase):
    def test_flip_stock_contact_and_tool_travel(self):
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
        from operations import place, measure
        from geometry import bounds

        a = BRepPrimAPI_MakeBox(10, 4, 3).Shape()
        b = place(
            a, dict(axis=[0, 0, 1], pivot_mm=[1, 1, 0], degrees=90, move_mm=[5, 0, 0])
        )
        for x, y in zip(bounds(b), [3, 0, 0, 7, 10, 3]):
            self.assertAlmostEqual(x, y, places=5)
        self.assertAlmostEqual(measure(a, a, "stock")["missing_mm3"], 0)
        for x in [11, 10, 9]:
            b = place(a, dict(move_mm=[x, 0, 0]))
            self.assertEqual(measure(a, b, "contact")["flag"], x != 10)
            self.assertEqual(measure(a, b, "clearance", 0.5)["flag"], x <= 10)
        self.assertAlmostEqual(
            measure(a, place(a, dict(move_mm=[1, 0, 0])), "stock")["missing_mm3"], 12
        )


class VerifiedCLI(unittest.TestCase):
    def test_rehash_and_author(self):
        import json
        import subprocess

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "proof").write_bytes(b"1")
            f = dict(
                id="F1",
                title="Stock",
                severity="major",
                status="open",
                location="fixture",
                impact="rework",
                action="increase",
                test="fit blank",
                evidence="2 mm short",
            )
            doc = dict(
                instrument="demo",
                revision="A",
                scope="stock",
                limitations="desk",
                next_test="check",
                maturity="L1",
                findings=[f],
                sources=dict(
                    input=dict(file="proof", sha256=hashlib.sha256(b"1").hexdigest())
                ),
            )

            def run():
                (p / "ledger").write_text(json.dumps(doc))
                return subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        SCRIPTS / "review.py",
                        "ledger",
                        "--verified",
                        "--root",
                        ".",
                        "--author-out",
                        "author",
                        "--out",
                        "report",
                    ],
                    cwd=p,
                    capture_output=True,
                )

            self.assertEqual(run().returncode, 2)
            f.update(basis="calculated", source_ids=["input"])
            (p / "proof").write_bytes(b"2")
            self.assertEqual(run().returncode, 2)
            self.assertFalse((p / "report").exists())
            (p / "proof").write_bytes(b"1")
            self.assertEqual(run().returncode, 0)
            self.assertIn("2 mm short", (p / "author").read_text(encoding="utf8"))
            self.assertEqual(run().returncode, 2)
