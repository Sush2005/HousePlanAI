
from copy import deepcopy

from utils.architectural_spec_v2 import (
    encode_model_room_type,
    convert_to_model_room,
    split_architectural_spec_v2,
    prepare_houseplan_inputs_v2,
)

print("\n===== MILESTONE 7 TESTS =====")


# BASE SPECIFICATION

base_spec = {
    "plot": {
        "width": 40,
        "length": 60,
        "unit": "ft",
        "facing": "east",
    },

    "house_type": "2BHK",

    "rooms": [
        {
            "id": "living_1",
            "type": "LivingRoom",
        },
        {
            "id": "master_1",
            "type": "MasterRoom",
            "size": "large",
            "dimensions": {
                "width": 12,
                "length": 14,
                "mode": "exact",
            },
        },
        {
            "id": "bedroom_1",
            "type": "CommonRoom",
        },
        {
            "id": "kitchen_1",
            "type": "Kitchen",
        },
        {
            "id": "bathroom_1",
            "type": "Bathroom",
            "attached_to": "master_1",
        },
        {
            "id": "dining_1",
            "type": "DiningRoom",
        },
        {
            "id": "pooja_1",
            "type": "PoojaRoom",
        },
        {
            "id": "parking_1",
            "type": "Parking",
        },
        {
            "id": "garden_1",
            "type": "Garden",
            "attached_to": "living_1",
        },
    ],

    "relationships": [
        {
            "type": "near",
            "source": "kitchen_1",
            "target": "dining_1",
        },
        {
            "type": "left_of",
            "source": "kitchen_1",
            "target": "dining_1",
        },
        {
            "type": "near",
            "source": "garden_1",
            "target": "living_1",
        },
        {
            "type": "located_in",
            "source": "parking_1",
            "location": "front",
        },
        {
            "type": "central",
            "source": "living_1",
        },
    ],
}


# TEST 1: Original model encoding

encoding = encode_model_room_type("Kitchen")

assert len(encoding) == 8

assert encoding[2] == 1.0

assert sum(encoding) == 1.0

print("\nKitchen encoding:")
print(encoding)


# TEST 2: Balcony index preserved

encoding = encode_model_room_type("Balcony")

assert encoding[5] == 1.0

print("\nBalcony encoding preserved:")
print(encoding)


# TEST 3: Dining index unchanged

encoding = encode_model_room_type("DiningRoom")

assert encoding[6] == 1.0

print("\nDiningRoom encoding preserved:")
print(encoding)


# TEST 4: Unsupported model encoding

try:

    encode_model_room_type("Garden")

except ValueError as e:

    print("\nGarden encoding correctly rejected:")
    print(e)

else:

    raise AssertionError(
        "Garden was incorrectly encoded."
    )


# TEST 5: Complete input preparation

result = prepare_houseplan_inputs_v2(base_spec)

assert result["summary"]["total_rooms"] == 9

assert result["summary"]["learned_room_count"] == 6

assert result["summary"][
    "architectural_space_count"
] == 3

print("\nRoom splitting summary:")
print(result["summary"])


# TEST 6: Model-compatible room types

model_rooms = result["model_spec"]["rooms"]

model_types = {
    room["type"]
    for room in model_rooms
}

assert "Garden" not in model_types

assert "Parking" not in model_types

assert "PoojaRoom" not in model_types

print("\nModel-compatible rooms:")

for room in model_rooms:
    print(room)


# TEST 7: Architectural spaces preserved

architectural_types = {
    room["type"]
    for room in result["architectural_spaces"]
}

assert architectural_types == {
    "Garden",
    "Parking",
    "PoojaRoom",
}

print("\nArchitectural spaces:")
print(architectural_types)


# TEST 8: Relationship filtering

model_relations = result[
    "model_spec"
]["relationships"]

assert len(model_relations) == 2

assert {
    relation["type"]
    for relation in model_relations
} == {"near", "central"}

print("\nModel relationships:")
print(model_relations)


# TEST 9: Deferred relationships

deferred = result["deferred_relationships"]

assert len(deferred) == 3

print("\nDeferred relationships:")

for relation in deferred:
    print(relation)


# TEST 10: Complete requirements preserved

complete_spec = result["complete_spec"]

assert len(complete_spec["rooms"]) == 9

assert len(
    complete_spec["relationships"]
) == 5

master = next(
    room for room in complete_spec["rooms"]
    if room["id"] == "master_1"
)

assert master["dimensions"]["width"] == 12

assert master["dimensions"]["length"] == 14

assert master["dimensions"]["priority"] == "hard"

print("\nComplete requirements preserved.")


# TEST 11: Default model size

living = next(
    room for room in model_rooms
    if room["id"] == "living_1"
)

assert living["size"] == "medium"

print("\nDefault model size:", living["size"])


# TEST 12: Attached bathroom preserved

bathroom = next(
    room for room in model_rooms
    if room["id"] == "bathroom_1"
)

assert bathroom["attached_to"] == "master_1"

print("\nBathroom attachment preserved.")


# TEST 13: Slot mapping

mapping = result["slot_mapping"]

assert mapping["active_room_count"] == 6

assert mapping["max_rooms"] == 12

assert mapping["vector_dim"] == 14

assert mapping["room_to_slot"]["living_1"] == 0

assert mapping["slot_to_room"][1] == "master_1"

assert mapping["room_mask"] == (
    [1] * 6 + [0] * 6
)

print("\nSlot mapping:")
print(mapping)


# TEST 14: Original specification unchanged

original = deepcopy(base_spec)

prepare_houseplan_inputs_v2(base_spec)

assert original == base_spec

print("\nOriginal specification unchanged.")


# TEST 15: Unvalidated specification rejected

try:

    split_architectural_spec_v2(base_spec)

except ValueError as e:

    print("\nUnvalidated specification rejected:")
    print(e)

else:

    raise AssertionError(
        "Unvalidated specification was accepted."
    )


# TEST 16: Restricted model room rejected

try:

    convert_to_model_room({
        "id": "balcony_1",
        "type": "Balcony",
    })

except ValueError as e:

    print("\nBalcony conversion correctly rejected:")
    print(e)

else:

    raise AssertionError(
        "Balcony was accepted for V2 generation."
    )


print("\nAll Milestone 7 tests passed successfully!")
