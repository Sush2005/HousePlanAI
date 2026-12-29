import json

from utils.architectural_spec_v1 import (
    validate_architectural_spec,
    split_architectural_spec,
)

from utils.automatic_layout_init_v1 import (
    generate_layout_init,
)

from utils.plot_aware_semantic_planner_v1 import (
    plan_plot_aware_semantic_layout_v1,
)


# ============================================================
# 40 x 50 TEST SPEC
# ============================================================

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
            "id": "balcony_1",
            "type": "Balcony",
            "size": "small",
            "attached_to": "living_1",
        },

        {
            "id": "pooja_1",
            "type": "PoojaRoom",
            "size": "small",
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


# ============================================================
# VALIDATE + SPLIT
# ============================================================

validation = validate_architectural_spec(
    spec
)

if not validation["valid"]:
    raise RuntimeError(
        validation["errors"]
    )

split = split_architectural_spec(
    spec
)

model_spec = split["model_spec"]


# ============================================================
# LOAD PRIORS
# ============================================================

with open(
    "configs/room_geometry_priors.json",
    "r",
    encoding="utf-8",
) as f:

    priors = json.load(f)


# ============================================================
# AUTOMATIC LAYOUT INIT
# ============================================================

init_result = generate_layout_init(
    model_spec,
    priors,
)


# ============================================================
# PLOT-AWARE PLANNER
# ============================================================

result = plan_plot_aware_semantic_layout_v1(
    layout_init=
        init_result["layout_init"],

    room_mask=
        init_result["room_mask"],

    model_spec=
        model_spec,

    complete_spec=
        split["complete_spec"],

    slot_to_room=
        init_result["slot_to_room"],

    architectural_rooms=
        split["architectural_rooms"],
)


# ============================================================
# OUTPUT
# ============================================================

print()
print("=" * 70)
print("PLOT-AWARE SEMANTIC PLANNER V1")
print("=" * 70)

print(
    "Success:",
    result["success"]
)

print(
    "Plot:",
    result["plot"]
)

print(
    "Aspect ratio:",
    result["plot_profile"]["aspect_ratio"]
)

print(
    "Boundary failures:",
    result["boundary_failures"]
)

print(
    "Illegal Kitchen/Bath overlaps:",
    result["illegal_overlaps"]
)


print()
print("LEARNED ROOMS - PHYSICAL DIMENSIONS")
print("-" * 70)

for room_id, room in result[
    "physical_rooms"
].items():

    print(
        f"{room_id:18s} "
        f"{room['type']:12s} "
        f"{room['width']:.2f} x "
        f"{room['length']:.2f} "
        f"{room['unit']}"
    )


print()
print("ATTACHMENTS")
print("-" * 70)

for item in result[
    "attachment_records"
]:
    print(item)


print()
print("ARCHITECTURAL-ONLY SPACES")
print("-" * 70)

for room in result[
    "architectural_spaces"
]:

    print(
        f"{room['id']:15s} "
        f"{room['type']:10s} "
        f"{room['physical_width']:.2f} x "
        f"{room['physical_length']:.2f} "
        f"{room['unit']}"
    )


print()
print("=" * 70)

if result["success"]:

    print(
        "PLOT-AWARE SEMANTIC PLANNER V1: PASS"
    )

else:

    print(
        "PLOT-AWARE SEMANTIC PLANNER V1: CHECK REQUIRED"
    )

print("=" * 70)