"""Versioned, transactional settings with recovery from malformed JSON."""

from contextlib import contextmanager
from dataclasses import dataclass
import json
import os
from pathlib import Path
import sys
import tempfile
from uuid import uuid4

from .model import Shortcut

VERSION = 1
UNREAD = object()


@contextmanager
def write_guard(directory):
    directory.mkdir(parents=True, exist_ok=True)
    if sys.platform != "linux":
        yield
        return

    import fcntl

    # Keep the read, backup and replacement together across independent desktop sessions.
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise OSError("Inna sesja zapisuje skróty. Spróbuj ponownie.") from error
        yield
    finally:
        os.close(fd)


@dataclass
class LoadResult:
    shortcuts: list[Shortcut]
    error: str | None = None
    backup_available: bool = False


class Settings:
    def __init__(self, path=None):
        base = Path(os.environ.get("XDG_CONFIG_HOME", ""))
        if not base.is_absolute():
            base = Path.home() / ".config"
        self.path = Path(path) if path else base / "zemos" / "shortcuts.json"
        self.backup = self.path.with_suffix(".json.bak")
        self._original = UNREAD

    @staticmethod
    def decode(payload):
        try:
            document = json.loads(payload)
        except (json.JSONDecodeError, UnicodeError, RecursionError) as error:
            raise ValueError("Plik skrótów zawiera nieprawidłowy JSON.") from error
        if not isinstance(document, dict):
            raise ValueError("Nieprawidłowa struktura konfiguracji.")
        if type(document.get("version")) is not int or document["version"] != VERSION:
            raise ValueError("Nieobsługiwana wersja konfiguracji.")
        entries = document.get("shortcuts")
        if not isinstance(entries, list):
            raise ValueError("Brak listy skrótów.")
        try:
            shortcuts = [Shortcut.from_dict(item) for item in entries]
        except (KeyError, TypeError) as error:
            raise ValueError("Jeden ze skrótów zawiera nieprawidłowe dane.") from error
        if len({item.id for item in shortcuts}) != len(shortcuts):
            raise ValueError("Powtarzające się identyfikatory skrótów.")
        return sorted(shortcuts, key=lambda item: item.order)

    @staticmethod
    def encode(shortcuts):
        return json.dumps({"version": VERSION,
                           "shortcuts": [item.as_dict() for item in shortcuts]},
                          ensure_ascii=False, indent=2).encode("utf-8") + b"\n"

    def _read_primary(self):
        try:
            return self.path.read_bytes()
        except FileNotFoundError:
            return None

    def _has_backup(self):
        try:
            self.decode(self.backup.read_bytes())
        except (OSError, ValueError):
            return False
        return True

    def load(self):
        try:
            self._original = self._read_primary()
            if self._original is not None:
                return LoadResult(self.decode(self._original))
        except (OSError, ValueError) as error:
            return LoadResult([], str(error), self._has_backup())
        if self._has_backup():
            return LoadResult([], "Brakuje głównego pliku skrótów.", True)
        return LoadResult([])

    def _atomic_write(self, destination, payload):
        fd, name = tempfile.mkstemp(prefix=".zemos-", dir=destination.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, destination)
        finally:
            Path(name).unlink(missing_ok=True)

    def save(self, shortcuts):
        data = self.encode(shortcuts)
        self.decode(data)
        with write_guard(self.path.parent):
            previous = self._read_primary()
            if self._original is not UNREAD and self._original != previous:
                raise ValueError("Skróty zmieniły się w innej sesji. Otwórz ponownie ZEMOS przed zapisem.")
            if previous is not None:
                try:
                    self.decode(previous)
                except ValueError:
                    preserved = self.path.with_name(f"{self.path.name}.corrupt-{uuid4().hex}")
                    self._atomic_write(preserved, previous)
                else:
                    self._atomic_write(self.backup, previous)
            elif not self.backup.exists():
                self._atomic_write(self.backup, data)
            self._atomic_write(self.path, data)
            self._original = data

    def recover(self, restore_backup=False):
        shortcuts = self.decode(self.backup.read_bytes()) if restore_backup else []
        self.save(shortcuts)
        return shortcuts
