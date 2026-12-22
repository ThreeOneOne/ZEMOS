# ZEMOS

Polowy PDA dla Linuksa z polskim interfejsem. Główną platformą jest **Arch Linux**. Z jednego okna możesz przeczytać notatkę, obejrzeć mapę, przypiąć folder albo uruchomić program, stronę i grę ze Steama.

## Instalacja na Arch Linux

### Z kodu źródłowego

Na aktualnym systemie zainstaluj narzędzia do budowania pakietów. Sklonuj repozytorium lub rozpakuj ZIP z GitHuba i przejdź do katalogu z plikiem `PKGBUILD`.

```bash
sudo pacman -S --needed base-devel git
git clone https://github.com/ThreeOneOne/ZEMOS.git
cd ZEMOS
makepkg -si
```

Uruchom `makepkg` ze swojego konta. Program pobierze zależności przez pacmana, zbuduje lokalny pakiet i poprosi o potwierdzenie instalacji. W menu aplikacji wyszukaj **ZEMOS**. Możesz też uruchomić go poleceniem `zemos`.

Po pobraniu kolejnych zmian w tym samym katalogu użyj `makepkg -Cfsi`, żeby zbudować pakiet od nowa, również gdy numer wersji pozostał ten sam.

### Z paczki przygotowanej przez zespół

Osoba z prawem zapisu może wybrać [Actions → ZEMOS Arch Linux → Run workflow](https://github.com/ThreeOneOne/ZEMOS/actions/workflows/arch.yml). Wybierz gałąź, a po udanym zbudowaniu pobierz archiwum `zemos-arch-…` z sekcji **Artifacts**. Rozpakuj ZIP i w katalogu z paczką wykonaj poniższe polecenie, podając nazwę pobranego pliku.

```bash
sudo pacman -U ./zemos-0.1.0-1-any.pkg.tar.zst
```

Do usunięcia pakietu służy `sudo pacman -R zemos`. Skróty należą do użytkownika i są przechowywane oddzielnie od programu.

### Uruchomienie ze źródeł

Do pracy nad kodem wystarczą biblioteki systemowe oraz interpreter Pythona. Z katalogu projektu uruchom poniższe polecenia.

```bash
sudo pacman -S --needed python python-gobject gtk4 gdk-pixbuf2 librsvg adwaita-icon-theme
/usr/bin/python -m zemos
```

## Pierwsze użycie

- **Pulpit** daje szybki dostęp do plików, folderów, przeglądarki i formularza skrótu. Menu przy wpisie pozwala go edytować, odpiąć lub usunąć.
- **Archiwum** otwiera TXT, LOG i MD jako tekst UTF-8 oraz JPG, JPEG i PNG jako zdjęcia. Tekst można zaznaczyć i skopiować przez Ctrl+C. Dla dużego dokumentu widzisz pierwsze 512 KiB. Przycisk **Otwórz w systemie** przekazuje cały plik do domyślnej aplikacji.
- **Łączność** zawiera przeglądarkę oraz zapisane strony i programy komunikacyjne. Aby dodać Discorda, wybierz **Dodaj skrót → Aplikacja**, wyszukaj go i zapisz w sekcji **Łączność**.
- **Programy i gry** obsługują aplikacje z menu systemu oraz gry Steam. Wybierz **Gra Steam** i wpisz cyfry z fragmentu adresu `/app/12345/`. Komunikat „Przekazano do Steam” oznacza przekazanie żądania. Steam obsługuje logowanie, instalację i start gry.

### Klawiatura

| Klawisze | Działanie |
| --- | --- |
| Alt+1 do Alt+4 | Przełączanie między Pulpitem, Archiwum, Łącznością i Programami |
| Ctrl+O / Ctrl+Shift+O | Wybór pliku lub folderu |
| Ctrl+B / Ctrl+N | Przeglądarka lub nowy skrót |
| Strzałki / Enter | Zmiana zaznaczenia i otwarcie wybranej pozycji |
| Esc | Zamknięcie podglądu albo formularza, a na liście plików przejście do folderu nadrzędnego |

W wąskim oknie przycisk **Wróć** przywraca listę z zaznaczonym plikiem.

### Programy systemowe i Flatpak

ZEMOS odczytuje widoczne wpisy menu przez GIO. Pod nazwą programu w formularzu znajdziesz jego identyfikator, co pomaga rozróżnić kilka instalacji. W przypadku Flatpaka aplikacja powinna być widoczna w menu bieżącej sesji pulpitu. Po instalacji obsługi Flatpaka może być potrzebne ponowne zalogowanie do sesji.

Jeśli Steam nie przyjmuje żądania, użyj **Kopiuj AppID** i sprawdź, czy zainstalowany klient obsługuje adresy `steam://`. Brakujący cel skrótu można poprawić przez **Wskaż ponownie**.

### Skróty i kopia zapasowa

Ustawienia są w `$XDG_CONFIG_HOME/zemos/shortcuts.json`, domyślnie w `~/.config/zemos/shortcuts.json`. Przy pierwszym zapisie powstaje też `shortcuts.json.bak`. Kolejne zapisy zachowują w nim poprzednią poprawną wersję. Jeżeli główny plik zniknie lub będzie uszkodzony, wybierz przywrócenie dostępnej kopii lub pusty pulpit. ZEMOS zachowuje uszkodzony plik pod nazwą `shortcuts.json.corrupt-…`.

Odpięcie zostawia skrót w jego sekcji. Usunięcie kasuje wyłącznie wpis w ZEMOS.

## Pozostałe dystrybucje

Wymagany jest Python 3.10+, PyGObject, GTK 4.8+, GIO i GdkPixbuf. Dla Debiana 12 i Ubuntu 24.04 w katalogu źródeł można użyć instalatora użytkownika.

```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-gdkpixbuf-2.0 librsvg2-common
/usr/bin/python3 install.py
```

W Fedorze podstawowe pakiety to `python3-gobject`, `gtk4`, `gdk-pixbuf2` i `librsvg2`. Instalator `install.py` zapisuje kopię programu w katalogu danych użytkownika oraz dodaje lokalny wpis w menu. Na Archu do instalacji i aktualizacji używaj jednej wybranej metody, żeby lokalna kopia nie zasłaniała pakietu systemowego.

## Dla zespołu

[HANDOFF.md](HANDOFF.md) zawiera mapę kodu, zadanie odbiorcze dla osoby testującej na Arch Linux i formularz wyników. Zakres pierwszej wersji opisuje [PLAN.txt](PLAN.txt).
