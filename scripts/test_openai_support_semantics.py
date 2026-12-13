import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUPPORT_EMAIL = "sebastian@rumbo.verso.fans"


class PageLinks(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = []
        self._link_text = None
        self._href = ""
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href") or ""
            self._link_text = []

    def handle_data(self, data):
        if self._link_text is not None:
            self._link_text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._link_text is not None:
            label = " ".join("".join(self._link_text).split())
            self.links.append((label, self._href))
            self._link_text = None


class PublisherSupportPageTests(unittest.TestCase):
    def read_surface(self, name):
        return (ROOT / f"openai-{name}.html").read_text(encoding="utf-8-sig")

    def test_openai_support_is_dedicated_support_surface(self):
        html = self.read_surface("support").lower()
        self.assertIn("<title>rumbo ia | operational ai systems support</title>", html)
        self.assertIn("support for <em>bounded, human-controlled operational ai.</em>", html)
        for pillar in ("revenue recovery", "agent reliability", "guardian"):
            with self.subTest(pillar=pillar):
                self.assertIn(f"<h3>{pillar}</h3>", html)
        self.assertNotIn("turn customer conversations into", html)

    def test_support_policy_links_match_their_labels(self):
        links = PageLinks(self.read_surface("support")).links
        for label, route in (("privacy", "/privacy"), ("terms", "/terms")):
            with self.subTest(policy=label):
                destinations = {href for text, href in links if text.casefold() == label}
                self.assertEqual(destinations, {route})

    def test_publisher_email_links_reach_the_corporate_support_address(self):
        for surface in ("support", "privacy", "terms"):
            with self.subTest(surface=surface):
                links = PageLinks(self.read_surface(surface)).links
                destinations = {
                    href for label, href in links
                    if href.lower().startswith("mailto:")
                    or label.casefold() in {"contact support", SUPPORT_EMAIL}
                }
                self.assertEqual(destinations, {f"mailto:{SUPPORT_EMAIL}"})

    def test_support_warns_against_sharing_credentials(self):
        html = " ".join(self.read_surface("support").lower().split())
        self.assertIn(
            "do not include passwords, api keys, recovery codes or private credentials.",
            html,
        )

    def test_publisher_surfaces_follow_canonical_brand_hierarchy(self):
        surfaces = {
            "support": "<h2>rumbo ia support</h2>",
            "privacy": "<title>privacy — rumbo ia</title>",
            "terms": "<title>terms — rumbo ia</title>",
        }
        for name, publisher_label in surfaces.items():
            with self.subTest(surface=name):
                html = self.read_surface(name).lower()
                self.assertIn(publisher_label, html)
                self.assertNotIn("rumbo ia crm", html)
                self.assertNotIn("rumbo avanza", html)
                self.assertNotIn("avanza", html)

if __name__ == "__main__":
    unittest.main()
