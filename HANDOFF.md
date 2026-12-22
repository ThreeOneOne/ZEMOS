# ZEMOS — przekazanie projektu

**Otwarte zadanie dla osoby testującej na Arch Linux** — zainstaluj bieżącą wersję, przejdź scenariusz pierwszego użycia i uzupełnij raport poniżej. Testy tej rewizji czekają na wykonanie. Zapisz identyfikator testowanego commita, bo `main` może się w tym czasie zmienić.

## Odbiór na Arch Linux

Zacznij od [instrukcji instalacji](README.md#instalacja-na-arch-linux). Do wyboru masz lokalne `makepkg -si` oraz paczkę z ręcznie uruchamianego workflow **ZEMOS Arch Linux**. Obie drogi dają pakiet zarządzany przez pacmana.

Przygotuj folder **Wyprawa Łódź** z plikami `opis.txt` w UTF-8, `mapa.jpg` i `zdjęcie.png`. Do testu Steam użyj AppID gry, którą masz już w bibliotece. Wypełnij pola po wykonaniu każdego kroku. Jeśli danej aplikacji lub odmiany instalacji nie ma na komputerze, wpisz „pominięto” i przyczynę.

| Etap | Czynność i oczekiwany wynik | Wynik |
| --- | --- | --- |
| Instalacja | Uruchom ZEMOS z menu. Pojawia się jedno okno z ikoną, zegarem, czterema zakładkami i czterema akcjami pulpitu. | |
| Klawiatura | Użyj Alt+1 do Alt+4 oraz Ctrl+O, Ctrl+Shift+O, Ctrl+B i Ctrl+N. Sprawdź Esc w formularzu i na liście wyników wyszukiwania. | |
| Archiwum | Otwórz folder, przeczytaj notatkę, skopiuj fragment i wybierz mapę. Sprawdź JPEG, PNG, zmianę skali, 100% i dopasowanie po zmianie rozmiaru okna. | |
| Nawigacja | Przejdź do folderu nadrzędnego. Wejdź ponownie strzałkami i Enter. W wąskim oknie użyj „Wróć” oraz Esc. Zaznaczenie ma wrócić na plik otwarty również ze skrótu. | |
| Pulpit | Przypnij folder, odepnij go i przypnij ponownie z Archiwum. Sprawdź zmianę nazwy, sekcji i celu. Odpięcie zachowuje wpis w sekcji. | |
| Łączność | Otwórz przeglądarkę bez podawania adresu, dodaj stronę HTTPS i sprawdź jej adres przed otwarciem. Dodaj Discorda do Łączności oraz drugą aplikację do Programów i gier. | |
| Aplikacje | Zmień wybór w formularzu. Nazwa sugerowana podąża za wyborem, a wpisana samodzielnie zostaje. Sam zapis dodaje skrót. Dopiero kliknięcie go uruchamia program. | |
| Powrót | Po przełączeniu do innej aplikacji i ponownym wejściu do Archiwum widać tę samą mapę, skalę i folder. „Otwórz w systemie” działa osobno dla folderu i dokumentu. | |
| Steam | Dodaj nazwę i AppID, uruchom skrót. Oddzielnie zapisz komunikat ZEMOS, reakcję klienta i to, czy gra wystartowała. | |
| Ponowne otwarcie | Zamknij i uruchom ZEMOS z menu. Sprawdź nazwy, sekcje, przypięcia i kolejność. Usuń skrót pliku, po czym otwórz oryginał. | |

### Sytuacje wyjątkowe

- [ ] Niepoprawny URL i AppID zawierające inne znaki niż cyfry wywołują komunikat w formularzu.
- [ ] Zmień nazwę testowej notatki po zapisaniu skrótu. Użyj „Wskaż ponownie”, popraw cel i otwórz notatkę. Pozostałe skróty działają.
- [ ] Sprawdź wadliwy obraz, tekst spoza UTF-8, katalog bez prawa odczytu oraz plik tekstowy większy niż 512 KiB. Po każdym błędzie można wrócić do listy.
- [ ] W dużym folderze szybko przełączaj zdjęcia i notatki. Ostatni wybór pozostaje w podglądzie po zakończeniu wcześniejszych odczytów.
- [ ] Jeżeli sesja nie ma obsługi Steam, użyj „Kopiuj AppID”, wklej do notatnika i sprawdź numer. Przy braku domyślnej przeglądarki sprawdź okno wyboru programu.
- [ ] Odtwórz konfigurację z kopii oraz uruchom pusty pulpit w profilu tymczasowym.
- [ ] W tymczasowym profilu po pierwszym zapisie sprawdź obecność kopii. Zamknij ZEMOS i zmień nazwę głównego pliku. Przy ponownym uruchomieniu aplikacja powinna zaproponować przywrócenie kopii.
- [ ] W profilu tymczasowym otwórz aplikację i dopisz spację na końcu pliku JSON poza ZEMOS. Spróbuj zmienić nazwę skrótu w PDA. Aplikacja powinna zgłosić konflikt i zachować wersję z dysku.

Do próby odzyskiwania zamknij wszystkie okna ZEMOS. W jednym terminalu utwórz osobny katalog i uruchom aplikację z tym profilem.

```bash
zemos_qa_config=$(mktemp -d)
echo "$zemos_qa_config"
XDG_CONFIG_HOME="$zemos_qa_config" zemos
```

Zapisz dwa skróty i zamknij aplikację. W pokazanym katalogu tymczasowym otwórz **zemos/shortcuts.json** i zastąp zawartość pojedynczym znakiem `{`. Uruchom ponownie ostatnie polecenie w tym samym terminalu. Przywrócenie kopii powinno odtworzyć stan z pierwszym skrótem i zachować wadliwy plik jako `shortcuts.json.corrupt-…`. Powtórz próbę z opcją pustego pulpitu.

### Raport do uzupełnienia

| Informacja | Wpis testera |
| --- | --- |
| Data, commit lub nazwa artefaktu, wersja z `pacman -Q zemos` | |
| Środowisko pulpitu, Wayland lub X11, skala ekranu | |
| Wersje z `pacman -Q python python-gobject gtk4 gdk-pixbuf2` | |
| Discord i Steam, pakiet systemowy lub Flatpak | |
| Przeglądarka oraz menedżer plików | |
| Błędy blokujące użycie i kroki odtworzenia | |
| Wynik końcowy i pominięte scenariusze | |

Przy każdym błędzie dopisz czynność, oczekiwany efekt i rzeczywisty komunikat. Przy problemach z obsługą adresów przydatne są wyniki `gio mime x-scheme-handler/https` i `gio mime x-scheme-handler/steam`. Przy brakującym Flatpaku sprawdź widoczność programu w systemowym menu i obecność katalogów eksportu w `XDG_DATA_DIRS`.

### Testy automatyczne dla testera

W katalogu projektu na Arch Linux uruchom poniższe polecenia. Test GTK korzysta z osobnych wpisów aplikacji i odbiorników URI. Rzeczywiste zachowanie Discorda i Steama sprawdzisz w sesji graficznej według tabeli.

```bash
sudo pacman -S --needed xorg-server-xvfb xorg-xauth dbus desktop-file-utils
/usr/bin/python -m unittest discover -s tests -p test_core.py -v
xvfb-run -a dbus-run-session -- /usr/bin/python -m unittest discover -s tests -p test_gtk.py -v
desktop-file-validate /usr/share/applications/io.github.ThreeOneOne.ZEMOS.desktop
```

Dodatkowy workflow [ZEMOS tests](https://github.com/ThreeOneOne/ZEMOS/actions/workflows/ci.yml) uruchamia testy na Ubuntu. Przy zgłaszaniu wyników rozróżnij środowisko Arch i Ubuntu.

## Dla programistów

[Pierwotny plan](PLAN.txt) opisuje zakres pierwszej wersji. Najważniejsza decyzja projektowa to wspólny katalog. Skrót przechowuje identyfikator, nazwę, rodzaj, cel, sekcję, przypięcie i kolejność. Przypięcie zmienia flagę tego samego wpisu. Każdy program z menu, również Flatpak, korzysta z typu `app` i identyfikatora systemowego.

| Plik | Odpowiedzialność |
| --- | --- |
| `PKGBUILD`, `pyproject.toml`, `.github/workflows/arch.yml` | Budowanie lokalnego pakietu Arch i pobieralnego artefaktu. Przy zmianie wersji zsynchronizuj numer z `zemos/__init__.py`. |
| `zemos/__main__.py`, `zemos/ui.py` | Uruchomienie GTK, zakładki, menu skrótów, komunikaty i akcje |
| `zemos/editor.py`, `zemos/widgets.py` | Formularz, wyszukiwarka aplikacji i wspólne elementy GTK |
| `zemos/model.py`, `zemos/settings.py` | Walidacja celów i format JSON w wersji 1, zapis atomowy, odzyskiwanie |
| `zemos/archive.py`, `zemos/directory_view.py` | Odczyt folderów, limit tekstu i lista z ponownym użyciem wierszy |
| `zemos/archive_view.py` | Obsługa katalogu i podglądu w tle, zoom, pomijanie nieaktualnych wyników |
| `zemos/background.py` | Wspólna kolejka odczytów i sprawdzania dostępności, anulowanie nieaktualnych zadań oraz przekazanie wyników do GTK |
| `zemos/integration.py` | GIO, widoczne wpisy aplikacji i obsługa protokołów |
| `zemos/style.css`, `zemos/assets/` | Kolory, typografia, ikony i tekstura obudowy |
| `install.py`, `data/` | Instalacja na koncie użytkownika i wpis menu |

Przy wdrażaniu nowego rodzaju celu rozszerz model, formularz i obsługę akcji. Dla kolejnego programu wystarczy formularz. Po odbiorze wpisz potwierdzone środowisko w README i dodaj zgłoszenia dla błędów z raportu. Pomysły na następne wersje są w punkcie 6 planu.
