from __future__ import annotations

from copy import deepcopy


# ============================================================
# ROOM CATEGORIES
# ============================================================

# These 8 room types are understood by the trained V2.1 model.
LEARNED_ROOM_TYPES = {
    "LivingRoom",
    "MasterRoom",
    "CommonRoom",
    "Kitchen",
    "Bathroom",
    "Balcony",
    "DiningRoom",
    "Storage",
}


# Extra architectural spaces.
# These will NOT be passed as fake V2.1 room classes.
ARCHITECTURAL_ROOM_TYPES = {
    "PoojaRoom",
    "Parking",
}


SUPPORTED_ROOM_TYPES = (
    LEARNED_ROOM_TYPES
    | ARCHITECTURAL_ROOM_TYPES
)


SUPPORTED_SIZES = {
    "small",
    "medium",
    "large",
}


SUPPORTED_RELATIONS = {
    "central",
    "near",
    "access",
    "connected",
}


# ============================================================
# NORMALIZATION
# ============================================================

ROOM_TYPE_ALIASES = {
    "living": "LivingRoom",
    "livingroom": "LivingRoom",
    "living room": "LivingRoom",
    "hall": "LivingRoom",

    "master": "MasterRoom",
    "masterroom": "MasterRoom",
    "master room": "MasterRoom",
    "master bedroom": "MasterRoom",

    "commonroom": "CommonRoom",
    "common room": "CommonRoom",
    "bedroom": "CommonRoom",
    "common bedroom": "CommonRoom",
    "guest bedroom": "CommonRoom",

    "kitchen": "Kitchen",

    "bath": "Bathroom",
    "bathroom": "Bathroom",
    "toilet": "Bathroom",
    "washroom": "Bathroom",

    "balcony": "Balcony",

    "dining": "DiningRoom",
    "diningroom": "DiningRoom",
    "dining room": "DiningRoom",
    "dining area": "DiningRoom",

    "storage": "Storage",
    "store": "Storage",
    "store room": "Storage",
    "storeroom": "Storage",

    "pooja": "PoojaRoom",
    "pooja room": "PoojaRoom",
    "puja": "PoojaRoom",
    "puja room": "PoojaRoom",
    "prayer room": "PoojaRoom",

    "parking": "Parking",
    "car parking": "Parking",
    "car park": "Parking",
    "parking area": "Parking",
}


def normalize_room_type(value):
    if not isinstance(value, str):
        return value

    cleaned = " ".join(
        value.strip().lower().split()
    )

    return ROOM_TYPE_ALIASES.get(
        cleaned,
        value.strip()
    )


# ============================================================
# PLOT VALIDATION
# ============================================================

def validate_plot(plot):
    errors = []

    if not isinstance(plot, dict):
        return ["plot must be an object"]

    required = {
        "width",
        "length",
        "unit",
    }

    missing = required - set(plot.keys())

    if missing:
        errors.append(
            "plot missing fields: "
            + ", ".join(sorted(missing))
        )
        return errors

    try:
        width = float(plot["width"])
        length = float(plot["length"])
    except (TypeError, ValueError):
        errors.append(
            "plot width and length must be numeric"
        )
        return errors

    if width <= 0:
        errors.append(
            "plot width must be greater than zero"
        )

    if length <= 0:
        errors.append(
            "plot length must be greater than zero"
        )

    unit = str(plot["unit"]).lower().strip()

    if unit not in {
        "ft",
        "feet",
        "m",
        "meter",
        "meters",
    }:
        errors.append(
            "plot unit must be ft or m"
        )

    return errors


# ============================================================
# COMPLETE ARCHITECTURAL SPEC VALIDATION
# ============================================================

