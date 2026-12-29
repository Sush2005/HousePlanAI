
PLANNER_VERSION = "1.0"


ROOM_MATERIAL_CATEGORIES = {
    "LivingRoom": [
        "flooring",
        "wall_finish",
        "window",
    ],

    "MasterRoom": [
        "flooring",
        "wall_finish",
        "window",
    ],

    "CommonRoom": [
        "flooring",
        "wall_finish",
        "window",
    ],

    "Kitchen": [
        "flooring",
        "wall_finish",
        "countertop",
        "waterproofing",
        "window",
    ],

    "Bathroom": [
        "flooring",
        "wall_finish",
        "waterproofing",
        "window",
    ],

    "DiningRoom": [
        "flooring",
        "wall_finish",
        "window",
    ],

    "PoojaRoom": [
        "flooring",
        "wall_finish",
    ],

    "Storage": [
        "flooring",
        "wall_finish",
    ],

    "Garden": [
        "outdoor_surface",
    ],

    "Parking": [
        "outdoor_surface",
    ],
}


# Wet-area suitability takes priority
# when selecting a door application.

DOOR_ROOM_PRIORITY = {
    "Bathroom": 1,
    "Kitchen": 2,
    "Storage": 3,
    "MasterRoom": 4,
    "CommonRoom": 5,
    "PoojaRoom": 6,
    "DiningRoom": 7,
    "LivingRoom": 8,
}


def make_requirement(
    requirement_id,
    scope,
    room_type,
    category,
    context,
):

    return {
        "requirement_id": requirement_id,
        "scope": scope,
        "room_type": room_type,
        "category": category,
        "context": context,
    }


# ============================================================
# 1. BUILDING REQUIREMENTS
# ============================================================

def build_building_requirements(plan_context):

    requirements = []

    for category in [
        "wall",
        "roofing",
        "wall_finish",
        "waterproofing",
    ]:

        context = {
            "building_area_sqft": (
                plan_context["building"]["area_sqft"]
            )
        }

        if category == "waterproofing":

            context["conditional"] = True

            context["note"] = (
                "Waterproofing system depends on "
                "the selected roof assembly and "
                "professional design."
            )

        requirements.append(
            make_requirement(
                f"building_{category}",
                "building",
                "Building",
                category,
                context,
            )
        )

    return requirements


# ============================================================
# 2. ROOM REQUIREMENTS
# ============================================================

def build_room_requirements(plan_context):

    requirements = []

    for room in plan_context["rooms"]:

        room_type = room["room_type"]

        room_id = room["room_id"]

        categories = ROOM_MATERIAL_CATEGORIES.get(
            room_type, []
        )

        for category in categories:

            if (
                category == "window"
                and not room["has_window_candidate"]
            ):
                continue

            context = {
                "room_id": room_id,

                "width_ft": room["width_ft"],

                "length_ft": room["length_ft"],

                "area_sqft": room["area_sqft"],

                "attached_to": room["attached_to"],
            }

            if category == "window":

                context["window_ids"] = (
                    room["window_ids"]
                )

                context["conditional"] = True

                context["note"] = (
                    "Material option for preliminary "
                    "window candidates only."
                )

            if room_type == "Garden":

                context["note"] = (
                    "For garden paths or paved areas, "
                    "not the entire garden."
                )

            requirements.append(
                make_requirement(
                    f"{room_id}_{category}",
                    "room",
                    room_type,
                    category,
                    context,
                )
            )

    return requirements


# ============================================================
# 3. DOOR REQUIREMENTS
# ============================================================

def build_door_requirements(plan_context):

    requirements = []

    room_map = {
        room["room_id"]: room
        for room in plan_context["rooms"]
    }

    for door in plan_context["doors"]:

        if door["door_type"] == "main_entrance":

            application_room_type = "Building"

            connected_room_types = [
                room_map[room_id]["room_type"]
                for room_id in [
                    door["room_a"],
                    door["room_b"],
                ]
                if room_id in room_map
            ]

        elif door["door_type"] == "internal":

            connected_room_types = [
                room_map[room_id]["room_type"]
                for room_id in [
                    door["room_a"],
                    door["room_b"],
                ]
                if room_id in room_map
            ]

            if not connected_room_types:
                continue

            application_room_type = min(
                connected_room_types,
                key=lambda room_type: (
                    DOOR_ROOM_PRIORITY.get(
                        room_type, 999
                    )
                ),
            )

        else:
            continue

        context = {
            "door_id": door["door_id"],

            "door_type": door["door_type"],

            "room_a": door["room_a"],

            "room_b": door["room_b"],

            "connected_room_types": (
                connected_room_types
            ),

            "width_inches": door["width_inches"],

            "width_ft": door["width_ft"],
        }

        requirements.append(
            make_requirement(
                f"{door['door_id']}_material",
                "door",
                application_room_type,
                "door",
                context,
            )
        )

    return requirements


# ============================================================
# 4. COMPLETE REQUIREMENT PLANNING
# ============================================================

def build_material_requirements(plan_context):

    building_requirements = (
        build_building_requirements(
            plan_context
        )
    )

    room_requirements = (
        build_room_requirements(
            plan_context
        )
    )

    door_requirements = (
        build_door_requirements(
            plan_context
        )
    )

    all_requirements = (
        building_requirements
        + room_requirements
        + door_requirements
    )

    ids = [
        requirement["requirement_id"]
        for requirement in all_requirements
    ]

    if len(ids) != len(set(ids)):
        raise ValueError(
            "Duplicate material requirements."
        )

    return {
        "version": PLANNER_VERSION,

        "success": True,

        "building_requirements": (
            building_requirements
        ),

        "room_requirements": room_requirements,

        "door_requirements": door_requirements,

        "requirements": all_requirements,

        "building_requirement_count": len(
            building_requirements
        ),

        "room_requirement_count": len(
            room_requirements
        ),

        "door_requirement_count": len(
            door_requirements
        ),

        "total_requirements": len(
            all_requirements
        ),
    }
