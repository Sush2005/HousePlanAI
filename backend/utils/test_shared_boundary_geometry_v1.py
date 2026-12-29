
"""
Shared Boundary Geometry Tests
==============================

Stage 4 - Milestone 6 - Step 6.2
"""

import json
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    normalize_contact_rectangle,
    calculate_interval_overlap,
    calculate_shared_boundaries,
    evaluate_shared_boundary_requirement,
)


def rectangle(
    room_id,
    x,
    y,
    width,
    length,
):
    return {
        "room_id": room_id,
        "x": x,
        "y": y,
        "width": width,
        "length": length,
    }


def raises_value_error(function):

    try:
        function()

    except ValueError:
        return True

    return False


def main():

    print(
        "\n===== SHARED BOUNDARY GEOMETRY TESTS ====="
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
    # 1. RECTANGLE NORMALIZATION
    # ========================================================

    print("\n--- Rectangle normalization ---")

    a = rectangle(
        "room_a",
        100,
        100,
        120,
        120,
    )

    normalized = normalize_contact_rectangle(a)

    check(
        "Horizontal endpoint calculated",
        normalized["x_end"] == 220,
    )

    check(
        "Vertical endpoint calculated",
        normalized["y_end"] == 220,
    )

    check(
        "Solver unit preserved",
        normalized["unit"] == "inch",
    )

    incorrect = deepcopy(a)

    incorrect["x_end"] = 999

    check(
        "Stored endpoint independently recalculated",
        normalize_contact_rectangle(
            incorrect
        )["x_end"] == 220,
    )

    # ========================================================
    # 2. INTERVAL OVERLAP
    # ========================================================

    print("\n--- Interval overlap ---")

    result = calculate_interval_overlap(
        0, 120, 48, 144
    )

    check(
        "Partial overlap length",
        result["length"] == 72,
    )

    check(
        "Overlap start",
        result["start"] == 48,
    )

    check(
        "Overlap end",
        result["end"] == 120,
    )

    check(
        "Contained interval",
        calculate_interval_overlap(
            0, 120, 20, 80
        )["length"] == 60,
    )

    check(
        "Identical intervals",
        calculate_interval_overlap(
            0, 120, 0, 120
        )["length"] == 120,
    )

    check(
        "Disjoint intervals",
        calculate_interval_overlap(
            0, 30, 40, 80
        )["length"] == 0,
    )

    check(
        "Point contact detected",
        calculate_interval_overlap(
            0, 30, 30, 80
        )["touches_at_point"],
    )

    # ========================================================
    # 3. FOUR CONTACT SIDES
    # ========================================================

    print("\n--- Four contact sides ---")

    cases = [

        (
            "left",
            "right",
            rectangle(
                "room_b", 40, 130, 60, 60
            ),
            "vertical",
            100,
        ),

        (
            "right",
            "left",
            rectangle(
                "room_b", 220, 130, 60, 60
            ),
            "vertical",
            220,
        ),

        (
            "rear",
            "front",
            rectangle(
                "room_b", 130, 40, 60, 60
            ),
            "horizontal",
            100,
        ),

        (
            "front",
            "rear",
            rectangle(
                "room_b", 130, 220, 60, 60
            ),
            "horizontal",
            220,
        ),
    ]

    for (
        side,
        opposite,
        b,
        orientation,
        coordinate,
    ) in cases:

        result = calculate_shared_boundaries(
            a, b
        )

        check(
            f"{side}: usable contact",
            result["has_usable_boundary"],
        )

        check(
            f"{side}: one boundary",
            result["boundary_count"] == 1,
        )

        boundary = result["boundaries"][0]

        check(
            f"{side}: source side correct",
            boundary["source_side"] == side,
        )

        check(
            f"{side}: target side correct",
            boundary["target_side"] == opposite,
        )

        check(
            f"{side}: shared length correct",
            boundary["shared_length"] == 60,
        )

        check(
            f"{side}: orientation correct",
            boundary["orientation"] == orientation,
        )

        check(
            f"{side}: boundary coordinate correct",
            boundary["coordinate"] == coordinate,
        )

        reversed_result = (
            calculate_shared_boundaries(b, a)
        )

        check(
            f"{side}: reverse contact consistent",
            reversed_result["boundaries"][0][
                "source_side"
            ] == opposite

            and reversed_result[
                "maximum_shared_length"
            ] == 60,
        )

    # ========================================================
    # 4. CONTACT LENGTH THRESHOLDS
    # ========================================================

    print("\n--- Contact length thresholds ---")

    for length in (35, 36, 37):

        b = rectangle(
            "room_b",
            220,
            220 - length,
            60,
            60,
        )

        result = calculate_shared_boundaries(
            a, b
        )

        check(
            f"{length} inches: length correct",
            result["maximum_shared_length"]
            == length,
        )

        check(
            f"{length} inches: threshold correct",
            result["has_usable_boundary"]
            == (length >= 36),
        )

    # ========================================================
    # 5. CORNER, GAP AND OVERLAP
    # ========================================================

    print("\n--- Invalid contact geometry ---")

    corner = rectangle(
        "room_b", 220, 220, 60, 60
    )

    result = calculate_shared_boundaries(
        a, corner
    )

    check(
        "Corner contact classified",
        result["contact_type"]
        == "corner_contact",
    )

    check(
        "Corner has no shared boundary",
        not result["has_shared_boundary"],
    )

    check(
        "Corner not usable",
        not result["has_usable_boundary"],
    )

    disconnected = rectangle(
        "room_b", 221, 130, 60, 60
    )

    result = calculate_shared_boundaries(
        a, disconnected
    )

    check(
        "One-inch gap detected",
        result["contact_type"]
        == "disconnected",
    )

    check(
        "Gap has no usable boundary",
        not result["has_usable_boundary"],
    )

    overlapping = rectangle(
        "room_b", 219, 130, 60, 60
    )

    result = calculate_shared_boundaries(
        a, overlapping
    )

    check(
        "Interior overlap detected",
        result["has_interior_overlap"],
    )

    check(
        "Overlapping rooms classified",
        result["contact_type"]
        == "overlapping",
    )

    check(
        "Overlapping rooms not certified",
        not result["has_usable_boundary"],
    )

    # ========================================================
    # 6. BOUNDARY SEGMENT COORDINATES
    # ========================================================

    print("\n--- Boundary segment coordinates ---")

    b = rectangle(
        "room_b", 220, 130, 60, 60
    )

    original_a = deepcopy(a)
    original_b = deepcopy(b)

    result = calculate_shared_boundaries(
        a, b
    )

    boundary = result["boundaries"][0]

    check(
        "Boundary starting point correct",
        boundary["start_point"]
        == {"x": 220, "y": 130},
    )

    check(
        "Boundary ending point correct",
        boundary["end_point"]
        == {"x": 220, "y": 190},
    )

    check(
        "Feet conversion correct",
        boundary["shared_length_ft"] == 5.0,
    )

    check(
        "Source rectangle unchanged",
        a == original_a,
    )

    check(
        "Target rectangle unchanged",
        b == original_b,
    )

    # ========================================================
    # 7. REQUIREMENT EVALUATION
    # ========================================================

    print("\n--- Requirement evaluation ---")

    check(
        "Default contact requirement satisfied",
        evaluate_shared_boundary_requirement(
            a, b
        )["satisfied"],
    )

    check(
        "Right-side requirement satisfied",
        evaluate_shared_boundary_requirement(
            a,
            b,
            allowed_sides=["right"],
        )["satisfied"],
    )

    check(
        "Incorrect side rejected",
        not evaluate_shared_boundary_requirement(
            a,
            b,
            allowed_sides=["left"],
        )["satisfied"],
    )

    check(
        "Custom exact threshold accepted",
        evaluate_shared_boundary_requirement(
            a,
            b,
            minimum=60,
        )["satisfied"],
    )

    check(
        "Custom excessive threshold rejected",
        not evaluate_shared_boundary_requirement(
            a,
            b,
            minimum=61,
        )["satisfied"],
    )

    check(
        "Duplicate allowed sides normalized",
        evaluate_shared_boundary_requirement(
            a,
            b,
            allowed_sides=["right", "right"],
        )["allowed_sides"] == ["right"],
    )

    # ========================================================
    # 8. INVALID INPUTS
    # ========================================================

    print("\n--- Invalid inputs ---")

    check(
        "Missing rectangle fields rejected",
        raises_value_error(
            lambda: normalize_contact_rectangle({})
        ),
    )

    check(
        "Negative coordinate rejected",
        raises_value_error(
            lambda: normalize_contact_rectangle(
                rectangle("bad", -1, 0, 60, 60)
            )
        ),
    )

    check(
        "Zero width rejected",
        raises_value_error(
            lambda: normalize_contact_rectangle(
                rectangle("bad", 0, 0, 0, 60)
            )
        ),
    )

    check(
        "Negative length rejected",
        raises_value_error(
            lambda: normalize_contact_rectangle(
                rectangle("bad", 0, 0, 60, -1)
            )
        ),
    )

    check(
        "Non-integer dimension rejected",
        raises_value_error(
            lambda: normalize_contact_rectangle(
                rectangle("bad", 0, 0, 60.5, 60)
            )
        ),
    )

    check(
        "Boolean dimension rejected",
        raises_value_error(
            lambda: normalize_contact_rectangle(
                rectangle("bad", 0, 0, True, 60)
            )
        ),
    )

    check(
        "Reversed interval rejected",
        raises_value_error(
            lambda: calculate_interval_overlap(
                50, 10, 0, 60
            )
        ),
    )

    check(
        "Zero minimum rejected",
        raises_value_error(
            lambda: calculate_shared_boundaries(
                a, b, minimum=0
            )
        ),
    )

    check(
        "Negative minimum rejected",
        raises_value_error(
            lambda: calculate_shared_boundaries(
                a, b, minimum=-1
            )
        ),
    )

    check(
        "Invalid contact side rejected",
        raises_value_error(
            lambda: evaluate_shared_boundary_requirement(
                a,
                b,
                allowed_sides=["diagonal"],
            )
        ),
    )

    check(
        "Empty allowed sides rejected",
        raises_value_error(
            lambda: evaluate_shared_boundary_requirement(
                a,
                b,
                allowed_sides=[],
            )
        ),
    )

    check(
        "Self-contact rejected",
        raises_value_error(
            lambda: calculate_shared_boundaries(
                a, a
            )
        ),
    )

    # ========================================================
    # 9. SERIALIZATION
    # ========================================================

    check(
        "Geometry report JSON serialization",
        json.loads(json.dumps(result)) == result,
    )

    print("\n===== SHARED BOUNDARY SUMMARY =====")

    print(
        json.dumps(
            result,
            indent=4,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll shared boundary geometry tests passed!"
    )


if __name__ == "__main__":

    main()
