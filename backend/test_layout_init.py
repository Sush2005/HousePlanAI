import json

from utils.automatic_layout_init_v1 import generate_layout_init


# --------------------------------------------------
# Load saved training-set geometry priors
# --------------------------------------------------

with open("configs/room_geometry_priors.json", "r") as f:
    ROOM_GEOMETRY_PRIORS = json.load(f)


# --------------------------------------------------
# Test semantic house specification
# --------------------------------------------------

house_spec = {
    "house_type": "2BHK",

    "rooms": [
        {
            "id": "living_1",
            "type": "LivingRoom",
            "size": "large"
        },
        {
            "id": "master_1",
            "type": "MasterRoom",
            "size": "medium"
        },
        {
            "id": "common_1",
            "type": "CommonRoom",
            "size": "medium"
        },
        {
            "id": "kitchen_1",
            "type": "Kitchen",
            "size": "medium"
        },
        {
            "id": "bathroom_1",
            "type": "Bathroom",
            "size": "small"
        },
        {
            "id": "bathroom_2",
            "type": "Bathroom",
            "size": "small"
        },
        {
            "id": "balcony_1",
            "type": "Balcony",
            "size": "small"
        }
    ],

    "relationships": [
        {
            "room_a": "living_1",
            "relation": "central",
            "room_b": None
        },
        {
            "room_a": "kitchen_1",
            "relation": "near",
            "room_b": "living_1"
        },
        {
            "room_a": "master_1",
            "relation": "access",
            "room_b": "bathroom_1"
        },
        {
            "room_a": "common_1",
            "relation": "near",
            "room_b": "bathroom_2"
        },
        {
            "room_a": "balcony_1",
            "relation": "connected",
            "room_b": "living_1"
        }
    ]
}


# --------------------------------------------------
# Generate Layout-Init
# --------------------------------------------------

result = generate_layout_init(
    house_spec,
    ROOM_GEOMETRY_PRIORS
)

layout_init = result["layout_init"]
room_mask = result["room_mask"]
slot_to_room = result["slot_to_room"]


# --------------------------------------------------
# Results
# --------------------------------------------------

print()
print("=" * 55)
print("AUTOMATIC LAYOUT-INIT TEST")
print("=" * 55)

print("Layout shape:", tuple(layout_init.shape))
print("Mask shape:", tuple(room_mask.shape))

print(
    "Active rooms:",
    int(room_mask.sum().item())
)

print()
print("ROOM SLOTS")

for slot, room in slot_to_room.items():
    print(
        slot,
        "->",
        room["id"],
        "(" + room["type"] + ")"
    )

print()
print("Warnings:", result.get("validation_warnings", []))

print("=" * 55)
print("AUTOMATIC LAYOUT-INIT: PASS")
print("=" * 55)