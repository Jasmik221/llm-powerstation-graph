from pathlib import Path

from energy_graph.documentary_extractor import (
    extract_documentary_graph,
)


def main() -> None:
    text = Path(
        "przyklad_dokumentacyjny.txt"
    ).read_text(encoding="utf-8")

    graph = extract_documentary_graph(text)

    print("=== GRAF DOKUMENTACYJNY ===")
    print(graph.model_dump_json(indent=2))

    print("\n=== PODSUMOWANIE ===")
    print(f"Liczba encji: {len(graph.entities)}")
    print(f"Liczba relacji: {len(graph.relationships)}")

    print("\nEncje:")
    for entity in graph.entities:
        print(
            f"- {entity.id}: {entity.type} "
            f"({entity.name})"
        )

    print("\nRelacje:")
    for relationship in graph.relationships:
        print(
            f"- {relationship.source} "
            f"-[{relationship.type}]-> "
            f"{relationship.target}"
        )


if __name__ == "__main__":
    main()