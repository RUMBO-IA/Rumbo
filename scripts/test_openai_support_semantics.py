import unittest
from pathlib import Path

from scripts import verify_brand_contract as brand

ROOT = Path(__file__).resolve().parents[1]

# Must stay aligned with verify_brand_contract._check_legacy_positioning(OPENAI_SUPPORT).
OPENAI_SUPPORT_LEGACY_SEMANTICS = (
    "ai crm and automation for small businesses",
    "one operating layer for customer work",
)

PUBLISHER_SURFACES = {
    "support": ("openai-support.html", "<h2>rumbo ia support</h2>"),
    "privacy": ("openai-privacy.html", "<title>privacy — rumbo ia</title>"),
    "terms": ("openai-terms.html", "<title>terms — rumbo ia</title>"),
}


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
        normalized = brand._normalize(html)
        for legacy in OPENAI_SUPPORT_LEGACY_SEMANTICS:
            with self.subTest(legacy=legacy):
                self.assertNotIn(brand._normalize(legacy), normalized)
        for legacy in brand.FORBIDDEN_LEGACY_POSITIONING:
            with self.subTest(legacy_positioning=legacy):
                self.assertNotIn(brand._normalize(legacy), normalized)

    def test_publisher_surfaces_follow_canonical_brand_hierarchy(self):
        registry = brand.load_registry(ROOT)
        for name, (filename, publisher_label) in PUBLISHER_SURFACES.items():
            with self.subTest(surface=name):
                raw = (ROOT / filename).read_text(encoding="utf-8-sig")
                html = raw.lower()
                self.assertIn(publisher_label, html)
                self.assertFalse(
                    brand._contains_alias(raw, "Rumbo IA CRM"),
                    f"{filename} contains non-canonical 'Rumbo IA CRM'",
                )
                self.assertFalse(
                    brand._contains_alias(raw, "Rumbo Avanza"),
                    f"{filename} contains non-canonical 'Rumbo Avanza'",
                )
                for denied in registry["non_canonical"]:
                    self.assertFalse(
                        brand._contains_alias(raw, denied),
                        f"{filename} contains non-canonical brand token {denied!r}",
                    )
                for alias in brand.FORBIDDEN_ALIASES:
                    self.assertFalse(
                        brand._contains_alias(raw, alias),
                        f"{filename} contains forbidden alias {alias!r}",
                    )


if __name__ == "__main__":
    unittest.main()
