"""Versioned, transactional settings with recovery from malformed JSON."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import tempfile
from uuid import uuid4

from .model import Shortcut

VERSION = 1


@dataclass
class LoadResult:
    shortcuts: list[Shortcut]
    error: str | None = None
    backup_available: bool = False


class Settings:
    def __init__(self, path=None):
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        self.path = Path(path) if path else base / "zemos" / "shortcuts.json"
        self.backup = self.path.with_suffix(".json.bak")

    @staticmethod
    def decode(payload):
        document = json.loads(payload)
        if not isinstance(document, dict) or type(document.get("version")) is not int or document["version"] != VERSION:
            raise ValueError("Nieobsługiwana wersja konfiguracji.")
        entries = document.get("shortcuts")
        if not isinstance(entries, list):
            raise ValueError("Brak listy skrótów.")
        shortcuts = [Shortcut.from_dict(item) for item in entries]
        if len({item.id for item in shortcuts}) != len(shortcuts):
            raise ValueError("Powtarzające się identyfikatory skrótów.")
        return sorted(shortcuts, key=lambda item: item.order)

    @staticmethod
    def encode(shortcuts):
        return json.dumps({"version": VERSION,
                           "shortcuts": [item.as_dict() for item in shortcuts]},
                          ensure_ascii=False, indent=2).encode("utf-8") + b"\n"

    def load(self):
        try:
            return LoadResult(self.decode(self.path.read_bytes()))
        except FileNotFoundError:
            return LoadResult([])
        except (OSError, ValueError, TypeError, KeyError) as error:
            try:
                self.decode(self.backup.read_bytes())
                backup_available = True
            except (OSError, ValueError, TypeError, KeyError):
                backup_available = False
            return LoadResult([], str(error), backup_available)

    def _atomic_write(self, destination, payload):
        destination.parent.mkdir(parents=True, exist_ok=True)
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
        if self.path.exists():
            previous = self.path.read_bytes()
            try:
                self.decode(previous)
            except (ValueError, TypeError, KeyError):
                preserved = self.path.with_name(f"{self.path.name}.corrupt-{uuid4().hex}")
                self._atomic_write(preserved, previous)
            else:
                self._atomic_write(self.backup, previous)
        self._atomic_write(self.path, data)

    def recover(self, restore_backup=False):
        shortcuts = self.decode(self.backup.read_bytes()) if restore_backup else []
        self.save(shortcuts)
        return shortcuts
