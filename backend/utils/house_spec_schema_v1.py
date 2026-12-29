
"""
House Specification Schema V1
=============================

Purpose
-------
Defines the strict intermediate representation between:

    Natural-language user request

and

    Automatic Layout-Init V1

The language model is responsible only for extracting
semantic requirements.

It must NOT generate:
    - cx
    - cy
    - width
    - height
    - coordinates
    - tensors
    - walls
    - doors
    - final geometry


Supported room types
--------------------
LivingRoom
MasterRoom
Kitchen
Bathroom
CommonRoom
Balcony
DiningRoom
Storage


Supported room sizes
--------------------
small
medium
large


Supported relationships
-----------------------
central
near
access
connected


Relationship semantics
----------------------
central:
    Unary placement preference.
    room_b must be None.

near:
    Soft proximity preference.

access:
    Hard direct-access requirement.

connected:
    Hard connectivity requirement.
"""


ROOM_TYPES = [
    "LivingRoom",
    "MasterRoom",
    "Kitchen",
    "Bathroom",
    "CommonRoom",
    "Balcony",
    "DiningRoom",
    "Storage",
]


ROOM_SIZES = [
    "small",
    "medium",
    "large",
]


RELATION_TYPES = [
    "central",
    "near",
    "access",
    "connected",
]


MAX_ROOMS = 12


# ============================================================
# GEMINI OUTPUT CONTRACT
# ============================================================

HOUSE_SPEC_JSON_SCHEMA = {

    "type": "object",

    "properties": {

        "house_type": {
            "type": "string",
        },

        "rooms": {

            "type": "array",

            "maxItems": MAX_ROOMS,

            "items": {

                "type": "object",

                "properties": {

                    "id": {
                        "type": "string",
                    },

                    "type": {
                        "type": "string",
                        "enum": ROOM_TYPES,
                    },

                    "size": {
                        "type": "string",
                        "enum": ROOM_SIZES,
                    },
                },

                "required": [
                    "id",
                    "type",
                    "size",
                ],

                "additionalProperties": False,
            },
        },

        "relationships": {

            "type": "array",

            "items": {

                "type": "object",

                "properties": {

                    "room_a": {
                        "type": "string",
                    },

                    "relation": {
                        "type": "string",
                        "enum": RELATION_TYPES,
                    },

                    "room_b": {
                        "type": [
                            "string",
                            "null",
                        ],
                    },
                },

                "required": [
                    "room_a",
                    "relation",
                    "room_b",
                ],

                "additionalProperties": False,
            },
        },
    },

    "required": [
        "house_type",
        "rooms",
        "relationships",
    ],

    "additionalProperties": False,
}


# ============================================================
# SEMANTIC PARSING RULES
# ============================================================

SEMANTIC_RULES = {

    "access_phrases": [
        "attached bathroom",
        "attached bath",
        "ensuite bathroom",
        "en-suite bathroom",
        "direct access",
        "access to",
        "accessible from",
        "opens into",
    ],

    "near_phrases": [
        "near",
        "close to",
        "beside",
        "nearby",
    ],

    "connected_phrases": [
        "connected to",
        "connect to",
        "linked to",
    ],

    "central_phrases": [
        "central",
        "in the center",
        "in the centre",
        "at the center",
        "at the centre",
    ],
}


# ============================================================
# NORMALIZATION HELPERS
# ============================================================

def normalize_room_type(
    value,
):

    """
    Normalize common natural-language room names to the
    exact room vocabulary used by the geometry system.
    """

    if value is None:
        return None


    text = (
        str(value)
        .strip()
        .lower()
        .replace("-", " ")
        .replace("_", " ")
    )


    mapping = {

        "living room":
            "LivingRoom",

        "living":
            "LivingRoom",

        "hall":
            "LivingRoom",


        "master bedroom":
            "MasterRoom",

        "master room":
            "MasterRoom",

        "master":
            "MasterRoom",


        "bedroom":
            "CommonRoom",

        "common bedroom":
            "CommonRoom",

        "common room":
            "CommonRoom",

        "guest bedroom":
            "CommonRoom",

        "guest room":
            "CommonRoom",


        "kitchen":
            "Kitchen",


        "bathroom":
            "Bathroom",

        "bath":
            "Bathroom",

        "toilet":
            "Bathroom",

        "washroom":
            "Bathroom",


        "balcony":
            "Balcony",


        "dining":
            "DiningRoom",

        "dining room":
            "DiningRoom",

        "dining area":
            "DiningRoom",


        "storage":
            "Storage",

        "storage room":
            "Storage",

        "store room":
            "Storage",

        "storeroom":
            "Storage",
    }


    return mapping.get(
        text
    )


def normalize_size(
    value,
):

    if value is None:
        return "medium"


    text = (
        str(value)
        .strip()
        .lower()
    )


    mapping = {

        "small":
            "small",

        "compact":
            "small",

        "tiny":
            "small",


        "medium":
            "medium",

        "normal":
            "medium",

        "standard":
            "medium",

        "average":
            "medium",


        "large":
            "large",

        "big":
            "large",

        "spacious":
            "large",
    }


    return mapping.get(
        text,
        "medium",
    )


