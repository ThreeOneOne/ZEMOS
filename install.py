"""Install ZEMOS in the current Linux user's application menu."""

import os
from pathlib import Path
import shlex
import shutil
import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk


def main():
    if sys.platform != "linux" or Gtk.get_minor_version() < 8:
        raise SystemExit("ZEMOS wymaga Linuksa i GTK 4.8 lub nowszego.")
    root = Path(__file__).resolve().parent
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    destination = data / "zemos"
    launcher = Path.home() / ".local/bin/zemos"
    desktop = data / "applications/io.github.ThreeOneOne.ZEMOS.desktop"
    icon = data / "icons/hicolor/scalable/apps/io.github.ThreeOneOne.ZEMOS.svg"
    for path in (destination, launcher.parent, desktop.parent, icon.parent):
        path.mkdir(parents=True, exist_ok=True)
    shutil.copytree(root / "zemos", destination / "zemos", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copyfile(root / "zemos/assets/zemos.svg", icon)
    launcher.write_text(
        "#!/bin/sh\ncd " + shlex.quote(str(destination)) + "\nexec "
        + shlex.quote(sys.executable) + ' -m zemos "$@"\n', encoding="utf-8")
    launcher.chmod(0o755)
    escaped = str(launcher).replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("%", "%%")
    desktop.write_text(
        (root / "data/io.github.ThreeOneOne.ZEMOS.desktop").read_text(encoding="utf-8").replace(
            "Exec=zemos", f'Exec="{escaped}"'), encoding="utf-8")
    print("Zainstalowano ZEMOS. Możesz uruchomić go z menu aplikacji.")


if __name__ == "__main__":
    main()
