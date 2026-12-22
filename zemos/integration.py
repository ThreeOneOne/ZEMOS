"""Linux desktop integration. All launches use GIO application handlers."""

from pathlib import Path

from gi.repository import Gio

from .archive import IMAGE_TYPES, TEXT_TYPES
from .model import steam_uri, validate_url, local_problem


class LaunchError(RuntimeError):
    pass


def installed_apps():
    apps = {}
    for app in Gio.AppInfo.get_all():
        identity = app.get_id()
        if identity and app.should_show():
            apps[identity] = app
    return sorted(apps.values(), key=lambda app: (app.get_display_name().casefold(), app.get_id()))


def find_app(identity):
    # DesktopAppInfo resolves the installed entry, including exported Flatpak entries.
    return Gio.DesktopAppInfo.new(identity)


def unavailable(shortcut):
    problem = local_problem(shortcut)
    if problem:
        return problem
    if shortcut.kind == "app" and find_app(shortcut.target) is None:
        return "Aplikacja nie jest już dostępna w menu systemu."
    return None


def launch_app(app):
    if app is None:
        raise LaunchError("Nie znaleziono aplikacji w menu systemu.")
    if not app.launch([], None):
        raise LaunchError("System odmówił uruchomienia aplikacji.")


def default_browser():
    return (Gio.AppInfo.get_default_for_uri_scheme("https")
            or Gio.AppInfo.get_default_for_uri_scheme("http"))


def launch_link(target):
    if not Gio.AppInfo.launch_default_for_uri(validate_url(target), None):
        raise LaunchError("System nie otworzył adresu.")


def launch_steam(appid):
    if Gio.AppInfo.get_default_for_uri_scheme("steam") is None:
        raise LaunchError("Brak obsługi protokołu Steam. Zainstaluj Steam i spróbuj ponownie.")
    if not Gio.AppInfo.launch_default_for_uri(steam_uri(appid), None):
        raise LaunchError("Nie udało się przekazać żądania do Steam.")


def open_local(path):
    path = Path(path)
    if path.is_dir():
        mime_type = "inode/directory"
    elif path.is_file() and path.suffix.lower() in TEXT_TYPES:
        mime_type = "text/plain"
    elif path.is_file() and path.suffix.lower() in IMAGE_TYPES:
        mime_type = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    else:
        raise LaunchError("ZEMOS otwiera foldery oraz pliki TXT, LOG, MD, JPG i PNG.")
    handler = Gio.AppInfo.get_default_for_type(mime_type, False)
    if handler is None:
        raise LaunchError("Brak domyślnej aplikacji dla tego typu pliku.")
    if not handler.launch([Gio.File.new_for_path(str(path))], None):
        raise LaunchError("System nie otworzył pliku lub folderu.")
