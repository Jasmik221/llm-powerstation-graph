# EnergyGraph — przegląd pilotażu

**[Rozszerzony zbiór V2](pilot_v2/README.md)** obejmuje 6 fragmentów, 20 obiektów i 13 relacji. Interfejs rozdziela wersje. Skrypt badanie.py używa V2 w trybach rules, base i few. Tryb verify, raport HTML i audyt CSV dotyczą oryginalnego V1.
Pilotaż obejmuje 6 fragmentów publikacji PSE i 18 odpowiedzi trzech modeli. To zbiór rozwojowy. Oceny w audycie przygotowała AI i wymagają sprawdzenia przez autora.

| Materiał | Gdzie zajrzeć |
|---|---|
| Kod i eksperymenty | [Aplikacja](prototyp/energy_graph) · [Skrypt porównawczy](prototyp/badanie.py) |
| Dane | [6 opisów](pilot) · [Grafy wzorcowe](pilot/gold) · [18 surowych odpowiedzi](pilot/raw) |
| Instrukcje dla modeli | [Prompt systemowy](pilot/system.txt) · [Schemat JSON](pilot/schema_v1.json) · [Relacje](pilot/patterns_v1.json) |
| Wyniki | [Archiwum](pilot/archive.json) · [Audyt](audyt.csv) · [Raport do otwarcia lokalnie](raport.html) |

Pobierz [ZIP tej gałęzi](https://github.com/Jasmik221/llm-powerstation-graph/archive/refs/heads/przeglad-pilotazu.zip) i rozpakuj. Otwórz raport.html w przeglądarce. Plik audyt.csv używa UTF-8 i średnika. Adresy PSE oczyszczono z parametrów przekierowań. Wersja v1 zachowuje oryginalne teksty i odpowiedzi. Wersja v2 działa w osobnym skrypcie badanie.py.

## PowerShell • Python 3.11 lub wyższy
Z katalogu zawierającego ten plik wykonaj:

    cd prototyp
    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -e .
    .\.venv\Scripts\python.exe -m unittest discover -s tests
    .\.venv\Scripts\python.exe badanie.py verify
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
* v2: uruchom Ollamę na localhost:11434. Poniżej przykład dla jednego modelu. Powtórz dla qwen3:8b, llama3.2:3b i planowanego qwen3:14b po sprawdzeniu zasobów. Skrypt zapisuje pliki wynikowe w prototyp/, kolejne wykonanie tego samego wariantu zastępuje jego poprzedni plik. Przerwanie lub timeout wymaga odnotowania w protokole.

    ollama pull qwen3:4b
    .\.venv\Scripts\python.exe badanie.py base --model qwen3:4b
    .\.venv\Scripts\python.exe badanie.py few --model qwen3:4b

Schemat V2 dopuszcza połączenie Line → Line. W few funkcja setup() dodaje dwie syntetyczne pary wejście–wynik. Wariant base zachowuje krótkie przykłady składni z instrukcji. Skrypt korzysta z 6 przypadków rozwojowych. Do odtworzenia parsera dokumentacyjnego służy rules. Interfejs aplikacji zawiera też prosty parser szyn.

