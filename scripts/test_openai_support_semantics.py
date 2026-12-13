import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class PublisherSupportPageTests(unittest.TestCase):
    def test_openai_support_is_dedicated_support_surface(self):
        html = (ROOT / "openai-support.html").read_text(encoding="utf-8-sig").lower()
        self.assertIn("<title>rumbo ia | operational ai systems support</title>", html)
        self.assertIn("support for <em>bounded, human-controlled operational ai.</em>", html)
        for pillar in ("revenue recovery", "agent reliability", "guardian"):
            with self.subTest(pillar=pillar):
                self.assertIn(f"<h3>{pillar}</h3>", html)
        self.assertIn('href="mailto:sebastian@rumbo.verso.fans"', html)
        self.assertIn('href="/privacy"', html)
        self.assertIn('href="/terms"', html)
        self.assertIn("do not include passwords", html)
        self.assertNotIn("turn customer conversations into", html)

    def test_publisher_surfaces_follow_canonical_brand_hierarchy(self):
        surfaces = {
            "support": "<h2>rumbo ia support</h2>",
            "privacy": "<title>privacy — rumbo ia</title>",
            "terms": "<title>terms — rumbo ia</title>",
        }
        for name, publisher_label in surfaces.items():
            with self.subTest(surface=name):
                html = (ROOT / f"openai-{name}.html").read_text(encoding="utf-8-sig").lower()
                self.assertIn(publisher_label, html)
                self.assertNotIn("rumbo ia crm", html)
                self.assertNotIn("rumbo avanza", html)
                self.assertNotIn("avanza", html)

if __name__ == "__main__":
    unittest.main()
