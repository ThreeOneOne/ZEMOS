"""Linux desktop integration. All launches use GIO application handlers."""

from pathlib import Path

from gi.repository import Gio

from .archive import IMAGE_TYPES, TEXT_TYPES
from .model import steam_uri, validate_url, local_problem


class LaunchError(RuntimeError):
    pass


def app_catalog():
    """Resolve only IDs exported by the desktop, including visible Flatpak apps."""
    return {app.get_id(): app for app in Gio.AppInfo.get_all() if app.get_id() and app.should_show()}


def installed_apps():
    return sorted(app_catalog().values(), key=lambda app: (app.get_display_name().casefold(), app.get_id()))


def find_app(identity):
    return app_catalog().get(identity)


def unavailable(shortcut, apps=None):
    if shortcut.kind == "app":
        if apps is None:
            apps = app_catalog()
        if shortcut.target not in apps:
            return "Aplikacja jest niedostępna w menu systemu."
    return local_problem(shortcut)


def launch_app(app, context=None):
    if app is None:
        raise LaunchError("Nie znaleziono aplikacji w menu systemu.")
    if not app.launch([], context):
        raise LaunchError("System odmówił uruchomienia aplikacji.")


def default_browser():
    return (Gio.AppInfo.get_default_for_uri_scheme("https")
            or Gio.AppInfo.get_default_for_uri_scheme("http"))


def launch_link(target, context=None):
    if not Gio.AppInfo.launch_default_for_uri(validate_url(target), context):
        raise LaunchError("System nie otworzył adresu.")


def launch_steam(appid, context=None):
    if Gio.AppInfo.get_default_for_uri_scheme("steam") is None:
        raise LaunchError("Brak obsługi protokołu Steam. Zainstaluj Steam i spróbuj ponownie.")
    if not Gio.AppInfo.launch_default_for_uri(steam_uri(appid), context):
        raise LaunchError("Nie udało się przekazać żądania do Steam.")


def open_local(path, context=None):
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
    if not handler.launch([Gio.File.new_for_path(str(path))], context):
        raise LaunchError("System nie otworzył pliku lub folderu.")
