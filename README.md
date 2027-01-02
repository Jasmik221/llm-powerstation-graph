# EnergyGraph | Grafy infrastruktury energetycznej z polskich opisów

**Wersja V2 obejmuje 6 opisów PSE, 20 obiektów i 13 relacji.** Wykonano 42 próby na zbiorze rozwojowym. Porównano parser regułowy i trzy modele w wariantach bazowym oraz few-shot. Próbę lokalnego uruchomienia Qwen3 14B przerwano ze względu na ograniczenia sprzętowe. Model nie wchodzi do 42 prób. Dalsze testy większych modeli można przeprowadzić przez zewnętrzne API wyłącznie na danych publicznych lub syntetycznych. Dane niepubliczne pozostają lokalnie. Wzorce i audyt AI wymagają sprawdzenia przez autora.

[Pobierz ZIP aktualnej wersji](https://github.com/Jasmik221/llm-powerstation-graph/archive/refs/heads/main.zip), rozpakuj i otwórz START.html. Do przeglądania raportów wystarczy przeglądarka.

## Szybki start na Windowsie

1. Rozpakuj cały ZIP. Otwórz **START.html** w przeglądarce. Znajdziesz tam raporty, konfigurację i przykłady. Samo przeglądanie wyników nie wymaga Pythona.
2. Do pracy z aplikacją zainstaluj [Python 3.11 lub nowszy](https://www.python.org/downloads/). Uruchom **instalacja.bat** z dostępem do internetu, a po zakończeniu **uruchom.bat**. Otwórz http://127.0.0.1:8000/ i pozostaw konsolę otwartą.
3. Wybierz **Ekstrakcja → Regex → Wstaw przykład → Przetwórz opis**. Sprawdź graf. Serwer zatrzymasz przez Ctrl+C.
4. Do swobodnych opisów uruchom [Ollamę](https://ollama.com/download/windows) i wykonaj w PowerShell `ollama pull qwen3:8b`. Do zapisu i analizy grafów uruchom [Neo4j Desktop](https://neo4j.com/download/) i skonfiguruj plik .env według instrukcji poniżej. Skrypty nie instalują tych programów.

| Materiały V2 | Zawartość |
|---|---|
| [Aplikacja](prototyp/energy_graph) i [eksperymenty](prototyp/badanie.py) | FastAPI, Ollama, walidacja i zapis w Neo4j |
| [Opisy i wzorce](pilot_v2/README.md) | [Schemat](pilot_v2/schema.json), [kierunki relacji](pilot_v2/patterns.json), [prompt](pilot_v2/system.txt) |
| [Wyniki zbiorcze](seria_v2/summary.csv) | [42 odpowiedzi i metryki](seria_v2), [konfiguracja i przykłady few-shot](seria_v2/config.json), [raport HTML](PSE_V2_wyniki.html) |
| [Kontrola walidacji](kontrola) | 30 par użytych podczas rozwijania reguł |
| [Test nowych sformułowań](test_semantyczny/wyniki.csv) | 10/30 wykrytych sprzeczności, 0/30 alarmów na poprawnych kontrolach. Zestaw syntetyczny, osobny od eksperymentów PSE. |

W tabeli CSV wariant all traktuje odpowiedzi bez metryk jako pusty graf, a scored uwzględnia tylko ocenione odpowiedzi. Porównanie według końców linii jest dodatkową analizą po pilotażu. Raporty walidatora w archiwum pochodzą z czasu eksperymentu. Aplikacja pokazuje nowe kontrole semantyczne oddzielnie.

## Archiwum V1

| Materiał | Gdzie zajrzeć |
|---|---|
| Kod i eksperymenty | [Aplikacja](prototyp/energy_graph) · [Skrypt porównawczy](prototyp/badanie.py) |
| Dane | [6 opisów](pilot) · [Grafy wzorcowe](pilot/gold) · [18 surowych odpowiedzi](pilot/raw) |
| Instrukcje dla modeli | [Prompt systemowy](pilot/system.txt) · [Schemat JSON](pilot/schema_v1.json) · [Relacje](pilot/patterns_v1.json) |
| Wyniki | [Archiwum](pilot/archive.json) · [Audyt](audyt.csv) · [Raport do otwarcia lokalnie](raport.html) |

Otwórz raport.html w przeglądarce. Plik audyt.csv używa UTF-8 i średnika. Adresy PSE oczyszczono z parametrów przekierowań. Wersja v1 zachowuje oryginalne teksty i odpowiedzi. Wersja v2 działa w osobnym skrypcie badanie.py.

## PowerShell • Python 3.11 lub wyższy
Z katalogu zawierającego ten plik wykonaj:

    cd prototyp
    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -e .
    .\.venv\Scripts\python.exe -m unittest discover -s tests
    .\.venv\Scripts\python.exe badanie.py verify
    .\.venv\Scripts\python.exe verify_v2.py
    .\.venv\Scripts\python.exe badanie.py rules
    .\.venv\Scripts\python.exe -m energy_graph.web

Otwórz http://127.0.0.1:8000. Weryfikacja archiwum i parser regułowy działają bez Ollamy i Neo4j. verify porównuje metryki oraz surowe odpowiedzi z archiwum. Historia aplikacji nie importuje automatycznie tych 18 prób. Zatrzymanie serwera przez Ctrl+C.

Do zapisu grafu uruchom lokalną instancję Neo4j i utwórz plik prototyp/.env z własnymi danymi. Nie dodawaj go do Git.

    NEO4J_URI=neo4j://127.0.0.1:7687
    NEO4J_USERNAME=neo4j
    NEO4J_PASSWORD=WPISZ_WLASNE_HASLO
    NEO4J_DATABASE=neo4j

## Materiały
* pilot/ zawiera sześć plików wejściowych, gold/ zawiera wzorce, raw/ zawiera odpowiedzi tekstowe, również niepełny JSON. archive.json łączy źródła, wyniki, metryki i zgłoszenia reguł.
* v1: pilot/system.txt, schema_v1.json i patterns_v1.json pochodzą z dostępnej wersji kodu. Wiadomość użytkownika to odpowiedni tekst wejściowy. Historyczne wywołania nie archiwizowały wersji promptu osobno. Temperatura 0, seed 42, think=false. Llama po przekroczeniu 300 s otrzymała dodatkowy limit 2048 tokenów. Nie należy zakładać identycznych odpowiedzi przy ponownym generowaniu.
* v2: uruchom Ollamę na localhost:11434. Poniżej przykład dla jednego modelu. Powtórz dla qwen3:8b i llama3.2:3b. Skrypt zapisuje pliki wynikowe w prototyp/, kolejne wykonanie tego samego wariantu zastępuje jego poprzedni plik. Przerwanie lub timeout wymaga odnotowania w protokole.

    ollama pull qwen3:4b
    .\.venv\Scripts\python.exe badanie.py base --model qwen3:4b
    .\.venv\Scripts\python.exe badanie.py few --model qwen3:4b

Schemat V2 dopuszcza połączenie Line → Line. W few funkcja setup() dodaje dwie syntetyczne pary wejście–wynik. Wariant base zachowuje krótkie przykłady składni z instrukcji. Skrypt korzysta z 6 przypadków rozwojowych. Do odtworzenia parsera dokumentacyjnego służy rules. Interfejs aplikacji zawiera też prosty parser szyn.
