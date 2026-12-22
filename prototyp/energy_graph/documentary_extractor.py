from __future__ import annotations
from ollama import Client

from .extraction_models import (
    DocumentaryGraph,
    Evidence,
    EvidenceStatus,
)


SYSTEM_PROMPT = """
Jesteś ekstraktorem informacji o infrastrukturze elektroenergetycznej.

Tworzysz graf dokumentacyjny, który ma przedstawiać wyłącznie informacje
obecne w przekazanym tekście.

Dozwolone typy encji:
- Station
- PowerSource
- Bus
- Line
- Transformer
- Generator
- Load

Dozwolone relacje i ich kierunki:
- Station -[CONTAINS]-> Bus
- Station -[CONTAINS]-> Transformer
- Station -[CONTAINS]-> Load
- Station -[CONTAINS]-> Generator
- PowerSource -[SUPPLIES]-> Station
- PowerSource -[SUPPLIES]-> Bus
- Generator -[SUPPLIES]-> Station
- Generator -[SUPPLIES]-> Bus
- Line -[CONNECTS]-> Station
- Line -[CONNECTS]-> Bus
- Load -[CONNECTED_TO]-> Bus
- Load -[CONNECTED_TO]-> Station
- Transformer -[CONNECTED_TO]-> Bus

Zasady:
1. Nie twórz encji ani relacji, których nie ma w tekście.
2. Nie uzupełniaj brakujących parametrów wiedzą ogólną.
3. Każda encja i relacja musi zawierać dokładny cytat z tekstu.
4. Cytat nie może być parafrazą.
5. Informacje podane bezpośrednio oznacz jako EXPLICIT.
6. Nie używaj statusu INFERRED, jeśli nie jest to konieczne.
7. Jeśli tekst zawiera oznaczenie, na przykład B1, L1 albo T1,
   wykorzystaj je jako id.
8. Jeśli element nie ma oznaczenia, utwórz czytelny identyfikator,
   na przykład station_alfa albo source_z1.
9. Linia jest encją. Dla każdego jej końca utwórz osobną relację
   Line -[CONNECTS]-> Station albo Bus.
10. Parametry liczbowe zapisuj w attributes z jednostką w nazwie pola,
    na przykład voltage_kv, length_km albo power_mw.
11. Zwróć wyłącznie dane zgodne z przekazanym schematem JSON.
12. Źródło zasilania nigdy nie jest elementem zawartym w stacji.
13. Nie twórz relacji Station -[CONTAINS]-> PowerSource.
14. Zdanie „stacja X jest zasilana ze źródła Y” zawsze oznacza
    PowerSource Y -[SUPPLIES]-> Station X.
15. Kierunek relacji SUPPLIES prowadzi od źródła zasilania
    do zasilanej stacji albo szyny.
    16. Pole evidence.quote musi zawierać całe zdanie źródłowe,
    skopiowane znak po znaku.
17. Nie skracaj zdania i nie usuwaj z niego żadnych wyrazów.
18. Nie wstawiaj kropki w miejscu, w którym zdanie źródłowe
    jeszcze się nie kończy.
19. Jeżeli jedno zdanie jest dowodem dla kilku encji lub relacji,
    użyj tego samego pełnego zdania jako cytatu dla każdego elementu.
20. Przykład: jeśli tekst brzmi
    „W stacji Alfa znajduje się szyna B1 oraz transformator T1.”,
    to zarówno dla B1, jak i T1 evidence.quote musi mieć dokładnie
    wartość:
    „W stacji Alfa znajduje się szyna B1 oraz transformator T1.”
21. Wartości voltage_kv, length_km, power_mw,
    reactive_power_mvar i rated_power_mva zapisuj jako liczby JSON,
    bez cudzysłowów.
22. Poprawny zapis to "voltage_kv": 110.0.
23. Niepoprawny zapis to "voltage_kv": "110".   
"""


def _normalize_text(value: str) -> str:
    return " ".join(value.casefold().split())


def _validate_evidence(
    evidence: Evidence,
    source_text: str,
) -> None:
    if evidence.status != EvidenceStatus.EXPLICIT:
        return

    normalized_source = _normalize_text(source_text)
    normalized_quote = _normalize_text(evidence.quote)

    if not normalized_quote or normalized_quote not in normalized_source:
        raise ValueError(
            "Cytat dowodowy nie występuje w tekście źródłowym: "
            f"{evidence.quote!r}"
        )


def extract_documentary_json(
    text: str,
    model: str = "qwen3:8b",
) -> str:
    if not text.strip():
        raise ValueError("Opis jest pusty.")

    client = Client(host="http://127.0.0.1:11434", timeout=300, trust_env=False)

    response = client.chat(
        model=model,
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": text,
            },
        ],
        format=DocumentaryGraph.model_json_schema(),
        options={
            "temperature": 0,
            "seed": 42,
        },
        think=False,
    )

    return response.message.content or ""


def extract_documentary_graph(
    text: str,
    model: str = "qwen3:8b",
) -> DocumentaryGraph:
    raw_output = extract_documentary_json(text, model)

    graph = DocumentaryGraph.model_validate_json(raw_output or "")

    for entity in graph.entities:
        _validate_evidence(entity.evidence, text)

    for relationship in graph.relationships:
        _validate_evidence(relationship.evidence, text)

    return graph
