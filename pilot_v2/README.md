# Grafy dokumentacyjne PSE • V2

Zbiór rozwojowy do weryfikacji przez autora. Zawiera 6 opisów, 20 obiektów i 13 relacji. Wzorce V1 (12 obiektów, 5 relacji) pozostają w oddzielnym katalogu. Nigdy nie oceniaj odpowiedzi V1 na podstawie dłuższego opisu V2.

| Fragment | Obiekty | Relacje | Decyzja anotacyjna |
|---|---:|---:|---|
| [LitPol Link](dev-pse-litpol-v2.json) | 3 | 2 | Jedna linia dwutorowa, dwa końce. |
| [SwePol Link](dev-pse-swepol-v2.json) | 3 | 2 | 600 MW, długość większa niż 250 km. |
| [Dobrzeń](dev-pse-dobrzen-v2.json) | 2 | 1 | Planowana linia przyłączana do istniejącej. Obie mają niepełne dane o końcach (T02). |
| [Łomża](dev-pse-lomza-v2.json) | 6 | 4 | Dwa odcinki opisane jako wprowadzone do Łomży. Ołtarzew jest wymieniony chronologicznie. Przyszłe przyłączenie Ełk-Bis pozostaje poza granicą fragmentu. |
| [Połaniec](dev-pse-polaniec-v2.json) | 4 | 3 | Stacja zawiera AT3. Kabel łączy AT3 i rozdzielnię. Cztery poziomy napięcia stacji pozostają w cytacie. |
| [Jamki](dev-pse-jamki-v2.json) | 2 | 1 | Stacja 220/110 kV i planowany AT3 275 MVA. |

Każdy JSON zawiera źródło PSE, tekst, uwagi, wzorzec z cytatami i wynik walidacji. Wielokropek w nawiasie kwadratowym oznacza pominięcie tekstu. Źródła PSE opisują stan w chwili publikacji. Plany nie potwierdzają uruchomienia urządzeń.

## Kontrakt

- [Schemat JSON](schema.json) definiuje 8 typów obiektów i pola. [Lista 17 trójek](patterns.json) ogranicza kierunki i typy połączeń. Dodatkowe reguły sprawdza kod Pydantic oraz validation.py.
- CONNECTS prowadzi od linii do stacji, szyny, transformatora, rozdzielni lub innej linii. Dla wpięcia kierunek prowadzi od przyłączanej do docelowej. Nie oznacza kierunku przepływu. Każda linia z mniej niż dwoma znanymi końcami otrzymuje ostrzeżenie.
- [Parametry](parameters.json) są oceniane po dopasowaniu obiektu. W V2 mierzymy też atrybut planned na relacjach. planned=true oznacza plan. Brak znacznika nie dowodzi pracy urządzenia.
- power_mw oznacza moc czynną, rated_power_mva moc znamionową pozorną. hv_kv i lv_kv oznaczają dwa podane poziomy napięcia. circuits to dodatnia całkowita liczba torów. length_qualifier przyjmuje approx (około) albo gt (ponad).
- [Prompt](system.txt) i [indeks](index.json) eksportuje polecenie python eksport_v2.py uruchomione z katalogu prototyp. W aplikacji wybierz Eksperymenty i wersję zbioru. Domyślna wersja interfejsu to V2. Dla kompatybilności samo GET /api/experiments zwraca V1, a GET /api/experiments?version=v2 zwraca V2.

