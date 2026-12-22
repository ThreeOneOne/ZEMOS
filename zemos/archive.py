"""Local archive I/O, independent from the GTK interface."""

import codecs
from dataclasses import dataclass
import os
from pathlib import Path

TEXT_TYPES = {".txt", ".log", ".md"}
IMAGE_TYPES = {".jpg", ".jpeg", ".png"}
TEXT_LIMIT = 512 * 1024


@dataclass(frozen=True)
class Entry:
    path: Path
    is_dir: bool


@dataclass(frozen=True)
class TextPreview:
    content: str
    truncated: bool


def list_directory(path):
    entries = []
    with os.scandir(path) as children:
        for child in children:
            try:
                directory = child.is_dir()
                if not directory and not child.is_file():
                    continue
            except OSError:
                # Surface the error when the user selects this entry.
                directory = False
            entries.append(Entry(Path(child.path), directory))
    entries.sort(key=lambda entry: (not entry.is_dir, entry.path.name.casefold()))
    return entries


def preview_kind(path):
    suffix = Path(path).suffix.lower()
    if suffix in TEXT_TYPES:
        return "text"
    if suffix in IMAGE_TYPES:
        return "image"
    return None


def read_text(path):
    path = Path(path)
    if not path.is_file():
        raise OSError("Ścieżka nie wskazuje zwykłego pliku.")
    with path.open("rb") as stream:
        data = stream.read(TEXT_LIMIT + 1)
    truncated = len(data) > TEXT_LIMIT
    decoder = codecs.getincrementaldecoder("utf-8-sig")(errors="strict")
    content = decoder.decode(data[:TEXT_LIMIT], final=not truncated)
    if "\x00" in content:
        raise ValueError("Plik zawiera dane binarne.")
    return TextPreview(content, truncated)


def describe_error(error):
    if isinstance(error, PermissionError):
        return "Brak uprawnień do odczytu. Sprawdź dostęp do pliku lub folderu."
    if isinstance(error, FileNotFoundError):
        return "Plik lub folder został przeniesiony albo usunięty."
    if isinstance(error, UnicodeDecodeError):
        return "Zapisz tekst w kodowaniu UTF-8 lub otwórz go w systemie."
    if isinstance(error, UnicodeEncodeError):
        return "Nazwa pliku zawiera znaki spoza UTF-8."
    return str(error)
