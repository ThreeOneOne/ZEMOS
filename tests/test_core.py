import json
from pathlib import Path
import tempfile
import unittest

from zemos.archive import TEXT_LIMIT, list_directory, preview_kind, read_text
from zemos.model import Shortcut, ValidationError, local_problem, steam_uri, validate_url
from zemos.settings import Settings


class ShortcutTests(unittest.TestCase):
    def test_url_and_steam_validation(self):
        self.assertEqual(validate_url("https://example.org/a?b=1"), "https://example.org/a?b=1")
        self.assertEqual(validate_url("http://[::1]:8080"), "http://[::1]:8080")
        self.assertEqual(validate_url("https://zażółć.pl"), "https://zażółć.pl")
        for value in ("https://", "ftp://example.org", "file:///tmp/test", "https://a b",
                      "https://user:pass@example.org", "https://example.org:bad",
                      "https://example.org\\other", "https://%zz", "https://a..b",
                      "https://999.999.999.999"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                validate_url(value)
        self.assertEqual(steam_uri("0012345"), "steam://rungameid/12345")
        for value in ("0", "1; touch file", "-1", "123/45", "１２３", "4294967296"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                steam_uri(value)

    def test_types_and_unavailable_file(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "Notatka wyprawy.txt"
            path.write_text("ZEMOS", encoding="utf-8")
            item = Shortcut.create("Notatka", "file", str(path), "archive")
            self.assertIsNone(local_problem(item))
            self.assertEqual(Shortcut.from_dict(item.as_dict()), item)
            self.assertEqual(item.with_pin(False).id, item.id)
            path.unlink()
            self.assertIsNotNone(local_problem(item))
            with self.assertRaises(ValidationError):
                Shortcut.create("Niepoprawny", "folder", "relative/path", "archive")
            with self.assertRaises(ValidationError):
                Shortcut.create("Aplikacja", "app", "/bin/sh", "programs")


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.settings = Settings(Path(self.directory.name) / "shortcuts.json")
        self.first = Shortcut.create("Strona", "link", "https://example.org", "comms")
        self.second = Shortcut.create("Gra", "steam", "12345", "programs", order=1)

    def test_round_trip_and_recovery(self):
        self.assertEqual(self.settings.load().shortcuts, [])
        self.settings.save([self.first])
        self.settings.save([self.first.with_pin(False), self.second])
        self.assertEqual(self.settings.load().shortcuts, [self.first.with_pin(False), self.second])
        broken = b"{broken json"
        self.settings.path.write_bytes(broken)
        result = self.settings.load()
        self.assertTrue(result.error)
        self.assertTrue(result.backup_available)
        self.assertEqual(self.settings.recover(True), [self.first])
        self.assertEqual(self.settings.load().shortcuts, [self.first])
        preserved = list(self.settings.path.parent.glob("*.corrupt-*"))
        self.assertEqual(len(preserved), 1)
        self.assertEqual(preserved[0].read_bytes(), broken)

    def test_malformed_entries_and_empty_recovery(self):
        for entry in ("invalid", None, {}, 10):
            payload = json.dumps({"version": 1, "shortcuts": [entry]})
            self.settings.path.write_text(payload, encoding="utf-8")
            self.assertIsNotNone(self.settings.load().error)
        self.assertEqual(self.settings.recover(False), [])
        self.assertEqual(self.settings.load().shortcuts, [])

    def test_duplicate_ids(self):
        with self.assertRaises(ValueError):
            self.settings.save([self.first, self.first])
        self.assertFalse(self.settings.path.exists())


class ArchiveTests(unittest.TestCase):
    def test_directory_and_preview(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "Łączność terenowa"
            folder.mkdir()
            note = folder / "notatka.md"
            note.write_text("Zażółć gęślą jaźń", encoding="utf-8-sig")
            (folder / "mapa.JPG").touch()
            (folder / "01 dane").mkdir()
            entries = list_directory(folder)
            self.assertEqual([entry.path.name for entry in entries], ["01 dane", "mapa.JPG", "notatka.md"])
            self.assertEqual(preview_kind(note), "text")
            self.assertEqual(preview_kind(folder / "mapa.JPG"), "image")
            self.assertIsNone(preview_kind(folder / "run.sh"))
            self.assertEqual(read_text(note).content, "Zażółć gęślą jaźń")
            with self.assertRaises(OSError):
                list_directory(folder / "missing")

    def test_truncation_and_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "large.log"
            file.write_bytes(b"a" * (TEXT_LIMIT - 1) + "ż".encode("utf-8"))
            preview = read_text(file)
            self.assertTrue(preview.truncated)
            self.assertEqual(len(preview.content), TEXT_LIMIT - 1)
            file.write_bytes(b"\xff")
            with self.assertRaises(UnicodeError):
                read_text(file)


if __name__ == "__main__":
    unittest.main()
