"""Shared shortcut representation and validation."""

from dataclasses import asdict, dataclass, replace
from ipaddress import ip_address
import os
from pathlib import Path
import re
from urllib.parse import urlsplit
from uuid import uuid4

from .archive import preview_kind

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


def check_text(value):
    if not isinstance(value, str) or "\x00" in value:
        raise ValidationError("Nieprawidłowy tekst w danych skrótu.")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValidationError("Dane skrótu muszą mieć kodowanie UTF-8.") from error


def validate_url(value: str) -> str:
    check_text(value)
    value = value.strip()
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValidationError("Adres nie może zawierać spacji ani znaków sterujących.")
    if any(ch in value for ch in '\\<>"') or re.search(r"%(?![0-9a-fA-F]{2})", value):
        raise ValidationError("Adres zawiera niedozwolony znak.")
    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
            raise ValueError()
        if parsed.username is not None or parsed.password is not None:
            raise ValueError()
        if parsed.netloc.endswith(":") or parsed.port == 0:
            raise ValueError()
        if "[" in parsed.netloc and not re.fullmatch(r"\[[^\]]+\](?::[0-9]+)?", parsed.netloc):
            raise ValueError()
        host = parsed.hostname.removesuffix(".")
        try:
            ip_address(host)
        except ValueError:
            if ":" in host or re.fullmatch(r"[0-9.]+", host):
                raise
            ascii_host = host.encode("idna").decode("ascii")
            if len(ascii_host) > 253:
                raise ValueError()
            labels = ascii_host.split(".")
            if not all(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", part)
                       for part in labels):
                raise ValueError()
    except (ValueError, UnicodeError) as error:
        raise ValidationError("Wpisz poprawny adres HTTP lub HTTPS.") from error
    return value


def validate_appid(value: str) -> str:
    check_text(value)
    value = value.strip()
    if not re.fullmatch(r"[0-9]{1,10}", value) or not 1 <= int(value) <= 4294967295:
        raise ValidationError("AppID musi być dodatnim numerem Steam (do 4294967295).")
    return str(int(value))


def steam_uri(appid: str) -> str:
    return f"steam://rungameid/{validate_appid(appid)}"


def validate_target(kind: str, target: str) -> str:
    if kind == "link":
        return validate_url(target)
    if kind == "steam":
        return validate_appid(target)
    check_text(target)
    if kind == "app":
        if not target or "/" in target or "\\" in target or any(ord(ch) < 32 for ch in target):
            raise ValidationError("Wybierz aplikację z listy systemowej.")
        return target
    if kind in ("file", "folder"):
        if not Path(target).is_absolute():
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
        check_text(name)
        if not name.strip():
            raise ValidationError("Wpisz nazwę skrótu.")
        if any(ord(ch) < 32 for ch in name):
            raise ValidationError("Nazwa skrótu powinna zajmować jeden wiersz.")
        if section not in SECTIONS or kind not in KINDS:
            raise ValidationError("Nieznana sekcja lub typ.")
        if type(pinned) is not bool or type(order) is not int or order < 0:
            raise ValidationError("Nieprawidłowa kolejność lub przypięcie.")
        if identity is not None:
            check_text(identity)
            if not identity:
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
        if shortcut.kind == "file":
            if not preview_kind(path):
                return "Wybierz plik TXT, LOG, MD, JPG, JPEG lub PNG."
            if not path.is_file():
                return "Plik jest niedostępny."
            access = os.R_OK
        else:
            if not path.is_dir():
                return "Folder jest niedostępny."
            access = os.R_OK | os.X_OK
        if not os.access(path, access):
            return "Brak uprawnień do odczytu."
    except OSError as error:
        return f"Nie można odczytać celu: {error}"
    return None


def local_problems(shortcuts):
    problems = {}
    for shortcut in shortcuts:
        problem = local_problem(shortcut)
        if problem:
            problems[shortcut] = problem
    return problems
