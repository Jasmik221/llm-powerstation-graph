from __future__ import annotations

from ollama import Client

from .models import NetworkGraph


SYSTEM_PROMPT = """
Jesteś ekstraktorem informacji o sieci elektroenergetycznej.

Zasady:
1. Wydobywaj wyłącznie informacje jawnie podane w tekście.
2. Nie uzupełniaj brakujących wartości.
3. Nie twórz elementów, których nie ma w opisie.
4. Zachowuj identyfikatory dokładnie w postaci występującej w tekście.
5. Zwróć wynik zgodny z przekazanym schematem JSON.
6. Jeśli danego rodzaju elementów nie ma, zwróć pustą listę.
7. Napięcie zapisuj w kV, długość w km, a moc czynną w MW.
"""


def extract_with_ollama(
    text: str,
    model: str = "qwen3:8b",
) -> NetworkGraph:
    if not text.strip():
        raise ValueError("Opis jest pusty.")

    client = Client(host="http://127.0.0.1:11434")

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
        format=NetworkGraph.model_json_schema(),
        options={
            "temperature": 0,
            "seed": 42,
        },
        think=False,
    )

    return NetworkGraph.model_validate_json(response.message.content)