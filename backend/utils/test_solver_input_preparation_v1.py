
import json

from copy import deepcopy

from utils.architectural_spec_v2 import (
    validate_architectural_spec_v2,
)

from utils.spatial_constraint_solver_v1 import (
    prepare_solver_inputs,
    prepare_solver_inputs_from_raw_spec,
    prepare_solver_relationship,
    prepare_solver_area_summary,
)


print("\n===== SOLVER INPUT PREPARATION TESTS =====")


# ==========================================
# 1. Sample architectural specification
# ==========================================

raw_spec = {
    "plot": {
        "width": 40,
        "length": 60,
        "unit": "ft",
        "facing": "east",
    },

    "building": {
        "total_floors": 1,
        "floor_level": 0,
    },

    "house_type": "2BHK",

    "rooms": [
        {
            "id": "living_1",
            "type": "LivingRoom",
            "size": "large",
        },
        {
            "id": "master_1",
            "type": "MasterRoom",
            "dimensions": {
                "width": 12,
                "length": 14,
                "unit": "ft",
                "mode": "exact",
            },
        },
        {
            "id": "common_1",
            "type": "CommonRoom",
        },
        {
            "id": "bathroom_1",
            "type": "Bathroom",
            "attached_to": "master_1",
        },
        {
            "id": "kitchen_1",
            "type": "Kitchen",
            "dimensions": {
                "width": 9,
                "unit": "ft",
                "mode": "minimum",
            },
        },
        {
            "id": "dining_1",
            "type": "DiningRoom",
        },
        {
            "id": "parking_1",
            "type": "Parking",
        },
        {
            "id": "garden_1",
            "type": "Garden",
            "area": {
                "value": 120,
                "unit": "sqft",
                "mode": "minimum",
            },
        },
    ],

    "relationships": [
        {
            "type": "left_of",
            "source": "kitchen_1",
            "target": "dining_1",
        },
        {
            "type": "located_in",
            "source": "parking_1",
            "location": "front",
        },
        {
            "type": "located_in",
            "source": "garden_1",
            "location": "northeast",
        },
        {
            "type": "near",
            "source": "kitchen_1",
            "target": "dining_1",
            "distance": 5,
            "unit": "ft",
            "priority": "soft",
            "weight": 7,
        },
    ],
}


original_spec = deepcopy(raw_spec)

prepared = prepare_solver_inputs_from_raw_spec(
    raw_spec
)

room_lookup = {
    room["id"]: room
    for room in prepared["rooms"]
}


# ==========================================
# Test 1: Solver configuration
# ==========================================

assert prepared["solver_version"] == "1.0"

assert prepared["unit"] == "inch"

assert prepared["area_unit"] == "square_inch"

print("Test 1: Solver configuration - PASS")


# ==========================================
# Test 2: Plot preparation
# ==========================================

assert prepared["plot"]["width"] == 480

assert prepared["plot"]["length"] == 720

assert prepared["plot"]["facing"] == "east"

print("Test 2: Plot preparation - PASS")


# ==========================================
# Test 3: Room count preservation
# ==========================================

assert len(prepared["rooms"]) == 8

assert prepared["summary"]["total_rooms"] == 8

print("Test 3: Room count preservation - PASS")


# ==========================================
# Test 4: Learned room separation
# ==========================================

assert len(prepared["learned_room_ids"]) == 6

assert "master_1" in prepared["learned_room_ids"]

assert "garden_1" not in prepared["learned_room_ids"]

print("Test 4: Learned room separation - PASS")


# ==========================================
# Test 5: Architectural space separation
# ==========================================

assert set(
    prepared["architectural_room_ids"]
) == {
    "parking_1",
    "garden_1",
}

print("Test 5: Architectural space separation - PASS")


# ==========================================
# Test 6: Outdoor space identification
# ==========================================

assert room_lookup["garden_1"]["is_outdoor_space"]

assert room_lookup["parking_1"]["is_outdoor_space"]

assert not room_lookup["living_1"]["is_outdoor_space"]

print("Test 6: Outdoor space identification - PASS")


# ==========================================
# Test 7: Exact master dimensions
# ==========================================

master = room_lookup["master_1"]["bounds"]

assert master["min_width"] == 144

assert master["max_width"] == 144

assert master["min_length"] == 168

assert master["max_length"] == 168

print("Test 7: Exact master dimensions - PASS")


# ==========================================
# Test 8: Minimum kitchen width
# ==========================================

kitchen = room_lookup["kitchen_1"]["bounds"]

assert kitchen["min_width"] == 108

print("Test 8: Minimum kitchen width - PASS")


# ==========================================
# Test 9: Minimum garden area
# ==========================================

garden = room_lookup["garden_1"]["bounds"]

assert garden["min_area"] == 17280

print("Test 9: Minimum garden area - PASS")


# ==========================================
# Test 10: Relationship separation
# ==========================================

