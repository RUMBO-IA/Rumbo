import unittest
from pathlib import Path

from scripts import verify_brand_contract as brand

ROOT = Path(__file__).resolve().parents[1]

PUBLISHER_SURFACES = {
    "support": ("openai-support.html", "<h2>rumbo ia support</h2>"),
    "privacy": ("openai-privacy.html", "<title>privacy — rumbo ia</title>"),
    "terms": ("openai-terms.html", "<title>terms — rumbo ia</title>"),
}


class PublisherSupportPageTests(unittest.TestCase):
    def test_publisher_surface_map_matches_verifier_contract(self):
        expected = {brand.OPENAI_SUPPORT, *brand.OPENAI_LEGAL}
        covered = {Path(filename) for filename, _ in PUBLISHER_SURFACES.values()}
        self.assertEqual({rel.as_posix() for rel in expected}, {rel.as_posix() for rel in covered})
        self.assertNotIn(brand.OPENAI_SUPPORT.name, brand.HUMAN_CONTROL_EXEMPT_NAMES)
        for rel in brand.OPENAI_LEGAL:
            self.assertIn(rel.name, brand.HUMAN_CONTROL_EXEMPT_NAMES)

    def test_openai_support_is_dedicated_support_surface(self):
        raw_support = (ROOT / "openai-support.html").read_text(encoding="utf-8-sig")
        html = raw_support.lower()
        self.assertIn("<title>rumbo ia | operational ai systems support</title>", html)
        self.assertIn("support for <em>bounded, human-controlled operational ai.</em>", html)
        for pillar in ("revenue recovery", "agent reliability", "guardian"):
            with self.subTest(pillar=pillar):
                self.assertIn(f"<h3>{pillar}</h3>", html)
        self.assertIn('href="mailto:sebastian@rumbo.verso.fans"', html)
        self.assertIn('href="/privacy"', html)
        self.assertIn('href="/terms"', html)
        self.assertIn("do not include passwords", html)
        self.assertIsNotNone(brand.HUMAN_CONTROL.search(raw_support))
        # Match production verifier: HTML block/metadata scan, not whole-document normalize.
        legacy_errors: list[str] = []
        brand._check_legacy_positioning(brand.OPENAI_SUPPORT, raw_support, legacy_errors)
        self.assertEqual([], legacy_errors)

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
