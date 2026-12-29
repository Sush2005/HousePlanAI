
import math

from utils.vastu_knowledge_base_v1 import (
    load_vastu_knowledge_base,
    get_vastu_rule_by_room,
    get_direction_label,
)

from utils.vastu_schema_v1 import (
    SUPPORTED_DIRECTIONS,
)


ENGINE_VERSION = "1.0"


COMPATIBILITY_FACTORS = {
    "preferred": 1.0,
    "alternative": 0.7,
    "neutral": 0.4,
    "discouraged": 0.0,
}


# ---------------------------------------------------------
# Determine directional compatibility
# ---------------------------------------------------------

def classify_direction(direction, rule):

    if direction not in SUPPORTED_DIRECTIONS:
        raise ValueError(
            f"Invalid direction: {direction}"
        )

    if direction in rule["preferred_directions"]:
        return "preferred"

    if direction in rule["alternative_directions"]:
        return "alternative"

    if direction in rule["discouraged_directions"]:
        return "discouraged"

    return "neutral"


# ---------------------------------------------------------
# Validate directional area coverage
# ---------------------------------------------------------

def validate_direction_coverage(coverage):

    if not isinstance(coverage, dict):
        raise ValueError(
            "Direction coverage must be a dictionary."
        )

    if set(coverage) != set(SUPPORTED_DIRECTIONS):
        raise ValueError(
            "Coverage must contain all nine directions."
        )

    for direction, percentage in coverage.items():

        if (
            isinstance(percentage, bool)
            or not isinstance(percentage, (int, float))
            or not math.isfinite(percentage)
            or not 0 <= percentage <= 100
        ):
            raise ValueError(
                f"Invalid coverage for {direction}."
            )

    total = sum(coverage.values())

    if not math.isclose(
        total,
        100.0,
        rel_tol=0,
        abs_tol=0.001,
    ):
        raise ValueError(
            f"Direction coverage must total 100. Got {total}."
        )

    return {
        direction: percentage / total * 100
        for direction, percentage in coverage.items()
    }


# ---------------------------------------------------------
# Calculate compatibility score
# ---------------------------------------------------------

def calculate_room_compatibility(
    coverage,
    rule,
):

    coverage = validate_direction_coverage(
        coverage
    )

    breakdown = {
        "preferred": 0.0,
        "alternative": 0.0,
        "neutral": 0.0,
        "discouraged": 0.0,
    }

    direction_details = []

    score = 0.0

    for direction, percentage in coverage.items():

        category = classify_direction(
            direction,
            rule,
        )

        factor = COMPATIBILITY_FACTORS[
            category
        ]

        contribution = percentage * factor

        breakdown[category] += percentage

        score += contribution

        direction_details.append({

            "direction": direction,

            "direction_label": (
                get_direction_label(direction)
            ),

            "coverage_percentage": round(
                percentage, 6
            ),

            "compatibility_category": category,

            "compatibility_factor": factor,

            "score_contribution": round(
                contribution, 6
            ),

        })

    score = max(0.0, min(100.0, score))

    return {

        "score": round(score, 6),

        "weighted_points": round(
            score / 100 * rule["weight"],
            6,
        ),

        "maximum_weighted_points": (
            rule["weight"]
        ),

        "coverage_breakdown": {
            key: round(value, 6)
            for key, value in breakdown.items()
        },

        "direction_details": direction_details,

    }


# ---------------------------------------------------------
# Interpret score
# ---------------------------------------------------------

def get_compliance_level(score):

    if score >= 90:
        return "excellent_match"

    if score >= 75:
        return "good_match"

    if score >= 50:
        return "partial_match"

    return "low_match"


# ---------------------------------------------------------
# Generate explanation
# ---------------------------------------------------------

def generate_room_explanation(
    room_mapping,
    rule,
    compatibility,
):

    room_type = room_mapping["room_type"]

    center = room_mapping[
        "center_direction"
    ]

    dominant = room_mapping[
        "dominant_direction"
    ]

    preferred = ", ".join(

        get_direction_label(direction)

        for direction
        in rule["preferred_directions"]

    )

    breakdown = compatibility[
        "coverage_breakdown"
    ]

    explanation = (

        f"The {room_type} centre is in the "
        f"{get_direction_label(center)} zone. "

        f"Its dominant zone is "
        f"{get_direction_label(dominant)}. "

        f"The configured traditional Vastu rule "
        f"prefers {preferred}. "

        f"{breakdown['preferred']:.2f}% of the "
        f"room area lies in preferred zones."

    )

    if breakdown["alternative"] > 0:

        explanation += (

            f" {breakdown['alternative']:.2f}% "
            "lies in alternative zones."

        )

    if breakdown["discouraged"] > 0:

        explanation += (

            f" {breakdown['discouraged']:.2f}% "
            "lies in discouraged zones."

        )

    return explanation


# ---------------------------------------------------------
# Evaluate an individual room
# ---------------------------------------------------------

def evaluate_room_vastu(
    room_mapping,
    knowledge_base=None,
):

    if knowledge_base is None:

        knowledge_base = (
            load_vastu_knowledge_base()
        )

    room_type = room_mapping["room_type"]

    rule = get_vastu_rule_by_room(
        knowledge_base,
        room_type,
    )

    if rule is None:

        return {

            "room_id": room_mapping["room_id"],

            "room_type": room_type,

            "applicable": False,

            "status": "not_evaluated",

            "reason": (
                "No configured Vastu rule exists "
                "for this room type."
            ),

            "score": None,

            "weighted_points": 0,

            "maximum_weighted_points": 0,

        }

    compatibility = calculate_room_compatibility(

        room_mapping["direction_coverage"],

        rule,

    )

    center_category = classify_direction(

        room_mapping["center_direction"],

        rule,

    )

    dominant_category = classify_direction(

        room_mapping["dominant_direction"],

        rule,

    )

    score = compatibility["score"]

    breakdown = compatibility[
        "coverage_breakdown"
    ]

    needs_improvement = (

        score < 90

        or breakdown["discouraged"] > 0

    )

    suggestions = []

    if needs_improvement:

        suggestions.append(
            rule["suggestion"]
        )

    if breakdown["discouraged"] > 0:

        suggestions.append(
            "Reduce room area within discouraged "
            "zones where architectural feasibility "
            "permits."
        )

    return {

        "room_id": room_mapping["room_id"],

        "room_type": room_type,

        "applicable": True,

        "status": "evaluated",

        "rule_id": rule["id"],

        "weight": rule["weight"],

        "reference_type": (
            room_mapping["reference_type"]
        ),

        "center_direction": (
            room_mapping["center_direction"]
        ),

        "dominant_direction": (
            room_mapping["dominant_direction"]
        ),

        "center_compatibility": center_category,

        "dominant_compatibility": (
            dominant_category
        ),

        "preferred_directions": (
            rule["preferred_directions"]
        ),

        "alternative_directions": (
            rule["alternative_directions"]
        ),

        "discouraged_directions": (
            rule["discouraged_directions"]
        ),

        "direction_coverage": (
            room_mapping["direction_coverage"]
        ),

        **compatibility,

        "compliance_level": (
            get_compliance_level(score)
        ),

        "needs_improvement": needs_improvement,

        "explanation": generate_room_explanation(
            room_mapping,
            rule,
            compatibility,
        ),

        "suggestions": suggestions,

        "sources": rule["sources"],

        "engineering_verified": False,

    }
