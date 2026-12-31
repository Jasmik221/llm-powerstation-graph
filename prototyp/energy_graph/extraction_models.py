from __future__ import annotations

from enum import StrEnum

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator,
)

class EntityType(StrEnum):
    SWITCHGEAR = "Switchgear"
    STATION = "Station"
    POWER_SOURCE = "PowerSource"
    BUS = "Bus"
    LINE = "Line"
    TRANSFORMER = "Transformer"
    GENERATOR = "Generator"
    LOAD = "Load"


class RelationshipType(StrEnum):
    CONTAINS = "CONTAINS"
    SUPPLIES = "SUPPLIES"
    CONNECTS = "CONNECTS"
    CONNECTED_TO = "CONNECTED_TO"


class EvidenceStatus(StrEnum):
    EXPLICIT = "EXPLICIT"
    INFERRED = "INFERRED"


class Evidence(BaseModel):
    source_id: str = Field(default="input", min_length=1)
    quote: str = Field(min_length=1)
    status: EvidenceStatus = EvidenceStatus.EXPLICIT
    reason: str | None = None

    @model_validator(mode="after")
    def require_reason_for_inference(self) -> Evidence:
        if self.status == EvidenceStatus.INFERRED and not self.reason:
            raise ValueError(
                "Informacja wywnioskowana musi zawierać uzasadnienie."
            )
        return self


AttributeValue = str | int | float | bool | None

NUMERIC_ATTRIBUTES = {
    "hv_kv", "lv_kv", "circuits",
    "voltage_kv",
    "length_km",
    "power_mw",
    "reactive_power_mvar",
    "rated_power_mva",
}


def validate_attribute_values(
    attributes: dict[str, AttributeValue],
) -> dict[str, AttributeValue]:
    for name, value in attributes.items():
        if name not in NUMERIC_ATTRIBUTES or value is None:
            continue

        if isinstance(value, bool) or not isinstance(
            value,
            (int, float),
        ):
            raise ValueError(
                f"Atrybut {name} musi być liczbą, "
                f"a otrzymano {value!r}."
            )

    if "planned" in attributes and not isinstance(attributes["planned"], bool):
        raise ValueError("planned wymaga true lub false.")
    if "length_qualifier" in attributes and (
        attributes["length_qualifier"] not in ("approx", "gt")
        or attributes.get("length_km") is None
    ):
        raise ValueError("Podaj length_km oraz kwalifikator approx lub gt.")
    return attributes


class ExtractedEntity(BaseModel):
    id: str = Field(min_length=1)
    type: EntityType
    name: str = Field(min_length=1)
    attributes: dict[str, AttributeValue] = Field(
        default_factory=dict
    )
    evidence: Evidence

    @field_validator("attributes")
    @classmethod
    def check_attribute_values(
        cls,
        attributes: dict[str, AttributeValue],
    ) -> dict[str, AttributeValue]:
        return validate_attribute_values(attributes)

class ExtractedRelationship(BaseModel):
    type: RelationshipType
    source: str = Field(min_length=1)
    target: str = Field(min_length=1)
    attributes: dict[str, AttributeValue] = Field(default_factory=dict)
    evidence: Evidence

    @field_validator("attributes")
    @classmethod
    def check_attribute_values(
        cls,
        attributes: dict[str, AttributeValue],
    ) -> dict[str, AttributeValue]:
        return validate_attribute_values(attributes)


V1_PATTERNS = {
    (
        EntityType.STATION,
        RelationshipType.CONTAINS,
        EntityType.BUS,
    ),
    (
        EntityType.STATION,
        RelationshipType.CONTAINS,
        EntityType.TRANSFORMER,
    ),
    (
        EntityType.STATION,
        RelationshipType.CONTAINS,
        EntityType.LOAD,
    ),
    (
        EntityType.STATION,
        RelationshipType.CONTAINS,
        EntityType.GENERATOR,
    ),
    (
        EntityType.POWER_SOURCE,
        RelationshipType.SUPPLIES,
        EntityType.STATION,
    ),
    (
        EntityType.POWER_SOURCE,
        RelationshipType.SUPPLIES,
        EntityType.BUS,
    ),
    (
        EntityType.GENERATOR,
        RelationshipType.SUPPLIES,
        EntityType.STATION,
    ),
    (
        EntityType.GENERATOR,
        RelationshipType.SUPPLIES,
        EntityType.BUS,
    ),
    (
        EntityType.LINE,
        RelationshipType.CONNECTS,
        EntityType.STATION,
    ),
    (
        EntityType.LINE,
        RelationshipType.CONNECTS,
        EntityType.BUS,
    ),
    (
        EntityType.LOAD,
        RelationshipType.CONNECTED_TO,
        EntityType.BUS,
    ),
    (
        EntityType.LOAD,
        RelationshipType.CONNECTED_TO,
        EntityType.STATION,
    ),
    (
        EntityType.TRANSFORMER,
        RelationshipType.CONNECTED_TO,
        EntityType.BUS,
    ),
}


ALLOWED_PATTERNS = V1_PATTERNS | {
    (EntityType.LINE, RelationshipType.CONNECTS, EntityType.LINE),
    (EntityType.LINE, RelationshipType.CONNECTS, EntityType.TRANSFORMER),
    (EntityType.LINE, RelationshipType.CONNECTS, EntityType.SWITCHGEAR),
    (EntityType.STATION, RelationshipType.CONTAINS, EntityType.SWITCHGEAR),
}


class DocumentaryGraph(BaseModel):
    entities: list[ExtractedEntity]
    relationships: list[ExtractedRelationship]

    @model_validator(mode="after")
    def validate_graph(self) -> DocumentaryGraph:
        entity_ids = [entity.id for entity in self.entities]

        if len(entity_ids) != len(set(entity_ids)):
            raise ValueError(
                "Identyfikatory encji w grafie muszą być unikalne."
            )

        entities_by_id = {
            entity.id: entity
            for entity in self.entities
        }

        for relationship in self.relationships:
            if relationship.source not in entities_by_id:
                raise ValueError(
                    f"Relacja {relationship.type} wskazuje "
                    f"nieistniejące źródło {relationship.source}."
                )

            if relationship.target not in entities_by_id:
                raise ValueError(
                    f"Relacja {relationship.type} wskazuje "
                    f"nieistniejący cel {relationship.target}."
                )

            if relationship.source == relationship.target:
                raise ValueError(
                    f"Relacja {relationship.type} nie może łączyć "
                    "elementu z nim samym."
                )

            source_type = entities_by_id[relationship.source].type
            target_type = entities_by_id[relationship.target].type

            pattern = (
                source_type,
                relationship.type,
                target_type,
            )

            if pattern not in ALLOWED_PATTERNS:
                raise ValueError(
                    "Niedozwolony wzorzec relacji: "
                    f"{source_type} -[{relationship.type}]-> "
                    f"{target_type}."
                )

        return self