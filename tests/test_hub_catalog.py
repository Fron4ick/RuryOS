"""Tests for the Fron Hub catalog module (§14.4, §17)."""

import unittest

from hub import catalog


class ReserveCatalogTests(unittest.TestCase):
    def test_reserve_cards_count(self):
        self.assertEqual(len(catalog.reserve_cards()), 23)

    def test_reserve_cards_sorted_by_name(self):
        names = [card["name"] for _, card in catalog.reserve_cards()]
        self.assertEqual(names, sorted(names, key=str.casefold))

    def test_format_card_has_fields(self):
        _, card = catalog.reserve_cards()[0]
        text = catalog.format_card(card)
        self.assertIn(card["name"], text)
        self.assertIn("Установка:", text)
        self.assertIn("Удаление:", text)

    def test_format_reserve_lists_all(self):
        text = catalog.format_reserve()
        self.assertIn("KDE Plasma", text)
        self.assertIn("Niri", text)
        self.assertIn("Hyprland", text)

    def test_format_reserve_filter(self):
        text = catalog.format_reserve("niri")
        self.assertIn("Niri", text)
        self.assertNotIn("KDE Plasma", text)

    def test_format_reserve_empty_when_no_match(self):
        self.assertEqual(catalog.format_reserve("неттакогоинструмента"), "")


class WikiCatalogTests(unittest.TestCase):
    def test_wiki_topics_group_sources(self):
        topics = catalog.wiki_topics()
        self.assertIn("CachyOS", topics)
        self.assertIn("COSMIC", topics)
        self.assertIn("Восстановление", topics)

    def test_format_wiki_lists_sources(self):
        text = catalog.format_wiki()
        self.assertIn("CachyOS", text)
        self.assertIn("https://wiki.archlinux.org/", text)

    def test_format_wiki_filter(self):
        text = catalog.format_wiki("ghostty")
        self.assertIn("Терминал", text)
        self.assertNotIn("CachyOS", text)

    def test_format_wiki_empty_when_no_match(self):
        self.assertEqual(catalog.format_wiki("неттакойтемы"), "")


class MultimediaCatalogTests(unittest.TestCase):
    def test_format_multimedia_lists_profiles(self):
        text = catalog.format_multimedia()
        self.assertIn("Профили изображения", text)
        self.assertIn("Native", text)
        self.assertIn("Anime", text)
        self.assertIn("HDR", text)

    def test_format_multimedia_lists_scripts_and_codecs(self):
        text = catalog.format_multimedia()
        self.assertIn("uosc", text)
        self.assertIn("thumbfast", text)
        self.assertIn("ffmpeg", text)

    def test_format_multimedia_filter(self):
        text = catalog.format_multimedia("anime")
        self.assertIn("Anime", text)
        self.assertNotIn("Native", text)

    def test_format_multimedia_empty_when_no_match(self):
        self.assertEqual(catalog.format_multimedia("неттакого"), "")


class DevelopmentCatalogTests(unittest.TestCase):
    def test_format_development_lists_languages(self):
        text = catalog.format_development()
        self.assertIn("Python", text)
        self.assertIn("Rust", text)
        self.assertIn("Базы данных", text)
        self.assertIn("Android SDK", text)
        self.assertIn("csharp-ls", text)
        self.assertIn("MongoDB", text)

    def test_format_development_filter(self):
        text = catalog.format_development("podman")
        self.assertIn("Podman", text)
        self.assertNotIn("Python", text)


class DisksCatalogTests(unittest.TestCase):
    def test_format_disks_lists_filesystems(self):
        text = catalog.format_disks()
        self.assertIn("Btrfs", text)
        self.assertIn("NTFS", text)
        self.assertIn("Шифрование и тома", text)

    def test_format_disks_filter(self):
        text = catalog.format_disks("ios")
        self.assertIn("iOS", text)
        self.assertNotIn("Btrfs", text)


class HotkeysCatalogTests(unittest.TestCase):
    def test_format_hotkeys_lists_mpv(self):
        text = catalog.format_hotkeys()
        self.assertIn("Ctrl+0", text)
        self.assertIn("F8", text)
        self.assertIn("uosc", text)
        self.assertIn("Ctrl+F", text)
        self.assertIn("Fron Hub", text)

    def test_format_hotkeys_filter(self):
        text = catalog.format_hotkeys("ctrl+1")
        self.assertIn("Cinema", text)
        self.assertNotIn("Native", text)


class PerformanceCatalogTests(unittest.TestCase):
    def test_format_performance_lists_profiles(self):
        text = catalog.format_performance()
        self.assertIn("Eco", text)
        self.assertIn("Balanced", text)
        self.assertIn("Performance", text)

    def test_format_performance_filter(self):
        text = catalog.format_performance("eco")
        self.assertIn("Eco", text)
        self.assertNotIn("Balanced", text)


class ManagementCatalogTests(unittest.TestCase):
    def test_format_management_lists_actions(self):
        text = catalog.format_management()
        self.assertIn("Проверить состояние", text)
        self.assertIn("fronctl status", text)
        self.assertIn("Резервное копирование", text)

    def test_format_management_filter(self):
        text = catalog.format_management("powerprofilesctl")
        self.assertIn("Профиль питания", text)
        self.assertNotIn("Диагностика", text)


class LocalizationTests(unittest.TestCase):
    def test_default_is_russian(self):
        text = catalog.format_multimedia()
        self.assertIn("Профили изображения", text)

    def test_multimedia_english(self):
        text = catalog.format_multimedia(lang="en")
        self.assertIn("Image profiles", text)
        self.assertIn("Scripts", text)
        self.assertNotIn("Профили изображения", text)

    def test_development_english(self):
        text = catalog.format_development(lang="en")
        self.assertIn("Databases", text)
        self.assertIn("Network tools", text)

    def test_disks_english(self):
        text = catalog.format_disks(lang="en")
        self.assertIn("Filesystems", text)
        self.assertIn("Encryption and volumes", text)


if __name__ == "__main__":
    unittest.main()