assert len(
    prepared["relationships"]["hard"]
) == 3

assert len(
    prepared["relationships"]["soft"]
) == 1

print("Test 10: Relationship separation - PASS")


# ==========================================
# Test 11: Distance conversion
# ==========================================

near = prepared["relationships"]["soft"][0]

assert near["type"] == "near"

assert near["distance"] == 60

assert near["distance_unit"] == "inch"

assert near["weight"] == 7

print("Test 11: Distance conversion - PASS")


# ==========================================
# Test 12: Geographic location preservation
# ==========================================

garden_location = next(
    relationship
    for relationship in prepared["relationships"]["hard"]
    if relationship["source"] == "garden_1"
)

assert garden_location["location"] == "front_right"

print("Test 12: Geographic location - PASS")


# ==========================================
# Test 13: Attachment preparation
# ==========================================

assert len(prepared["attachments"]) == 1

attachment = prepared["attachments"][0]

assert attachment["source"] == "bathroom_1"

assert attachment["target"] == "master_1"

assert attachment["priority"] == "hard"

assert attachment["min_shared_boundary"] == 36

assert attachment["requires_direct_access"]

assert len(attachment["allowed_sides"]) == 4

print("Test 13: Attachment preparation - PASS")


# ==========================================
# Test 14: Area summary
# ==========================================

area = prepared["area_summary"]

assert area["plot_area_sqft"] == 2400

assert area["total_min_area"] <= area["plot_area"]

assert (
    area["indoor_preferred_area"]
    + area["outdoor_preferred_area"]
    == area["total_preferred_area"]
)

print("Test 14: Area summary - PASS")


# ==========================================
# Test 15: Warning preservation
# ==========================================

assert any(
    "DiningRoom" in warning
    for warning in prepared["warnings"]
)

print("Test 15: Warning preservation - PASS")


# ==========================================
# Test 16: Original input preservation
# ==========================================

assert raw_spec == original_spec

print("Test 16: Original input preservation - PASS")


# ==========================================
# Test 17: Validated specification entry point
# ==========================================

validated = validate_architectural_spec_v2(
    raw_spec
)

direct = prepare_solver_inputs(validated)

assert direct == prepared

print("Test 17: Validated spec entry point - PASS")


# ==========================================
# Test 18: Reject unvalidated input
# ==========================================

try:

    prepare_solver_inputs(raw_spec)

except ValueError:

    pass

else:

    raise AssertionError(
        "Unvalidated specification accepted."
    )

print("Test 18: Unvalidated input rejection - PASS")


# ==========================================
# Test 19: Conservative distance rounding
# ==========================================

near = prepare_solver_relationship({
    "type": "near",
    "distance_ft": 10.1,
    "priority": "hard",
})

far = prepare_solver_relationship({
    "type": "far_from",
    "distance_ft": 10.1,
    "priority": "hard",
})

assert near["distance"] == 121

assert far["distance"] == 122

print("Test 19: Distance rounding - PASS")


# ==========================================
# Test 20: Mandatory area conflict
# ==========================================

invalid_rooms = deepcopy(prepared["rooms"])

invalid_rooms[0]["bounds"]["min_area"] = (
    prepared["plot"]["area"] + 1
)

try:

    prepare_solver_area_summary(
        invalid_rooms,
        prepared["plot"],
    )

except ValueError:

    pass

else:

    raise AssertionError(
        "Mandatory area conflict accepted."
    )

print("Test 20: Mandatory area conflict - PASS")


# ==========================================
# Test 21: Preferred area overflow warning
# ==========================================

flexible_rooms = deepcopy(prepared["rooms"])

flexible_rooms[0]["bounds"]["preferred_area"] = (
    prepared["plot"]["area"] + 1
)

summary = prepare_solver_area_summary(
    flexible_rooms,
    prepared["plot"],
)

assert len(summary["warnings"]) > 0

print("Test 21: Preferred area overflow - PASS")


# ==========================================
# Test 22: JSON serialization
# ==========================================

serialized = json.dumps(prepared)

assert json.loads(serialized) == prepared

print("Test 22: JSON serialization - PASS")


# ==========================================
# Display prepared input summary
# ==========================================

print("\n===== SOLVER INPUT SUMMARY =====")

print(json.dumps(
    prepared["summary"],
    indent=4,
))

print("\n===== PREPARED ROOM DIMENSIONS =====")

for room in prepared["rooms"]:

    bounds = room["bounds"]

    print(
        f"{room['id']} | "
        f"{room['type']} | "
        f"Preferred: "
        f"{bounds['preferred_width'] / 12:.2f} x "
        f"{bounds['preferred_length'] / 12:.2f} ft"
    )

print("\n===== AREA SUMMARY =====")

print(json.dumps(
    prepared["area_summary"],
    indent=4,
))

print("\n===== WARNINGS =====")

for warning in prepared["warnings"]:

    print("-", warning)

print("\nAll solver input preparation tests passed!")
