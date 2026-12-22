"""GTK/GIO integration against a temporary configuration and desktop entry."""

import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

try:
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf, GLib, Gtk
except (ImportError, ValueError):
    raise unittest.SkipTest("GTK 4/PyGObject are not installed.")

from zemos import integration
from zemos.editor import ShortcutEditor
from zemos.model import Shortcut
from zemos.settings import Settings
from zemos.ui import ZemosApplication, ZemosWindow


def pump_until(condition, seconds=5):
    deadline = time.monotonic() + seconds
    context = GLib.MainContext.default()
    while time.monotonic() < deadline:
        while context.pending():
            context.iteration(False)
        if condition():
            return True
        time.sleep(0.01)
    return False


class GtkIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.environment = patch.dict(os.environ, {"XDG_DATA_HOME": str(cls.root / "share"),
                                                   "XDG_CONFIG_HOME": str(cls.root / "config")})
        cls.environment.start()
        entries = cls.root / "share/applications"
        entries.mkdir(parents=True)
        cls.marker = cls.root / "launched"
        (entries / "zemos-test.desktop").write_text(
            "[Desktop Entry]\nType=Application\nName=ZEMOS Test Application\n"
            f"Exec=/usr/bin/touch {cls.marker}\nTerminal=false\n", encoding="utf-8")
        cls.app = ZemosApplication()
        cls.app.register(None)

    @classmethod
    def tearDownClass(cls):
        cls.app.quit()
        cls.environment.stop()
        cls.temp.cleanup()

    def test_pda_session(self):
        settings = Settings(self.root / "settings.json")
        window = ZemosWindow(self.app, settings)
        window.present()
        self.addCleanup(window.close)
        self.assertTrue(pump_until(lambda: window.get_mapped()))
        self.assertEqual(window.page, "desktop")

        editor = ShortcutEditor(window, window.save_shortcut)
        self.assertTrue(pump_until(lambda: editor.window.get_mapped()))
        editor.picker.search.set_text("ZEMOS Test Application")
        editor.picker.populate()
        row = editor.picker.rows.get_row_at_index(0)
        self.assertIsNotNone(row)
        editor.picker.rows.select_row(row)
        editor.save()
        self.assertEqual(settings.load().shortcuts[0].target, "zemos-test.desktop")
        self.assertTrue(window.shortcuts[0].pinned)

        window.launch(window.shortcuts[0])
        self.assertTrue(pump_until(self.marker.exists))
        window.toggle_pin(window.shortcuts[0])
        self.assertFalse(settings.load().shortcuts[0].pinned)
        self.assertIsNotNone(window.shortcut_lists["programs"].get_row_at_index(0))
        self.assertIsNone(window.shortcut_lists["desktop"].get_row_at_index(0))

        folder = self.root / "Wyprawa Łódź"
        folder.mkdir()
        note = folder / "opis.txt"
        note.write_text("Treść testowa", encoding="utf-8")
        image = folder / "mapa.png"
        pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 320, 200)
        pixbuf.fill(0x348059FF)
        pixbuf.savev(str(image), "png", [], [])
        window.open_archive(note)
        archive = window.archive
        self.assertTrue(pump_until(lambda: isinstance(archive.preview_body.get_first_child(), Gtk.ScrolledWindow)))
        self.assertEqual(archive.selected, note)
        window.open_archive(image)
        self.assertTrue(pump_until(lambda: isinstance(archive.preview_body.get_last_child(), Gtk.ScrolledWindow)))
        archive.set_zoom(1.0)
        self.assertTrue(pump_until(lambda: isinstance(archive.preview_body.get_last_child(), Gtk.ScrolledWindow)))
        window.switch("comms")
        window.switch("archive")
        self.assertEqual(archive.selected, image)
        self.assertTrue(archive.close_preview())
        self.assertIsNone(archive.selected)
        steam = Shortcut.create("Gra", "steam", "12345", "programs")
        with patch.object(integration.Gio.AppInfo, "get_default_for_uri_scheme", return_value=None):
            with self.assertRaises(integration.LaunchError):
                integration.launch_steam(steam.target)
