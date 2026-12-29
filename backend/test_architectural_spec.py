from utils.architectural_spec_v1 import (
    validate_architectural_spec,
    split_architectural_spec,
)


spec = {
    "plot": {
        "width": 40,
        "length": 50,
        "unit": "ft",
    },

    "house_type": "3BHK",

    "rooms": [
        {
            "id": "living_1",
            "type": "LivingRoom",
            "size": "large",
        },

        {
            "id": "master_1",
            "type": "MasterRoom",
            "size": "large",
        },

        {
            "id": "attached_bath_1",
            "type": "Bathroom",
            "size": "small",
            "attached_to": "master_1",
        },

        {
            "id": "common_1",
            "type": "CommonRoom",
            "size": "medium",
        },

        {
            "id": "common_2",
            "type": "CommonRoom",
            "size": "medium",
        },

        {
            "id": "common_bath_1",
            "type": "Bathroom",
            "size": "small",
        },

        {
            "id": "kitchen_1",
            "type": "Kitchen",
            "size": "medium",
        },

        {
            "id": "dining_1",
            "type": "DiningRoom",
            "size": "medium",
        },

        {
            "id": "pooja_1",
            "type": "PoojaRoom",
            "size": "small",
        },

        {
            "id": "balcony_1",
            "type": "Balcony",
            "size": "small",
            "attached_to": "living_1",
        },

        {
            "id": "parking_1",
            "type": "Parking",
            "size": "large",
        },
    ],

    "relationships": [
        {
            "room_a": "living_1",
            "relation": "central",
            "room_b": None,
        },

        {
            "room_a": "master_1",
            "relation": "access",
            "room_b": "attached_bath_1",
        },

        {
            "room_a": "dining_1",
            "relation": "near",
            "room_b": "kitchen_1",
        },

        {
            "room_a": "balcony_1",
            "relation": "connected",
            "room_b": "living_1",
        },
    ],
}


validation = validate_architectural_spec(
    spec
)

print()
print("=" * 60)
print("ARCHITECTURAL SPECIFICATION TEST")
print("=" * 60)

print(
    "Valid:",
    validation["valid"]
)

print(
    "Errors:",
    validation["errors"]
)

print(
    "Warnings:",
    validation["warnings"]
)


split = split_architectural_spec(
    spec
)

print()
print("Plot:")
print(split["plot"])

print()
print("Rooms sent to trained V2.1:")

for room in split["model_spec"]["rooms"]:
    print(
        " ",
        room["id"],
        "->",
        room["type"]
    )


print()
print("Architectural-only spaces:")

for room in split["architectural_rooms"]:
    print(
        " ",
        room["id"],
        "->",
        room["type"]
    )


print()
print(
    "V2.1 room count:",
    len(
        split[
            "model_spec"
        ]["rooms"]
    )
)

print(
    "Architectural-only count:",
    len(
        split[
            "architectural_rooms"
        ]
    )
)

print()
print("=" * 60)

if validation["valid"]:
    print(
        "ARCHITECTURAL SPECIFICATION V1: PASS"
    )
else:
    print(
        "ARCHITECTURAL SPECIFICATION V1: FAIL"
    )

print("=" * 60)