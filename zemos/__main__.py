"""Launch the ZEMOS GTK application."""

import sys


def main():
    if sys.version_info < (3, 10):
        sys.stderr.write("ZEMOS wymaga Pythona 3.10 lub nowszego.\n")
        return 1
    try:
        import gi

        gi.require_version("Gtk", "4.0")
        gi.require_version("Gdk", "4.0")
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import Gtk
    except (ImportError, ValueError) as error:
        sys.stderr.write(
            f"Brak zależności ZEMOS. {error}\n"
            "Pakiety w Arch Linux to python-gobject, gtk4, gdk-pixbuf2 i librsvg.\n"
        )
        return 1
    if Gtk.get_minor_version() < 8:
        sys.stderr.write("ZEMOS wymaga GTK 4.8 lub nowszego.\n")
        return 1
    from .ui import ZemosApplication

    return ZemosApplication().run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
