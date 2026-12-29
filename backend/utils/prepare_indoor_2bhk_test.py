
import json
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]

SOURCE = (
    BACKEND
    / "generated"
    / "diverse_prompt_tests_v2"
    / "test_20261130_174556_198906"
    / "raw_architectural_spec.json"
)

OUTPUT = (
    BACKEND
    / "generated"
    / "indoor_2bhk_test_spec.json"
)

with SOURCE.open("r", encoding="utf-8") as file:
    spec = json.load(file)

# Identify outdoor rooms to remove
removed_ids = {
    room["id"]
    for room in spec["rooms"]
    if room["type"] in {"Parking", "Garden"}
}

# Preserve all indoor rooms
spec["rooms"] = [
    room
    for room in spec["rooms"]
    if room["id"] not in removed_ids
]

# Remove relationships involving outdoor rooms
def references_removed_room(relationship):
    references = [
        relationship.get("source"),
        relationship.get("target"),
    ]

    references.extend(
        relationship.get("targets") or []
    )

    references.extend(
        relationship.get("rooms") or []
    )

    return any(
        room_id in removed_ids
        for room_id in references
    )


spec["relationships"] = [
    relationship
    for relationship in spec["relationships"]
    if not references_removed_room(relationship)
]

# Save the new specification
OUTPUT.parent.mkdir(parents=True, exist_ok=True)

with OUTPUT.open("w", encoding="utf-8") as file:
    json.dump(spec, file, indent=4)

print("Indoor 2BHK specification created successfully.")
print("Removed rooms:", sorted(removed_ids))
print("Remaining rooms:", len(spec["rooms"]))
print("Remaining relationships:", len(spec["relationships"]))
print("Output:", OUTPUT)
