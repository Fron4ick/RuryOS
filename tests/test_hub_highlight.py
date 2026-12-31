"""Tests for Fron Hub shell code highlighting (§14.3)."""

import unittest

from hub import highlight


class HighlightTests(unittest.TestCase):
    def test_command_verb_highlighted(self):
        markup = highlight.highlight("fronctl status")
        self.assertIn(highlight.COLORS["cmd"], markup)
        self.assertIn("fronctl", markup)

    def test_flags_highlighted(self):
        markup = highlight.highlight("pacman -S --noconfirm pkg")
        self.assertIn(highlight.COLORS["flag"], markup)
        self.assertIn("-S", markup)
        self.assertIn("--noconfirm", markup)

    def test_string_highlighted(self):
        markup = highlight.highlight("echo 'hello world'")
        self.assertIn(highlight.COLORS["string"], markup)
        self.assertIn("hello world", markup)

    def test_comment_highlighted(self):
        markup = highlight.highlight("pacman -S pkg # install it")
        self.assertIn(highlight.COLORS["comment"], markup)
        self.assertIn("# install it", markup)

    def test_markup_is_escaped(self):
        markup = highlight.highlight("grep 'a&b<c>' file")
        self.assertNotIn("<c>", markup)
        self.assertIn("&lt;", markup)
        self.assertIn("&amp;", markup)

    def test_empty_and_plain(self):
        self.assertEqual(highlight.highlight(""), "")
        markup = highlight.highlight("ls")
        self.assertIn("ls", markup)


if __name__ == "__main__":
    unittest.main()