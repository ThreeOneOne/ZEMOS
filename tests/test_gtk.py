"""GTK/GIO integration against a temporary configuration and desktop entry."""

import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from zemos.model import Shortcut
from zemos.settings import Settings


def pump_until(condition, seconds=5):
    from gi.repository import GLib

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
        # GTK can cache XDG paths during import. Isolate MIME associations first.
        desktop = tempfile.TemporaryDirectory(prefix="zemos-desktop-")
        cls.addClassCleanup(desktop.cleanup)
        cls.root = Path(desktop.name)
        environment = patch.dict(os.environ, {
            "XDG_DATA_HOME": str(cls.root / "share"),
            "XDG_CONFIG_HOME": str(cls.root / "config"),
            "XDG_CACHE_HOME": str(cls.root / "cache"),
        })
        environment.start()
        cls.addClassCleanup(environment.stop)
        try:
            import gi
            gi.require_version("Gtk", "4.0")
            gi.require_version("Gdk", "4.0")
            gi.require_version("GdkPixbuf", "2.0")
        except (ImportError, ValueError):
            raise unittest.SkipTest("GTK 4/PyGObject are not installed.")
        from gi.repository import GLib
        from zemos.ui import ZemosApplication

        if (Path(GLib.get_user_config_dir()) != cls.root / "config"
                or Path(GLib.get_user_data_dir()) != cls.root / "share"):
            raise RuntimeError("Run test_gtk.py in its own Python process to isolate desktop settings.")
        (cls.root / "config").mkdir(exist_ok=True)
        entries = cls.root / "share/applications"
        entries.mkdir(parents=True)
        cls.marker = cls.root / "launched"
        (entries / "zemos-test.desktop").write_text(
            "[Desktop Entry]\nType=Application\nName=ZEMOS Test Application\n"
            f"Exec=/usr/bin/touch {cls.marker}\nTerminal=false\n", encoding="utf-8")
        for kind, mime in (("browser", "https"), ("steam", "steam")):
            receiver = cls.root / f"{kind}.py"
            destination = cls.root / f"{kind}.txt"
            receiver.write_text(
                "import sys\nfrom pathlib import Path\n"
                f"Path({str(destination)!r}).write_text(sys.argv[1] if len(sys.argv) > 1 else 'NO_URL')\n",
                encoding="utf-8")
            (entries / f"zemos-{kind}.desktop").write_text(
                f"[Desktop Entry]\nType=Application\nName=ZEMOS {kind} fixture\n"
                f"Exec=/usr/bin/python3 {receiver} %u\nMimeType=x-scheme-handler/{mime};\nTerminal=false\n",
                encoding="utf-8")
        cls.app = ZemosApplication()
        cls.app.register(None)

    @classmethod
    def tearDownClass(cls):
        cls.app.quit()

    def test_pda_session(self):
        from gi.repository import GdkPixbuf, Gtk
        from zemos import integration
        from zemos.editor import ShortcutEditor
        from zemos.ui import ZemosWindow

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
        self.assertTrue(pump_until(lambda: archive.picture.get_paintable() is not None))
        initial_image = archive.picture.get_paintable()
        archive.set_zoom(1.0)
        self.assertTrue(pump_until(lambda: archive.picture.get_paintable() != initial_image))
        window.switch("comms")
        window.switch("archive")
        self.assertEqual(archive.selected, image)
        self.assertTrue(archive.close_preview())
        self.assertIsNone(archive.selected)
        browser = integration.find_app("zemos-browser.desktop")
        self.assertIsNotNone(browser)
        self.assertTrue(browser.set_as_default_for_type("x-scheme-handler/https"))
        window.open_browser()
        browser_marker = self.root / "browser.txt"
        self.assertTrue(pump_until(browser_marker.exists))
        self.assertEqual(browser_marker.read_text(), "NO_URL")
        browser_marker.unlink()
        link = Shortcut.create("Strona", "link", "https://example.org/zemos", "comms")
        self.assertTrue(window.save_shortcut(link))
        window.launch(window.shortcuts[-1])
        self.assertTrue(pump_until(browser_marker.exists))
        self.assertEqual(browser_marker.read_text(), link.target)
        steam = Shortcut.create("Gra", "steam", "12345", "programs")
        self.assertTrue(window.save_shortcut(steam))
        handler = integration.find_app("zemos-steam.desktop")
        self.assertIsNotNone(handler)
        self.assertTrue(handler.set_as_default_for_type("x-scheme-handler/steam"))
        window.launch(window.shortcuts[-1])
        steam_marker = self.root / "steam.txt"
        self.assertTrue(pump_until(steam_marker.exists))
        self.assertEqual(steam_marker.read_text(), "steam://rungameid/12345")
        self.assertEqual(window.status.get_text(), "Przekazano do Steam.")
        with patch.object(integration.Gio.AppInfo, "get_default_for_uri_scheme", return_value=None):
            with self.assertRaises(integration.LaunchError):
                integration.launch_steam(steam.target)
