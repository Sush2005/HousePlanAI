
"""
Advanced Spatial Relationship Foundation Tests
==============================================

Stage 4 - Milestone 7 - Step 7.1.1
"""

import json

from utils.spatial_constraint_solver_v1 import (
    ADVANCED_RELATIONSHIP_TYPES,
    ADVANCED_RELATIONSHIP_CATEGORIES,
    ADVANCED_DISTANCE_METRIC,
    SUPPORTED_BETWEEN_AXES,
    SUPPORTED_SEQUENCE_DIRECTIONS,
    SUPPORTED_SEQUENCE_LOCATIONS,
    classify_advanced_relationship,
    is_advanced_relationship,
    get_sequence_direction_information,
    get_default_proximity_distance,
    get_advanced_spatial_foundation_summary,
)


def raises_value_error(function):

    try:

        function()

    except ValueError:

        return True

    return False


def main():

    print("\n===== ADVANCED SPATIAL FOUNDATION TESTS =====")

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. CONSTANTS
    # ========================================================

    check(
        "Four advanced relationship types",

        ADVANCED_RELATIONSHIP_TYPES == {
            "near",
            "far_from",
            "between",
            "ordered_sequence",
        },
    )

    check(
        "Three relationship categories",

        len(ADVANCED_RELATIONSHIP_CATEGORIES) == 3,
    )

    check(
        "Manhattan boundary distance configured",

        ADVANCED_DISTANCE_METRIC
        == "manhattan_boundary",
    )

    check(
        "Three supported between axes",

        SUPPORTED_BETWEEN_AXES == {
            "horizontal",
            "vertical",
            "either",
        },
    )

    check(
        "Four supported sequence directions",

        len(SUPPORTED_SEQUENCE_DIRECTIONS) == 4,
    )

    check(
        "Nine supported sequence locations",

        len(SUPPORTED_SEQUENCE_LOCATIONS) == 9,
    )

    # ========================================================
    # 2. RELATIONSHIP CLASSIFICATION
    # ========================================================

    expected_categories = {

        "near": "proximity",

        "far_from": "proximity",

        "between": "intermediate_placement",

        "ordered_sequence": "ordered_placement",
    }

    for relationship_type, expected in (
        expected_categories.items()
    ):

        check(
            f"{relationship_type}: correct classification",

            classify_advanced_relationship(
                relationship_type
            ) == expected,
        )

        check(
            f"{relationship_type}: advanced relationship",

            is_advanced_relationship(
                relationship_type
            ),
        )

    # ========================================================
    # 3. NON-ADVANCED RELATIONSHIPS
    # ========================================================

    non_advanced_types = [

        "left_of",
        "right_of",
        "behind",
        "in_front_of",
        "central",
        "located_in",
        "adjacent_to",
        "connected",
        "access",
        "attached_to",
    ]

    for relationship_type in non_advanced_types:

        check(
            f"{relationship_type}: not advanced",

            not is_advanced_relationship(
                relationship_type
            ),
        )

    # ========================================================
    # 4. INVALID RELATIONSHIP INPUTS
    # ========================================================

    invalid_types = [

        None,
        123,
        [],
        {},
        "",
        "unknown",
        "NEAR",
    ]

    for value in invalid_types:

        check(
            f"Invalid classification rejected: {value}",

            raises_value_error(
                lambda: classify_advanced_relationship(
                    value
                )
            ),
        )

        check(
            f"Invalid advanced type rejected: {value}",

            not is_advanced_relationship(value),
        )

    # ========================================================
    # 5. SEQUENCE DIRECTION MAPPING
    # ========================================================

    expected_directions = {

        "left_to_right": (
            "horizontal",
            "left_of",
        ),

        "right_to_left": (
            "horizontal",
            "right_of",
        ),

        "front_to_rear": (
            "vertical",
            "in_front_of",
        ),

        "rear_to_front": (
            "vertical",
            "behind",
        ),
    }

    for direction, expected in (
        expected_directions.items()
    ):

        information = (
            get_sequence_direction_information(
                direction
            )
        )

        check(
            f"{direction}: correct axis",

            information["axis"] == expected[0],
        )

        check(
            f"{direction}: correct binary relationship",

            information["relationship"] == expected[1],
        )

    # ========================================================
    # 6. INVALID SEQUENCE DIRECTIONS
    # ========================================================

    for value in [

        None,
        10,
        [],
        "",
        "diagonal",
    ]:

        check(
            f"Invalid sequence direction rejected: {value}",

            raises_value_error(
                lambda: get_sequence_direction_information(
                    value
                )
            ),
        )

    # ========================================================
    # 7. DEFAULT PROXIMITY DISTANCES
    # ========================================================

    check(
        "Default near distance is 60 inches",

        get_default_proximity_distance("near") == 60,
    )

    check(
        "Default far distance is 120 inches",

        get_default_proximity_distance("far_from") == 120,
    )

    for value in [

        "between",
        "ordered_sequence",
        "connected",
        None,
    ]:

        check(
            f"Invalid proximity request rejected: {value}",

            raises_value_error(
                lambda: get_default_proximity_distance(
                    value
                )
            ),
        )

    # ========================================================
    # 8. FOUNDATION SUMMARY
    # ========================================================

    summary = get_advanced_spatial_foundation_summary()

    check(
        "Correct foundation version",

        summary["version"] == "1.0",
    )

    check(
        "Correct distance metric",

        summary["distance_metric"]
        == "manhattan_boundary",
    )

    check(
        "Correct distance unit",

        summary["distance_unit"] == "inch",
    )

    check(
        "Near distance conversion consistent",

        summary["default_near_distance_ft"] * 12

        == summary["default_near_distance_inches"],
    )

    check(
        "Far distance conversion consistent",

        summary["default_far_distance_ft"] * 12

        == summary["default_far_distance_inches"],
    )

    check(
        "Default between axis valid",

        summary["default_between_axis"]
        in SUPPORTED_BETWEEN_AXES,
    )

    check(
        "Minimum sequence length is two",

        summary["minimum_sequence_room_count"] == 2,
    )

    check(
        "Mathematical constraints not falsely implemented",

        summary["mathematical_constraints_implemented"]
        is False,
    )

    check(
        "Soft optimization not falsely implemented",

        summary["soft_optimization_implemented"]
        is False,
    )

    check(
        "Summary JSON serializable",

        isinstance(
            json.dumps(summary, allow_nan=False),
            str,
        ),
    )

    # ========================================================
    # 9. CONFIGURATION MUTATION PROTECTION
    # ========================================================

    direction_info = (
        get_sequence_direction_information(
            "left_to_right"
        )
    )

    direction_info["axis"] = "modified"

    check(
        "Original direction mapping protected",

        get_sequence_direction_information(
            "left_to_right"
        )["axis"] == "horizontal",
    )

    summary["relationship_type_mapping"]["near"] = (
        "modified"
    )

    check(
        "Original classification mapping protected",

        classify_advanced_relationship("near")
        == "proximity",
    )

    summary["sequence_direction_mapping"][
        "left_to_right"
    ]["axis"] = "modified"

    check(
        "Original nested sequence mapping protected",

        get_sequence_direction_information(
            "left_to_right"
        )["axis"] == "horizontal",
    )

    # ========================================================
    # 10. FINAL SUMMARY
    # ========================================================

    print("\n===== ADVANCED SPATIAL FOUNDATION SUMMARY =====")

    print(
        json.dumps(
            get_advanced_spatial_foundation_summary(),
            indent=4,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print("\nAll advanced spatial foundation tests passed!")


if __name__ == "__main__":

    main()
