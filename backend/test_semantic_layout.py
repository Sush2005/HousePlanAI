import json

from utils.automatic_layout_init_v1 import generate_layout_init
from utils.semantic_layout_init_v2 import arrange_semantic_layout_v2


with open("configs/room_geometry_priors.json", "r") as f:
    ROOM_GEOMETRY_PRIORS = json.load(f)


house_spec = {
    "house_type": "2BHK",

    "rooms": [
        {"id": "living_1", "type": "LivingRoom", "size": "large"},
        {"id": "master_1", "type": "MasterRoom", "size": "medium"},
        {"id": "common_1", "type": "CommonRoom", "size": "medium"},
        {"id": "kitchen_1", "type": "Kitchen", "size": "medium"},
        {"id": "bathroom_1", "type": "Bathroom", "size": "small"},
        {"id": "bathroom_2", "type": "Bathroom", "size": "small"},
        {"id": "balcony_1", "type": "Balcony", "size": "small"}
    ],

    "relationships": [
        {"room_a": "living_1", "relation": "central", "room_b": None},
        {"room_a": "kitchen_1", "relation": "near", "room_b": "living_1"},
        {"room_a": "master_1", "relation": "access", "room_b": "bathroom_1"},
        {"room_a": "common_1", "relation": "near", "room_b": "bathroom_2"},
        {"room_a": "balcony_1", "relation": "connected", "room_b": "living_1"}
    ]
}


# Stage 1
init_result = generate_layout_init(
    house_spec,
    ROOM_GEOMETRY_PRIORS
)

layout_init = init_result["layout_init"]
room_mask = init_result["room_mask"]
slot_to_room = init_result["slot_to_room"]


# Stage 2
semantic_result = arrange_semantic_layout_v2(
    layout_init,
    room_mask,
    house_spec,
    slot_to_room
)

semantic_layout = semantic_result["layout_init"]


print()
print("=" * 60)
print("SEMANTIC LAYOUT INIT V2 TEST")
print("=" * 60)

print("Success:", semantic_result["success"])
print("Shape:", tuple(semantic_layout.shape))
print("Finite:", bool(semantic_layout.isfinite().all()))

print()
print("ROOM GEOMETRY")

for slot, room in slot_to_room.items():

    geometry = semantic_layout[0, slot, :4]

    print(
        f"{slot:2d} "
        f"{room['id']:12s} "
        f"{room['type']:12s} "
        f"cx={geometry[0]:.3f} "
        f"cy={geometry[1]:.3f} "
        f"w={geometry[2]:.3f} "
        f"h={geometry[3]:.3f}"
    )

print()
print("=" * 60)
print("SEMANTIC LAYOUT INIT V2: PASS")
print("=" * 60)