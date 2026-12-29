
import json

from utils.gemini_house_parser_v2 import (
    parse_house_prompt_v2,
)

print("\n===== MILESTONE 5: LIVE PIPELINE TEST =====")

prompt = """
Generate a 2BHK east-facing house on a
40 x 60 feet plot.

The master bedroom must be exactly
12 x 14 feet.

Provide an attached bathroom for the
master bedroom.

Place the kitchen in the northeast.

Include a dining room near the kitchen.

Provide car parking at the front and
a front garden of at least 120 square feet.
"""

print("\n===== USER PROMPT =====")
print(prompt)

print("\nProcessing prompt...")

result = parse_house_prompt_v2(prompt)

parser_response = result["parser_response"]
prepared_inputs = result["prepared_inputs"]

print("\n===== PARSER STATUS =====")
print(parser_response["status"])

assert parser_response["status"] == "success", (
    parser_response
)

assert prepared_inputs is not None

complete_spec = prepared_inputs["complete_spec"]

model_spec = prepared_inputs["model_spec"]

summary = prepared_inputs["summary"]

slot_mapping = prepared_inputs["slot_mapping"]


# ============================================================
# TEST 1: ARCHITECTURAL VALIDATION
# ============================================================

assert complete_spec["validation"]["success"]

print("\nTest 1: Architectural validation - PASS")


# ============================================================
# TEST 2: PLOT REQUIREMENTS
# ============================================================

assert complete_spec["plot"]["width"] == 40

assert complete_spec["plot"]["length"] == 60

assert complete_spec["plot"]["facing"] == "east"

print("Test 2: Plot requirements - PASS")


# ============================================================
# TEST 3: ROOM CLASSIFICATION
# ============================================================

rooms = complete_spec["rooms"]

room_lookup = {
    room["id"]: room
    for room in rooms
}

bedrooms = [
    room for room in rooms
    if room["type"] in {
        "MasterRoom",
        "CommonRoom"
    }
]

assert len(bedrooms) == 2

architectural_types = {
    room["type"]
    for room in prepared_inputs[
        "architectural_spaces"
    ]
}

assert architectural_types == {
    "Parking",
    "Garden"
}

assert all(
    room["type"] not in {
        "Parking",
        "Garden",
        "Balcony"
    }
    for room in model_spec["rooms"]
)

print("Test 3: Room classification - PASS")


# ============================================================
# TEST 4: MASTER BEDROOM REQUIREMENTS
# ============================================================

master = next(
    room for room in rooms
    if room["type"] == "MasterRoom"
)

dimensions = master["dimensions"]

assert dimensions["width"] == 12

assert dimensions["length"] == 14

assert dimensions["mode"] == "exact"

assert dimensions["priority"] == "hard"

assert any(
    room["type"] == "Bathroom"
    and room["attached_to"] == master["id"]
    for room in rooms
)

print("Test 4: Master bedroom requirements - PASS")


# ============================================================
# TEST 5: GARDEN AREA
# ============================================================

garden = next(
    room for room in rooms
    if room["type"] == "Garden"
)

assert garden["area"]["value"] == 120

assert garden["area"]["mode"] == "minimum"

assert garden["area"]["priority"] == "hard"

print("Test 5: Garden area - PASS")


# ============================================================
# TEST 6: SPATIAL RELATIONSHIPS
# ============================================================

relationships = complete_spec["relationships"]

def has_location(room_type, location):

    return any(
        relationship["type"] == "located_in"
        and room_lookup[
            relationship["source"]
        ]["type"] == room_type
        and relationship["location"] == location
        and relationship["priority"] == "hard"
        for relationship in relationships
    )

assert has_location(
    "Kitchen",
    "front_right"
)

assert has_location(
    "Parking",
    "front"
)

assert has_location(
    "Garden",
    "front"
)

assert any(
    relationship["type"] == "near"
    and {
        room_lookup[
            relationship["source"]
        ]["type"],
        room_lookup[
            relationship["target"]
        ]["type"]
    } == {"DiningRoom", "Kitchen"}
    for relationship in relationships
)

print("Test 6: Spatial relationships - PASS")


# ============================================================
# TEST 7: MODEL COMPATIBILITY
# ============================================================

assert slot_mapping["max_rooms"] == 12

assert slot_mapping["vector_dim"] == 14

assert len(slot_mapping["room_mask"]) == 12

assert sum(
    slot_mapping["room_mask"]
) == summary["learned_room_count"]

assert slot_mapping[
    "active_room_count"
] == len(model_spec["rooms"])

print("Test 7: Model compatibility - PASS")


# ============================================================
# FINAL SUMMARY
# ============================================================

print("\n===== PREPARED INPUT SUMMARY =====")

print(json.dumps(summary, indent=4))

print("\n===== ARCHITECTURAL VALIDATION =====")

print(
    json.dumps(
        complete_spec["validation"],
        indent=4
    )
)

print("\n===== ASSUMPTIONS =====")

print(
    json.dumps(
        parser_response["assumptions"],
        indent=4
    )
)

print("\nAll live Milestone 5 tests passed!")
