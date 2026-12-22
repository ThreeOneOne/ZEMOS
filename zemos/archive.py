"""Local archive I/O, independent from the GTK interface."""

import codecs
from dataclasses import dataclass
from pathlib import Path
import stat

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
    for child in Path(path).iterdir():
        try:
            mode = child.stat().st_mode
            if stat.S_ISDIR(mode) or stat.S_ISREG(mode):
                entries.append(Entry(child, stat.S_ISDIR(mode)))
        except OSError:
            # Retain unavailable entries so the user can see what failed.
            entries.append(Entry(child, False))
    return sorted(entries, key=lambda entry: (not entry.is_dir, entry.path.name.casefold()))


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
