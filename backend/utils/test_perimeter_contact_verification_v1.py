
"""
Building Perimeter Contact Verification Tests
==============================================

Stage 4 - Milestone 6 - Step 6.7.2
"""

import json
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    get_building_perimeter_segments,
    identify_building_perimeter_side,
    verify_perimeter_indoor_containment,
    verify_perimeter_outdoor_exclusion,
    verify_indoor_outdoor_perimeter_contact,
    verify_spatial_perimeter_requirement,
)

from utils.test_spatial_connectivity_classification_v1 import (
    create_context,
    LIVING,
    GARDEN,
    KITCHEN,
)

from utils.test_reified_contact_constraints_v1 import (
    raises_value_error,
)


def rectangle(x, y, width, length):

    return {
        "x": x,
        "y": y,
        "width": width,
        "length": length,
    }


BUILDING = rectangle(
    100, 100, 400, 300
)


CONTACT_CASES = {

    "left": (
        rectangle(100, 150, 120, 120),
        rectangle(20, 170, 80, 80),
    ),

    "right": (
        rectangle(380, 150, 120, 120),
        rectangle(500, 170, 80, 80),
    ),

    "rear": (
        rectangle(200, 100, 120, 120),
        rectangle(220, 20, 80, 80),
    ),

    "front": (
        rectangle(200, 280, 120, 120),
        rectangle(220, 400, 80, 80),
    ),
}