def validate_architectural_spec(spec):
    errors = []
    warnings = []

    if not isinstance(spec, dict):
        return {
            "valid": False,
            "errors": [
                "Specification must be a dictionary"
            ],
            "warnings": [],
        }

    # --------------------------------------------------------
    # Plot
    # --------------------------------------------------------

    if "plot" not in spec:
        errors.append(
            "Plot size is required"
        )
    else:
        errors.extend(
            validate_plot(spec["plot"])
        )

    # --------------------------------------------------------
    # Rooms
    # --------------------------------------------------------

    rooms = spec.get("rooms")

    if not isinstance(rooms, list):
        errors.append(
            "rooms must be a list"
        )

        return {
            "valid": False,
            "errors": errors,
            "warnings": warnings,
        }

    if len(rooms) == 0:
        errors.append(
            "At least one room is required"
        )

    ids = set()

    living_count = 0

    room_by_id = {}

    for index, room in enumerate(rooms):

        if not isinstance(room, dict):
            errors.append(
                f"room[{index}] must be an object"
            )
            continue

        room_id = room.get("id")
        room_type = normalize_room_type(
            room.get("type")
        )
        size = room.get(
            "size",
            "medium"
        )

        if not room_id:
            errors.append(
                f"room[{index}] missing id"
            )
            continue

        if room_id in ids:
            errors.append(
                f"Duplicate room id: {room_id}"
            )

        ids.add(room_id)

        if room_type not in SUPPORTED_ROOM_TYPES:
            errors.append(
                f"Unsupported room type: {room_type}"
            )

        if size not in SUPPORTED_SIZES:
            errors.append(
                f"Invalid size for {room_id}: {size}"
            )

        if room_type == "LivingRoom":
            living_count += 1

        room_by_id[room_id] = {
            **room,
            "type": room_type,
        }

    if living_count != 1:
        errors.append(
            "Exactly one LivingRoom is required"
        )

    # --------------------------------------------------------
    # Attached-room semantics
    # --------------------------------------------------------

    for room_id, room in room_by_id.items():

        attached_to = room.get(
            "attached_to"
        )

        if attached_to is None:
            continue

        if attached_to not in room_by_id:
            errors.append(
                f"{room_id} is attached to unknown room "
                f"{attached_to}"
            )
            continue

        if room["type"] == "Bathroom":

            parent_type = room_by_id[
                attached_to
            ]["type"]

            if parent_type not in {
                "MasterRoom",
                "CommonRoom",
            }:
                errors.append(
                    f"Attached bathroom {room_id} "
                    "must be attached to a bedroom"
                )

        elif room["type"] == "Balcony":

            parent_type = room_by_id[
                attached_to
            ]["type"]

            if parent_type not in {
                "LivingRoom",
                "MasterRoom",
                "CommonRoom",
            }:
                errors.append(
                    f"Balcony {room_id} has invalid "
                    f"attachment target {attached_to}"
                )

        else:

            warnings.append(
                f"{room_id} uses attached_to, but "
                f"attachment semantics for "
                f"{room['type']} are not yet specialized"
            )

    # --------------------------------------------------------
    # Relationships
    # --------------------------------------------------------

    relationships = spec.get(
        "relationships",
        []
    )

    if not isinstance(
        relationships,
        list
    ):
        errors.append(
            "relationships must be a list"
        )
        relationships = []

    for index, rel in enumerate(
        relationships
    ):

        if not isinstance(rel, dict):
            errors.append(
                f"relationship[{index}] "
                "must be an object"
            )
            continue

        room_a = rel.get("room_a")
        room_b = rel.get("room_b")
        relation = rel.get("relation")

        if room_a not in room_by_id:
            errors.append(
                f"Unknown room_a: {room_a}"
            )

        if relation not in SUPPORTED_RELATIONS:
            errors.append(
                f"Unsupported relation: {relation}"
            )

        if relation == "central":

            if room_b is not None:
                errors.append(
                    "central relation must "
                    "have room_b=None"
                )

        else:

            if room_b not in room_by_id:
                errors.append(
                    f"Unknown room_b: {room_b}"
                )

            if room_a == room_b:
                errors.append(
                    "A room cannot have a "
                    "relationship with itself"
                )

    # --------------------------------------------------------
    # Learned-model capacity
    # --------------------------------------------------------

    learned_rooms = [
        room
        for room in room_by_id.values()
        if room["type"] in LEARNED_ROOM_TYPES
    ]

    if len(learned_rooms) > 12:
        errors.append(
            "V2.1 supports at most 12 learned rooms"
        )

    elif len(learned_rooms) > 8:

        warnings.append(
            f"{len(learned_rooms)} learned rooms requested. "
            "V2.1 supports up to 12 slots, but its observed "
            "training houses contained 4 to 8 active rooms."
        )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
    }


# ============================================================
# SPLIT SPEC FOR V2.1 + ARCHITECTURAL EXTENSIONS
# ============================================================

def split_architectural_spec(spec):
    """
    Separates rooms understood by V2.1 from architectural-only
    spaces such as Parking and PoojaRoom.

    It does NOT remove them from the complete architectural spec.
    """

    spec = deepcopy(spec)

    learned_rooms = []
    architectural_rooms = []

    for room in spec["rooms"]:

        normalized = deepcopy(room)

        normalized["type"] = (
            normalize_room_type(
                normalized["type"]
            )
        )

        if normalized["type"] in LEARNED_ROOM_TYPES:
            learned_rooms.append(
                normalized
            )
        else:
            architectural_rooms.append(
                normalized
            )

    learned_ids = {
        room["id"]
        for room in learned_rooms
    }

    learned_relationships = []

    for rel in spec.get(
        "relationships",
        []
    ):

        room_a = rel.get("room_a")
        room_b = rel.get("room_b")

        if room_a not in learned_ids:
            continue

        if (
            room_b is not None
            and room_b not in learned_ids
        ):
            continue

        learned_relationships.append(
            deepcopy(rel)
        )

    model_spec = {
        "house_type":
            spec.get(
                "house_type",
                "Custom"
            ),

        "rooms":
            learned_rooms,

        "relationships":
            learned_relationships,
    }

    return {
        "model_spec":
            model_spec,

        "architectural_rooms":
            architectural_rooms,

        "complete_spec":
            spec,

        "plot":
            deepcopy(spec["plot"]),
    }


# ============================================================
# PHYSICAL COORDINATE HELPERS
# ============================================================

def normalized_to_physical(
    cx,
    cy,
    w,
    h,
    plot,
):
    """
    Convention:
        x-axis -> plot width
        y-axis -> plot length
    """

    width = float(
        plot["width"]
    )

    length = float(
        plot["length"]
    )

    return {
        "cx": float(cx) * width,
        "cy": float(cy) * length,
        "width": float(w) * width,
        "length": float(h) * length,
        "unit": plot["unit"],
    }


def physical_to_normalized(
    cx,
    cy,
    width,
    length,
    plot,
):
    plot_width = float(
        plot["width"]
    )

    plot_length = float(
        plot["length"]
    )

    return {
        "cx": float(cx) / plot_width,
        "cy": float(cy) / plot_length,
        "w": float(width) / plot_width,
        "h": float(length) / plot_length,
    }