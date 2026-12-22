from pathlib import Path

from energy_graph.ollama_extractor import extract_with_ollama
from energy_graph.parser import parse_description


def main() -> None:
    text = Path("przyklad_swobodny.txt").read_text(encoding="utf-8")

    try:
        regex_graph = parse_description(text)
    except ValueError as error:
        regex_graph = None
        print("=== PARSER REGEXOWY ===")
        print(f"Parser nie rozpoznał opisu: {error}")

    ollama_graph = extract_with_ollama(text)

    if regex_graph is not None:
        print("=== PARSER REGEXOWY ===")
        print(regex_graph.model_dump_json(indent=2))

    print("\n=== OLLAMA QWEN3 8B ===")
    print(ollama_graph.model_dump_json(indent=2))


if __name__ == "__main__":
    main()