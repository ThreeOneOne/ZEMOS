# ZEMOS

Polowy PDA dla Linuksa. ZEMOS łączy lokalne archiwum, podgląd tekstu i zdjęć oraz własny katalog skrótów do stron, programów i gier.

## Pierwsza wersja

- **Pulpit** — przypięte skróty oraz szybki dostęp do plików, folderów i przeglądarki.
- **Archiwum** — nawigacja po folderach, podgląd TXT, LOG, MD, JPG, JPEG i PNG, dopasowanie i powiększanie zdjęć.
- **Łączność** — przeglądarka, zapisane strony i aplikacje komunikacyjne.
- **Programy i gry** — uruchamianie aplikacji z menu systemu oraz gier przez Steam AppID.
- **Konfiguracja** — lokalny JSON, wersja formatu, kopia ostatniego poprawnego zapisu i odzyskiwanie uszkodzonych ustawień.

ZEMOS używa Python 3.10+, PyGObject, GTK 4.8+ i GIO. Steam, Discord oraz inne programy instalujesz osobno, zgodnie ze swoją dystrybucją.

## Uruchomienie na Ubuntu 24.04 / Debianie 12

```bash
sudo apt install git python3 python3-gi gir1.2-gtk-4.0 gir1.2-gdkpixbuf-2.0
git clone https://github.com/ThreeOneOne/ZEMOS.git
cd ZEMOS
/usr/bin/python3 -m zemos
```

W Fedorze odpowiednie pakiety to `python3-gobject`, `gtk4` i `gdk-pixbuf2`. W Arch Linux są to `python-gobject`, `gtk4` i `gdk-pixbuf2`.

### Instalacja w menu aplikacji

```bash
/usr/bin/python3 install.py
```

Instalator kopiuje kod do `~/.local/share/zemos` (lub katalogu XDG) i dodaje aplikację ZEMOS do menu. Instalacja odbywa się w obrębie konta użytkownika.

### Obsługa

Dodaj skrót, wybierz typ, nazwę i cel, a następnie sekcję i przypięcie. Discord oraz OBS mogą być dodane w ten sam sposób z listy aplikacji systemowych. Dla gier podaj AppID ze strony Steam. Gdy ZEMOS zgłosi „Przekazano do Steam”, żądanie zostało przekazane do systemowego programu obsługującego ten protokół.

Na listach użyj strzałek i Enter. Esc zamyka podgląd lub formularz. Na małym ekranie przycisk Wróć przywraca listę. Tekst można zaznaczyć i skopiować przez Ctrl+C. Menu przy każdym skrócie pozwala go edytować, przypiąć, odpiąć lub usunąć.

Dane znajdują się w `${XDG_CONFIG_HOME:-~/.config}/zemos/shortcuts.json`. Plik `shortcuts.json.bak` jest ostatnią poprawną kopią konfiguracji. Usunięcie skrótu usuwa tylko wpis w konfiguracji.

## Testy

```bash
python3 -m unittest discover -s tests -p 'test_core.py' -v
```

Testy GTK/GIO wymagają Linuksa, GTK 4 oraz sesji graficznej lub Xvfb:

```bash
sudo apt install xvfb xauth dbus-x11
xvfb-run -a dbus-run-session -- /usr/bin/python3 -m unittest discover -s tests -p 'test_gtk.py' -v
```

Stan prac oraz instrukcja kontynuacji są w [HANDOFF.md](HANDOFF.md). Pierwotne założenia i kryteria odbioru zebrano w [PLAN.txt](PLAN.txt).
