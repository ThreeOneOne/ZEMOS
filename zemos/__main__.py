"""Launch the ZEMOS GTK application."""

import sys


def main():
    try:
        import gi

        gi.require_version("Gtk", "4.0")
        gi.require_version("Gdk", "4.0")
        gi.require_version("GdkPixbuf", "2.0")
        from .ui import ZemosApplication
    except (ImportError, ValueError):
        sys.stderr.write("ZEMOS wymaga PyGObject, GTK 4 i GdkPixbuf. Sprawdź instrukcję w README.\n")
        return 1
    return ZemosApplication().run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
