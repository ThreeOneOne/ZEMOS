# ZEMOS — przekazanie projektu

## Cel

Pierwsze wydanie to linuksowy PDA o własnym polowym interfejsie. Z jednego okna użytkownik otwiera pliki tekstowe i obrazy, nawiguje po folderach, zapisuje i uruchamia dowolne aplikacje z menu systemu, strony WWW oraz gry Steam.

Pełny plan pierwszej wersji znajduje się w [PLAN.txt](PLAN.txt).

## Architektura

| Plik | Odpowiedzialność |
|---|---|
| `zemos/__main__.py` | Uruchomienie GTK 4 i obsługa braku zależności |
| `zemos/ui.py` | Okno, zakładki, listy skrótów, komunikaty, wykonywanie akcji |
| `zemos/editor.py` | Formularz skrótu i wyszukiwanie aplikacji |
| `zemos/model.py` | Jeden model skrótów, walidacja URL, AppID, ścieżek |
| `zemos/settings.py` | Wersjonowany JSON, poprzedni zapis, odzyskiwanie |
| `zemos/archive.py` | Odczyt folderów i ograniczonych podglądów tekstu |
| `zemos/archive_view.py` | Responsywny podgląd, wątki robocze, powiększanie obrazów |
| `zemos/integration.py` | Integracja z GIO i systemem aplikacji domyślnych |
| `zemos/style.css`, `zemos/assets/` | Wygląd PDA i autorskie ikony |
| `zemos/widgets.py` | Wspólne elementy GTK |
| `install.py` | Instalacja użytkownika i wpis menu aplikacji |

Każdy skrót zapisuje identyfikator, nazwę, rodzaj, cel, sekcję, przypięcie i kolejność. Nowy program to kolejny wpis typu `app` z identyfikatorem `.desktop`. Nie trzeba dodawać osobnego kodu dla Discorda czy OBS. GIO odpowiada za uruchamianie i rejestrację protokołów. Nowy typ skrótu wymaga rozszerzenia modelu, formularza i akcji.

## Kontynuacja

1. Sklonuj repozytorium i uruchom aplikację według README na docelowej dystrybucji.
2. Przed zmianami uruchom testy rdzenia i GTK. Sprawdź również wynik GitHub Actions.
3. Rozwijaj kod małymi zmianami na osobnych gałęziach i przeglądaj różnice przed połączeniem z main.
4. Aktualizuj ten dokument, jeśli zmienia się format konfiguracji, sposób instalacji lub stan testów odbiorczych.

## Test odbiorczy na komputerze z Linuksem

- [ ] Uruchomienie z menu po instalacji, wygląd i sterowanie klawiaturą przy szerokim oraz małym oknie.
- [ ] Odczyt folderu ze spacjami i polskimi znakami, TXT/LOG/MD, JPG/JPEG/PNG, zoom, powrót i otwarcie w systemie.
- [ ] Przeglądarka domyślna bez adresu, zapisany HTTP/HTTPS, wybór przeglądarki przy braku domyślnej.
- [ ] Dodanie Discorda oraz dowolnej drugiej aplikacji z menu; sprawdzenie zarówno klasycznych pakietów, jak i Flatpak, jeśli występuje.
- [ ] Dodanie rzeczywistej gry Steam i przekazanie żądania, test braku Steam i kopiowania AppID.
- [ ] Edycja, zmiana nazwy, przypięcie, odpięcie, usunięcie skrótu i restart ZEMOS.
- [ ] Usunięty plik i aplikacja, błędny adres/numer, nieczytelny katalog, uszkodzony obraz i kodowanie tekstu oraz odzyskiwanie JSON.
- [ ] Sekwencja użytkownika: otwórz folder, przeczytaj notatkę, obejrzyj mapę, dodaj program i grę, zamknij PDA i uruchom ponownie.

Pierwszy kod powstał w środowisku Windows bez WSL. Siedem testów rdzenia przechodzi lokalnie. Workflow GitHub Actions zawiera testy interfejsu GTK, GIO i instalatora na Ubuntu 24.04. Wynik workflow trzeba sprawdzić w zakładce Actions repozytorium. Rzeczywista sesja Discord/Steam, zachowanie Flatpak i test na komputerze docelowym wymagają odbioru na Linuksie.

## Po pierwszym wydaniu

Opcjonalnie: wykrywanie zainstalowanych gier, AppImage, edycja notatek, historia plików, wiele profili, motywy i dźwięki.