def main():

    print(
        "\n===== PERIMETER CONTACT "
        "VERIFICATION TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(
            f"Test {passed}: {name} - PASS"
        )

    # ========================================================
    # 1. BUILDING PERIMETER SEGMENTS
    # ========================================================

    print("\n--- Building perimeter segments ---")

    perimeter = get_building_perimeter_segments(
        BUILDING
    )

    check(
        "Four perimeter segments generated",
        len(perimeter) == 4,
    )

    check(
        "Left perimeter coordinate",
        perimeter["left"]["coordinate"] == 100,
    )

    check(
        "Right perimeter coordinate",
        perimeter["right"]["coordinate"] == 500,
    )

    check(
        "Rear perimeter coordinate",
        perimeter["rear"]["coordinate"] == 100,
    )

    check(
        "Front perimeter coordinate",
        perimeter["front"]["coordinate"] == 400,
    )

    check(
        "Vertical perimeter range correct",
        perimeter["left"]["start"] == 100
        and perimeter["left"]["end"] == 400,
    )

    check(
        "Horizontal perimeter range correct",
        perimeter["rear"]["start"] == 100
        and perimeter["rear"]["end"] == 500,
    )

    # ========================================================
    # 2. ALL FOUR PERIMETER CONTACT SIDES
    # ========================================================

    print("\n--- Four perimeter contact sides ---")

    for side, pair in CONTACT_CASES.items():

        indoor, outdoor = pair

        report = (
            verify_indoor_outdoor_perimeter_contact(
                indoor,
                outdoor,
                BUILDING,
            )
        )

        check(
            f"{side}: valid perimeter contact",
            report["success"],
        )

        check(
            f"{side}: indoor containment valid",
            report["indoor_contained"],
        )

        check(
            f"{side}: outdoor exclusion valid",
            report["outdoor_excluded"],
        )

        check(
            f"{side}: shared boundary satisfied",
            report["shared_boundary_satisfied"],
        )

        check(
            f"{side}: exactly one perimeter boundary",
            report["perimeter_boundary_count"] == 1,
        )

        boundary = report[
            "perimeter_boundaries"
        ][0]

        check(
            f"{side}: correct building side",
            boundary["building_side"] == side,
        )

        check(
            f"{side}: shared length correct",
            boundary["shared_length"] == 80,
        )

        check(
            f"{side}: no violations",
            report["violation_count"] == 0,
        )

    # ========================================================
    # 3. INVALID SPATIAL GEOMETRY
    # ========================================================

    print("\n--- Invalid spatial geometry ---")

    indoor = rectangle(
        380, 150, 120, 120
    )

    overlapping_outdoor = rectangle(
        480, 170, 80, 80
    )

    report = (
        verify_indoor_outdoor_perimeter_contact(
            indoor,
            overlapping_outdoor,
            BUILDING,
        )
    )

    check(
        "Outdoor overlap rejected",
        not report["success"],
    )

    check(
        "Outdoor exclusion failure identified",
        not report["outdoor_excluded"],
    )

    check(
        "Outdoor overlap area correct",
        report["outdoor_report"]["overlap_area"]
        == 1600,
    )

    outside_indoor = rectangle(
        400, 150, 120, 120
    )

    report = (
        verify_indoor_outdoor_perimeter_contact(
            outside_indoor,
            rectangle(520, 170, 80, 80),
            BUILDING,
        )
    )

    check(
        "Indoor room outside building rejected",
        not report["success"],
    )

    check(
        "Indoor containment failure identified",
        not report["indoor_contained"],
    )

    report = (
        verify_indoor_outdoor_perimeter_contact(
            rectangle(350, 150, 120, 120),
            rectangle(500, 170, 80, 80),
            BUILDING,
        )
    )

    check(
        "Building contact without room contact rejected",
        not report["success"],
    )

    check(
        "Missing room contact identified",
        not report["shared_boundary_satisfied"],
    )

    report = (
        verify_indoor_outdoor_perimeter_contact(
            indoor,
            rectangle(501, 170, 80, 80),
            BUILDING,
        )
    )

    check(
        "One-inch gap rejected",
        not report["success"],
    )

    report = (
        verify_indoor_outdoor_perimeter_contact(
            indoor,
            rectangle(500, 270, 80, 80),
            BUILDING,
        )
    )

    check(
        "Corner contact rejected",
        not report["success"],
    )

    # ========================================================
    # 4. CONTACT LENGTH THRESHOLDS
    # ========================================================

    print("\n--- Perimeter contact thresholds ---")

    for length in (35, 36, 37):

        outdoor = rectangle(
            500,
            270 - length,
            80,
            80,
        )

        report = (
            verify_indoor_outdoor_perimeter_contact(
                indoor,
                outdoor,
                BUILDING,
            )
        )

        expected = length >= 36

        check(
            f"{length} inches: threshold correct",
            report["success"] == expected,
        )

        check(
            f"{length} inches: perimeter result correct",
            report["perimeter_contact_satisfied"]
            == expected,
        )

    # ========================================================
    # 5. ALLOWED CONTACT SIDES
    # ========================================================

    print("\n--- Allowed perimeter sides ---")

    indoor, outdoor = CONTACT_CASES["right"]

    report = (
        verify_indoor_outdoor_perimeter_contact(
            indoor,
            outdoor,
            BUILDING,
            allowed_sides=["right"],
        )
    )

    check(
        "Correct allowed side accepted",
        report["success"],
    )

    report = (
        verify_indoor_outdoor_perimeter_contact(
            indoor,
            outdoor,
            BUILDING,
            allowed_sides=["left"],
        )
    )

    check(
        "Incorrect allowed side rejected",
        not report["success"],
    )

    check(
        "Incorrect side has no valid perimeter contact",
        not report["perimeter_contact_satisfied"],
    )

    report = (
        verify_indoor_outdoor_perimeter_contact(
            indoor,
            outdoor,
            BUILDING,
            minimum=80,
        )
    )

    check(
        "Exact custom minimum accepted",
        report["success"],
    )

    report = (
        verify_indoor_outdoor_perimeter_contact(
            indoor,
            outdoor,
            BUILDING,
            minimum=81,
        )
    )

    check(
        "Excessive custom minimum rejected",
        not report["success"],
    )

    # ========================================================
    # 6. PERIMETER SEGMENT MATCHING
    # ========================================================

    print("\n--- Perimeter segment matching ---")

    boundary = {
        "orientation": "vertical",
        "coordinate": 500,
        "start_point": {
            "x": 500,
            "y": 150,
        },
        "end_point": {
            "x": 500,
            "y": 230,
        },
    }

    check(
        "Valid perimeter segment identified",
        identify_building_perimeter_side(
            boundary,
            BUILDING,
        ) == "right",
    )

    outside_segment = deepcopy(boundary)

    outside_segment["end_point"]["y"] = 420

    check(
        "Segment extending beyond perimeter rejected",
        identify_building_perimeter_side(
            outside_segment,
            BUILDING,
        ) is None,
    )

    internal_segment = deepcopy(boundary)

    internal_segment["coordinate"] = 400
    internal_segment["start_point"]["x"] = 400
    internal_segment["end_point"]["x"] = 400

    check(
        "Internal boundary not classified as perimeter",
        identify_building_perimeter_side(
            internal_segment,
            BUILDING,
        ) is None,
    )

    # ========================================================
    # 7. ORIGINAL RELATIONSHIP DIRECTION
    # ========================================================

    print("\n--- Relationship direction preservation ---")

    context = create_context()

    rectangles = {
        LIVING: indoor,
        GARDEN: outdoor,
    }

    forward = {
        "source": LIVING,
        "target": GARDEN,
        "type": "access",
        "contact_id": 1,
        "minimum_required": 36,
        "allowed_sides": ["right"],
        "requires_direct_access": True,
    }

    reverse = {
        "source": GARDEN,
        "target": LIVING,
        "type": "attachment",
        "contact_id": 1,
        "minimum_required": 36,
        "allowed_sides": ["left"],
        "requires_direct_access": True,
    }

    forward_report = (
        verify_spatial_perimeter_requirement(
            context,
            forward,
            rectangles,
            BUILDING,
        )
    )

    reverse_report = (
        verify_spatial_perimeter_requirement(
            context,
            reverse,
            rectangles,
            BUILDING,
        )
    )

    check(
        "Forward requirement verified",
        forward_report["success"],
    )

    check(
        "Reverse requirement verified",
        reverse_report["success"],
    )

    check(
        "Reverse allowed side transformed correctly",
        reverse_report["allowed_sides"] == ["right"],
    )

    check(
        "Original allowed side preserved",
        reverse_report["original_allowed_sides"]
        == ["left"],
    )

    check(
        "Original source and target preserved",
        reverse_report["source"] == GARDEN
        and reverse_report["target"] == LIVING,
    )

    check(
        "Indoor identity preserved",
        reverse_report["indoor_room"] == LIVING,
    )

    check(
        "Outdoor identity preserved",
        reverse_report["outdoor_room"] == GARDEN,
    )

    check(
        "Direct access semantics preserved",
        reverse_report["requires_direct_access"],
    )

    check(
        "Doors not falsely verified",
        not reverse_report["doors_verified"],
    )

    # ========================================================
    # 8. INPUT VALIDATION
    # ========================================================

    print("\n--- Invalid inputs ---")

    check(
        "Zero minimum rejected",
        raises_value_error(
            lambda: (
                verify_indoor_outdoor_perimeter_contact(
                    indoor,
                    outdoor,
                    BUILDING,
                    minimum=0,
                )
            )
        ),
    )

    check(
        "Invalid side rejected",
        raises_value_error(
            lambda: (
                verify_indoor_outdoor_perimeter_contact(
                    indoor,
                    outdoor,
                    BUILDING,
                    allowed_sides=["diagonal"],
                )
            )
        ),
    )

    check(
        "Missing geometry rejected",
        raises_value_error(
            lambda: verify_spatial_perimeter_requirement(
                context,
                forward,
                {},
                BUILDING,
            )
        ),
    )

    indoor_requirement = {
        **forward,
        "target": KITCHEN,
    }

    check(
        "Indoor-only requirement rejected",
        raises_value_error(
            lambda: verify_spatial_perimeter_requirement(
                context,
                indoor_requirement,
                rectangles,
                BUILDING,
            )
        ),
    )

    # ========================================================
    # 9. INPUT PRESERVATION
    # ========================================================

    print("\n--- Input preservation ---")

    original_indoor = deepcopy(indoor)
    original_outdoor = deepcopy(outdoor)
    original_building = deepcopy(BUILDING)
    original_requirement = deepcopy(reverse)

    summary = verify_spatial_perimeter_requirement(
        context,
        reverse,
        rectangles,
        BUILDING,
    )

    check(
        "Indoor rectangle unchanged",
        indoor == original_indoor,
    )

    check(
        "Outdoor rectangle unchanged",
        outdoor == original_outdoor,
    )

    check(
        "Building footprint unchanged",
        BUILDING == original_building,
    )

    check(
        "Original requirement unchanged",
        reverse == original_requirement,
    )

    check(
        "Report JSON serialization",
        json.loads(json.dumps(summary)) == summary,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print("\n===== PERIMETER VERIFICATION SUMMARY =====")

    print(json.dumps(summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll perimeter contact verification "
        "tests passed!"
    )


if __name__ == "__main__":

    main()
