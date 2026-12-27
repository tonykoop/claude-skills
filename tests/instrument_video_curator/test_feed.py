from datetime import date
from pathlib import Path
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[2] / "plugins/maker/skills/instrument-video-curator"
sys.path.insert(0, str(SKILL / "scripts"))
import feed

TODAY = date(2026, 12, 26)
CAT = [dict(slug="drum", name="Drum"), dict(slug="flute", name="Flute")]
TERMS = {"drum": "skin & hoop", "flute": "carve edge"}
ROW = dict(slug="drum", status="listing", url="https://youtu.be/abcdefghijk?si=a",
           checked="2026-12-25", creator="A <maker>", title="Fit [a] hoop",
           step="Head", question="Where is the reference?")


class TestFeed(unittest.TestCase):
    def test_surfaces(self):
        self.assertEqual(set(feed.searches("shell")), {"YouTube", "Shorts", "Reels"})
        self.assertIn("skin+%26+hoop", feed.searches(TERMS["drum"])["Reels"])
        self.assertEqual(feed.canonical("https://www.instagram.com/reel/abc-7_/?igsh=foo")[2],
                         "https://www.instagram.com/reel/abc-7_/")
        self.assertEqual(feed.canonical("https://www.youtube.com/shorts/abcdefghijk")[0], "Shorts")

    def test_reject_ambiguous_links(self):
        for url in ["http://youtu.be/abcdefghijk", "https://youtube.com.attacker.org/watch?v=abcdefghijk",
                    "https://youtube.com/watch?v=abcdefghijk&v=abcdefghijk",
                    "javascript:fake()", "https://www.instagram.com/user/"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                feed.canonical(url)

    def test_cross_format_duplicate(self):
        short = dict(ROW, url="https://youtube.com/shorts/abcdefghijk")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            feed.collect(CAT, TERMS, [ROW, short], TODAY)

    def test_review_states(self):
        for state in ["candidate", "hold", "listing"]:
            result = feed.collect(CAT, TERMS, [dict(ROW, status=state)], TODAY)
            self.assertFalse(result["drum"]["clips"])
        with self.assertRaisesRegex(ValueError, "segment"):
            feed.collect(CAT, TERMS, [dict(ROW, status="watched")], TODAY)
        watched = dict(ROW, status="watched", segment="whole clip", notes="Check variant")
        result = feed.collect(CAT, TERMS, [watched], TODAY)
        self.assertIn("Check variant", feed.packet(result["drum"]))

    def test_stale_and_future(self):
        result = feed.collect(CAT, TERMS, [dict(ROW, checked="2024-01-01")], TODAY, listings=True)
        self.assertFalse(result["drum"]["clips"])
        with self.assertRaisesRegex(ValueError, "Future"):
            feed.collect(CAT, TERMS, [dict(ROW, checked="2027-01-01")], TODAY)

    def test_catalog_boundaries(self):
        for slug in ("../drum", "DRUM", "unknown"):
            with self.assertRaises(ValueError):
                feed.collect(CAT, TERMS, [dict(ROW, slug=slug)], TODAY)
        with self.assertRaises(ValueError):
            feed.collect(CAT, {"drum": "abc"}, [], TODAY)

    def test_render_files(self):
        groups = feed.collect(CAT, TERMS, [ROW], TODAY, listings=True)
        groups["drum"].update(image="assets/gallery/a.png", caption="View", credit="<script>bad</script>")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            feed.build(groups, out)
            page = (out / "watch.html").read_text(encoding="utf8")
            self.assertIn("Listing only", page)
            self.assertNotIn("<script>bad", page)
            self.assertIn("A &lt;maker&gt;", page)
            self.assertNotIn("?si=", page)
            self.assertIn("carve edge", (out / "packets/flute.md").read_text(encoding="utf8"))
            self.assertIn("Video content unreviewed", (out / "packets/drum.md").read_text(encoding="utf8"))
