"""Tests for Fron Hub CSS themes (§14.3 light/dark themes)."""

import unittest

from hub import theme


class ThemeTests(unittest.TestCase):
    def test_both_themes_defined_and_differ(self):
        self.assertTrue(theme.DARK_CSS)
        self.assertTrue(theme.LIGHT_CSS)
        self.assertNotEqual(theme.DARK_CSS, theme.LIGHT_CSS)

    def test_theme_css_selector(self):
        self.assertEqual(theme.theme_css(True), theme.DARK_CSS)
        self.assertEqual(theme.theme_css(False), theme.LIGHT_CSS)

    def test_dark_background(self):
        self.assertIn(b"#171a1e", theme.DARK_CSS)

    def test_light_background(self):
        self.assertIn(b"#f4f5f7", theme.LIGHT_CSS)

    def test_apply_accent_substitutes(self):
        css = theme.apply_accent(theme.DARK_CSS, "#ff8800")
        self.assertNotIn(b"#61b8ff", css)
        self.assertIn(b"#ff8800", css)


if __name__ == "__main__":
    unittest.main()