# Prototyp grafu infrastruktury energetycznej

EnergyGraph wymaga Pythona 3.11 lub nowszego. Aplikacja obsługuje parser regułowy i lokalny model Qwen3 8B. Przykłady są syntetyczne.

## Uruchomienie

W PowerShell, w katalogu `prototyp`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m energy_graph przyklad.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Interfejs webowy

Po instalacji pakietu uruchom lokalny widok:

```powershell
.\.venv\Scripts\python.exe -m energy_graph.web
```

Otwórz `http://127.0.0.1:8000`, wybierz metodę i kliknij „Wstaw przykład”, a następnie „Przetwórz opis”. Jeśli środowisko jest poziom wyżej, użyj `..\.venv\Scripts\python.exe -m energy_graph.web`.

Tryb Qwen korzysta z Ollamy na 127.0.0.1:11434. Uruchom aplikację Ollama lub polecenie `ollama serve`. Model można pobrać przez `ollama pull qwen3:8b`. Cytaty dotyczą trybu Qwen. Czas obejmuje ekstrakcję i walidację po stronie serwera.

Dokumentacja FastAPI jest dostępna pod adresem `http://127.0.0.1:8000/docs`. Endpoint POST /api/parse przyjmuje pola `description` i `method` (domyślnie `regex` lub `qwen`).

Obsługiwane zdania parsera Regex:

```text
Szyna B1 ma napięcie 110 kV.
Szyna B1 jest połączona linią L1 z szyną B2 o długości 10 km.
Do szyny B2 podłączono odbiór O1 o mocy 20 MW.
```

Szyny muszą być zdefiniowane osobnymi zdaniami. Parser odrzuca nieznane zdania, duplikaty identyfikatorów i relacje do nieistniejących szyn. Właściwości liczbowe mają jednostki w nazwach pól (`vn_kv`, `length_km`, `p_mw`).

## Kolejny etap

Dodać ręczną korektę, zatwierdzanie i zapis grafów w Neo4j.