# ============================================================
# SCHEMA-LEVEL VALIDATION
# ============================================================

def validate_parser_output(
    spec,
):

    """
    Validate the structural contract expected from the
    natural-language parser.

    This validation is intentionally independent from the
    Automatic Layout-Init validator.

    The generated specification will later pass through
    Automatic Layout-Init V1 validation as a second gate.
    """

    errors = []


    if not isinstance(
        spec,
        dict
    ):

        return [
            "Parser output must be a dictionary."
        ]


    allowed_top_keys = {
        "house_type",
        "rooms",
        "relationships",
    }


    unknown_top_keys = (
        set(spec.keys())
        -
        allowed_top_keys
    )


    if unknown_top_keys:

        errors.append(
            "Unsupported top-level fields: "
            +
            ", ".join(
                sorted(
                    unknown_top_keys
                )
            )
        )


    for key in allowed_top_keys:

        if key not in spec:

            errors.append(
                f"Missing required field '{key}'."
            )


    rooms = spec.get(
        "rooms",
        []
    )


    if not isinstance(
        rooms,
        list
    ):

        errors.append(
            "'rooms' must be a list."
        )

        return errors


    if len(rooms) == 0:

        errors.append(
            "At least one room is required."
        )


    if len(rooms) > MAX_ROOMS:

        errors.append(
            f"Maximum parser room count is {MAX_ROOMS}; "
            f"received {len(rooms)}."
        )


    ids = []


    for index, room in enumerate(
        rooms
    ):

        if not isinstance(
            room,
            dict
        ):

            errors.append(
                f"Room {index} must be a dictionary."
            )

            continue


        allowed_room_keys = {
            "id",
            "type",
            "size",
        }


        unknown_room_keys = (
            set(room.keys())
            -
            allowed_room_keys
        )


        if unknown_room_keys:

            errors.append(
                f"Room {index} contains unsupported fields: "
                +
                ", ".join(
                    sorted(
                        unknown_room_keys
                    )
                )
            )


        for key in allowed_room_keys:

            if key not in room:

                errors.append(
                    f"Room {index} is missing '{key}'."
                )


        room_id = room.get(
            "id"
        )

        room_type = room.get(
            "type"
        )

        room_size = room.get(
            "size"
        )


        if not isinstance(
            room_id,
            str
        ) or not room_id.strip():

            errors.append(
                f"Room {index} has invalid id."
            )

        else:

            ids.append(
                room_id
            )


        if room_type not in ROOM_TYPES:

            errors.append(
                f"Room '{room_id}' has unsupported "
                f"type '{room_type}'."
            )


        if room_size not in ROOM_SIZES:

            errors.append(
                f"Room '{room_id}' has unsupported "
                f"size '{room_size}'."
            )


    if len(ids) != len(set(ids)):

        errors.append(
            "Room IDs must be unique."
        )


    # Exactly one LivingRoom is required by downstream
    # architectural entrance generation.

    living_count = sum(

        1

        for room in rooms

        if (
            isinstance(
                room,
                dict
            )
            and
            room.get("type")
            ==
            "LivingRoom"
        )
    )


    if living_count != 1:

        errors.append(
            "Exactly one LivingRoom is required; "
            f"received {living_count}."
        )


    valid_ids = set(
        ids
    )


    relationships = spec.get(
        "relationships",
        []
    )


    if not isinstance(
        relationships,
        list
    ):

        errors.append(
            "'relationships' must be a list."
        )

        return errors


    for index, rel in enumerate(
        relationships
    ):

        if not isinstance(
            rel,
            dict
        ):

            errors.append(
                f"Relationship {index} must be a dictionary."
            )

            continue


        allowed_relation_keys = {
            "room_a",
            "relation",
            "room_b",
        }


        unknown_relation_keys = (
            set(rel.keys())
            -
            allowed_relation_keys
        )


        if unknown_relation_keys:

            errors.append(
                f"Relationship {index} contains "
                "unsupported fields: "
                +
                ", ".join(
                    sorted(
                        unknown_relation_keys
                    )
                )
            )


        for key in allowed_relation_keys:

            if key not in rel:

                errors.append(
                    f"Relationship {index} "
                    f"is missing '{key}'."
                )


        room_a = rel.get(
            "room_a"
        )

        relation = rel.get(
            "relation"
        )

        room_b = rel.get(
            "room_b"
        )


        if relation not in RELATION_TYPES:

            errors.append(
                f"Relationship {index} has unsupported "
                f"type '{relation}'."
            )


        if room_a not in valid_ids:

            errors.append(
                f"Relationship {index} references "
                f"unknown room_a '{room_a}'."
            )


        if relation == "central":

            if room_b is not None:

                errors.append(
                    f"Relationship {index} is central, "
                    "so room_b must be None."
                )


        elif relation in {
            "near",
            "access",
            "connected",
        }:

            if room_b not in valid_ids:

                errors.append(
                    f"Relationship {index} references "
                    f"unknown room_b '{room_b}'."
                )


            if (
                room_a is not None
                and
                room_a == room_b
            ):

                errors.append(
                    f"Relationship {index} connects "
                    f"'{room_a}' to itself."
                )


    return errors
