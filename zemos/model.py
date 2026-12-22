"""Shared shortcut representation and validation."""

from dataclasses import asdict, dataclass, replace
from ipaddress import ip_address
from pathlib import Path
import re
from urllib.parse import urlsplit
from uuid import uuid4

KINDS = {
    "app": "Aplikacja",
    "steam": "Gra Steam",
    "link": "Link",
    "file": "Plik",
    "folder": "Folder",
}
SECTIONS = {
    "archive": "Archiwum",
    "comms": "Łączność",
    "programs": "Programy i gry",
}
DEFAULT_SECTION = {
    "app": "programs", "steam": "programs", "link": "comms",
    "file": "archive", "folder": "archive",
}
ICONS = {
    "app": "application-x-executable-symbolic",
    "steam": "applications-games-symbolic",
    "link": "web-browser-symbolic",
    "file": "text-x-generic-symbolic",
    "folder": "folder-symbolic",
}


class ValidationError(ValueError):
    pass


def validate_url(value: str) -> str:
    value = value.strip()
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValidationError("Adres nie może zawierać spacji ani znaków sterujących.")
    if "\\" in value:
        raise ValidationError("Adres zawiera niedozwolony znak.")
    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
            raise ValueError()
        if parsed.username is not None or parsed.password is not None:
            raise ValueError()
        if parsed.port is not None and not 1 <= parsed.port <= 65535:
            raise ValueError()
        host = parsed.hostname.rstrip(".")
        try:
            ip_address(host)
        except ValueError:
            if ":" in host or re.fullmatch(r"[0-9.]+", host):
                raise
            labels = host.encode("idna").decode("ascii").split(".")
            if not all(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", part)
                       for part in labels):
                raise ValueError()
    except (ValueError, UnicodeError) as error:
        raise ValidationError("Wpisz poprawny adres HTTP lub HTTPS.") from error
    return value


def validate_appid(value: str) -> str:
    value = value.strip()
    if not re.fullmatch(r"[0-9]{1,10}", value) or not 1 <= int(value) <= 4294967295:
        raise ValidationError("AppID musi być dodatnim numerem Steam (do 4294967295).")
    return str(int(value))


def steam_uri(appid: str) -> str:
    return f"steam://rungameid/{validate_appid(appid)}"


def validate_target(kind: str, target: str) -> str:
    if not isinstance(target, str):
        raise ValidationError("Cel musi być tekstem.")
    if kind == "link":
        return validate_url(target)
    if kind == "steam":
        return validate_appid(target)
    if kind == "app":
        if not target or "/" in target or "\\" in target or any(ord(ch) < 32 for ch in target):
            raise ValidationError("Wybierz aplikację z listy systemowej.")
        return target
    if kind in ("file", "folder"):
        if "\x00" in target or not Path(target).is_absolute():
            raise ValidationError("Wybierz pełną ścieżkę lokalną.")
        return str(Path(target))
    raise ValidationError("Nieznany typ skrótu.")


@dataclass(frozen=True)
class Shortcut:
    id: str
    name: str
    kind: str
    target: str
    section: str
    pinned: bool
    order: int

    @classmethod
    def create(cls, name, kind, target, section, pinned=True, order=0, identity=None):
        if not isinstance(name, str) or not name.strip():
            raise ValidationError("Wpisz nazwę skrótu.")
        if section not in SECTIONS or kind not in KINDS:
            raise ValidationError("Nieznana sekcja lub typ.")
        if type(pinned) is not bool or type(order) is not int or order < 0:
            raise ValidationError("Nieprawidłowa kolejność lub przypięcie.")
        if identity is not None and (not isinstance(identity, str) or not identity):
            raise ValidationError("Nieprawidłowy identyfikator.")
        return cls(identity or uuid4().hex, name.strip(), kind,
                   validate_target(kind, target), section, pinned, order)

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict) or not isinstance(data.get("id"), str) or not data["id"]:
            raise ValidationError("Nieprawidłowy identyfikator skrótu.")
        return cls.create(data["name"], data["kind"], data["target"],
                          data["section"], data["pinned"], data["order"], data["id"])

    def as_dict(self):
        return asdict(self)

    def with_pin(self, pinned):
        return replace(self, pinned=pinned)


def local_problem(shortcut):
    """Return a description of a missing or unsuitable local target."""
    if shortcut.kind not in ("file", "folder"):
        return None
    path = Path(shortcut.target)
    try:
        if shortcut.kind == "file" and not path.is_file():
            return "Plik jest niedostępny."
        if shortcut.kind == "folder" and not path.is_dir():
            return "Folder jest niedostępny."
    except OSError as error:
        return f"Nie można odczytać celu: {error}"
    return None
