
import json

from pathlib import Path

from utils.vastu_schema_v1 import (
    SUPPORTED_ROOM_TYPES,
    validate_vastu_knowledge_base,
)


BACKEND_DIRECTORY = (
    Path(__file__).resolve().parents[1]
)


DEFAULT_KNOWLEDGE_BASE_PATH = (
    BACKEND_DIRECTORY
    / "configs"
    / "vastu_knowledge_base.json"
)


DIRECTION_LABELS = {
    "N": "North",
    "NE": "North-East",
    "E": "East",
    "SE": "South-East",
    "S": "South",
    "SW": "South-West",
    "W": "West",
    "NW": "North-West",
    "C": "Centre",
}


# ---------------------------------------------------------
# Load knowledge base
# ---------------------------------------------------------

def load_vastu_knowledge_base(
    file_path=None,
):

    path = (
        Path(file_path)
        if file_path is not None
        else DEFAULT_KNOWLEDGE_BASE_PATH
    )

    if not path.is_file():

        raise FileNotFoundError(
            f"Vastu knowledge base not found: {path}"
        )

    with path.open(
        "r",
        encoding="utf-8-sig",
    ) as file:

        data = json.load(file)

    return validate_vastu_knowledge_base(
        data
    )


# ---------------------------------------------------------
# Retrieve all rules
# ---------------------------------------------------------

def get_all_vastu_rules(
    knowledge_base,
):

    return knowledge_base["rules"]


# ---------------------------------------------------------
# Retrieve rule by room type
# ---------------------------------------------------------

def get_vastu_rule_by_room(
    knowledge_base,
    room_type,
):

    for rule in knowledge_base["rules"]:

        if rule["room_type"] == room_type:

            return rule

    return None


# ---------------------------------------------------------
# Retrieve rule by ID
# ---------------------------------------------------------

def get_vastu_rule_by_id(
    knowledge_base,
    rule_id,
):

    for rule in knowledge_base["rules"]:

        if rule["id"] == rule_id:

            return rule

    return None


# ---------------------------------------------------------
# Retrieve preferred directions
# ---------------------------------------------------------

def get_preferred_directions(
    knowledge_base,
    room_type,
):

    rule = get_vastu_rule_by_room(
        knowledge_base,
        room_type,
    )

    if rule is None:
        return []

    return list(
        rule["preferred_directions"]
    )


# ---------------------------------------------------------
# Convert direction code to readable label
# ---------------------------------------------------------

def get_direction_label(direction):

    if direction not in DIRECTION_LABELS:

        raise ValueError(
            f"Unsupported direction: {direction}"
        )

    return DIRECTION_LABELS[direction]


# ---------------------------------------------------------
# Knowledge base summary
# ---------------------------------------------------------

def summarize_vastu_knowledge_base(
    knowledge_base,
):

    rules = knowledge_base["rules"]

    covered_room_types = sorted({
        rule["room_type"]
        for rule in rules
    })

    missing_room_types = sorted(
        set(SUPPORTED_ROOM_TYPES)
        - set(covered_room_types)
    )

    return {

        "version": knowledge_base["version"],

        "name": knowledge_base["name"],

        "total_rules": len(rules),

        "covered_room_types": covered_room_types,

        "missing_room_types": missing_room_types,

        "all_room_types_covered": (
            len(missing_room_types) == 0
        ),

        "total_rule_weight": sum(
            rule["weight"]
            for rule in rules
        ),

        "high_priority_rules": [
            rule["room_type"]
            for rule in rules
            if rule["weight"] >= 8
        ],

        "rules_with_sources": sum(
            bool(rule["sources"])
            for rule in rules
        ),

        "reference_frame": (
            knowledge_base["reference_frame"]
        ),

        "traditional_guidelines": True,

        "scientifically_validated": False,

        "sources_verified": (
            knowledge_base["sources_verified"]
        ),

        "engineering_verified": False,

    }
