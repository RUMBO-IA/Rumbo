import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class _SupportLinks(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = []
        self._label = None
        self._href = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._label = []
            self._href = dict(attrs).get("href")

    def handle_data(self, data):
        if self._label is not None:
            self._label.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._label is not None:
            label = " ".join("".join(self._label).split()).casefold()
            self.links.append((label, self._href))
            self._label = None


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

    def test_policy_link_labels_match_their_destinations(self):
        html = (ROOT / "openai-support.html").read_text(encoding="utf-8-sig")
        links = _SupportLinks(html).links
        for label, expected in (("privacy", "/privacy"), ("terms", "/terms")):
            with self.subTest(label=label):
                destinations = {href for text, href in links if text == label}
                self.assertEqual(destinations, {expected})

    def test_all_support_contact_links_use_the_published_mailbox(self):
        html = (ROOT / "openai-support.html").read_text(encoding="utf-8-sig")
        links = _SupportLinks(html).links
        mailbox = "sebastian@rumbo.verso.fans"
        for label in ("contact support", mailbox):
            with self.subTest(label=label):
                destinations = {href for text, href in links if text == label}
                self.assertEqual(destinations, {f"mailto:{mailbox}"})

    def test_support_warning_covers_credentials_beyond_passwords(self):
        html = (ROOT / "openai-support.html").read_text(encoding="utf-8-sig")
        self.assertIn(
            "do not include passwords, api keys, recovery codes or private credentials",
            " ".join(html.lower().split()),
        )


if __name__ == "__main__":
    unittest.main()
