
"""
Independent Rectangle Distance Geometry Tests
Stage 4 - Milestone 7 - Step 7.2.1
"""

import json

from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    normalize_distance_rectangle,
    calculate_interval_gap,
    calculate_manhattan_boundary_distance,
    evaluate_proximity_distance_requirement,
)


def make_rectangle(
    x,
    y,
    width,
    length,
    room_id=None,
):

    return {
        "room_id": room_id,
        "x": x,
        "y": y,
        "width": width,
        "length": length,
        "unit": "inch",
    }


def raises_value_error(function):

    try:
        function()

    except ValueError:
        return True

    return False


def main():

    print(
        "\n===== RECTANGLE DISTANCE GEOMETRY TESTS ====="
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

    print("\n===== RECTANGLE NORMALIZATION =====")

    a = make_rectangle(
        0, 0, 120, 96, "room_a"
    )

    normalized = normalize_distance_rectangle(a)

    check(
        "Horizontal endpoint correct",
        normalized["x_end"] == 120,
    )

    check(
        "Vertical endpoint correct",
        normalized["y_end"] == 96,
    )

    check(
        "Room identity preserved",
        normalized["room_id"] == "room_a",
    )

    check(
        "Unit preserved",
        normalized["unit"] == "inch",
    )

    stale = {
        **a,
        "x_end": 999,
        "y_end": 999,
    }

    corrected = normalize_distance_rectangle(
        stale
    )

    check(
        "Stale horizontal endpoint ignored",
        corrected["x_end"] == 120,
    )

    check(
        "Stale vertical endpoint ignored",
        corrected["y_end"] == 96,
    )

    invalid_rectangles = [

        None,

        [],

        "rectangle",

        {},

        {**a, "x": -1},

        {**a, "y": -1},

        {**a, "width": 0},

        {**a, "length": 0},

        {**a, "width": -10},

        {**a, "length": -10},

        {**a, "x": 1.5},

        {**a, "width": True},

        {**a, "length": "96"},

        {**a, "unit": "ft"},

        {**a, "unit": None},
    ]

    for index, rectangle in enumerate(
        invalid_rectangles, start=1
    ):

        check(
            f"Invalid rectangle {index} rejected",

            raises_value_error(
                lambda: normalize_distance_rectangle(
                    rectangle
                )
            ),
        )

    # ========================================================
    # 2. INTERVAL GAP TESTS
    # ========================================================

    print("\n===== INTERVAL GAP TESTS =====")

    interval_cases = [

        ("Separated right", 0, 10, 15, 20, 5),

        ("Separated left", 15, 20, 0, 10, 5),

        ("Touching", 0, 10, 10, 20, 0),

        ("Partial overlap", 0, 10, 5, 15, 0),

        ("Contained interval", 0, 20, 5, 10, 0),

        ("Identical intervals", 0, 10, 0, 10, 0),

        ("Single-inch gap", 0, 10, 11, 20, 1),

        ("Negative coordinates", -10, -5, 0, 5, 5),

        ("Point intervals", 5, 5, 10, 10, 5),
    ]

    for name, sa, ea, sb, eb, expected in (
        interval_cases
    ):

        check(
            name,

            calculate_interval_gap(
                sa, ea, sb, eb
            ) == expected,
        )

    invalid_intervals = [

        (10, 0, 15, 20),

        (0, 10, 20, 15),

        (0.5, 10, 15, 20),

        (False, 10, 15, 20),

        (0, 10, "15", 20),
    ]

    for index, values in enumerate(
        invalid_intervals, start=1
    ):

        check(
            f"Invalid interval {index} rejected",

            raises_value_error(
                lambda: calculate_interval_gap(
                    *values
                )
            ),
        )

    # ========================================================
    # 3. RECTANGLE DISTANCE TESTS
    # ========================================================

    print("\n===== RECTANGLE DISTANCE TESTS =====")

    cases = [

        (
            "Horizontal separation",
            make_rectangle(156, 0, 96, 72),
            36, 0, False,
        ),

        (
            "Vertical separation",
            make_rectangle(0, 120, 96, 72),
            0, 24, False,
        ),

        (
            "Diagonal separation",
            make_rectangle(156, 120, 96, 72),
            36, 24, False,
        ),

        (
            "Shared vertical wall",
            make_rectangle(120, 0, 96, 72),
            0, 0, False,
        ),

        (
            "Shared horizontal wall",
            make_rectangle(0, 96, 96, 72),
            0, 0, False,
        ),

        (
            "Corner contact",
            make_rectangle(120, 96, 96, 72),
            0, 0, False,
        ),

        (
            "Partial interior overlap",
            make_rectangle(60, 48, 96, 72),
            0, 0, True,
        ),

        (
            "Contained rectangle",
            make_rectangle(12, 12, 24, 24),
            0, 0, True,
        ),

        (
            "Identical rectangle",
            deepcopy(a),
            0, 0, True,
        ),

        (
            "Single-inch horizontal gap",
            make_rectangle(121, 0, 96, 72),
            1, 0, False,
        ),

        (
            "Single-inch diagonal gaps",
            make_rectangle(121, 97, 96, 72),
            1, 1, False,
        ),

        (
            "Large separation",
            make_rectangle(1200, 960, 96, 72),
            1080, 864, False,
        ),
    ]

    for name, b, dx, dy, overlap in cases:

        original_a = deepcopy(a)
        original_b = deepcopy(b)

        result = (
            calculate_manhattan_boundary_distance(
                a, b
            )
        )

        reverse = (
            calculate_manhattan_boundary_distance(
                b, a
            )
        )

        check(
            f"{name}: horizontal gap",

            result["horizontal_gap"] == dx,
        )

        check(
            f"{name}: vertical gap",

            result["vertical_gap"] == dy,
        )

        check(
            f"{name}: total distance",

            result["distance"] == dx + dy,
        )

        check(
            f"{name}: feet conversion",

            result["distance_ft"]
            == (dx + dy) / 12.0,
        )

        check(
            f"{name}: overlap detection",

            result["has_interior_overlap"]
            is overlap,
        )

        check(
            f"{name}: zero-distance flag",

            result["has_zero_distance"]
            == (dx + dy == 0),
        )

        check(
            f"{name}: symmetric distance",

            reverse["distance"]
            == result["distance"],
        )

        check(
            f"{name}: inputs unchanged",

            a == original_a
            and b == original_b,
        )

        check(
            f"{name}: correct unit",

            result["unit"] == "inch",
        )

        check(
            f"{name}: JSON serializable",

            isinstance(
                json.dumps(
                    result,
                    allow_nan=False,
                ),
                str,
            ),
        )

    # ========================================================
    # 4. REVERSED AND TRANSLATED GEOMETRY
    # ========================================================

    print("\n===== DISTANCE INVARIANCE =====")

    b = make_rectangle(
        156, 120, 96, 72, "room_b"
    )

    original = (
        calculate_manhattan_boundary_distance(
            a, b
        )
    )

    translated_a = {
        **a,
        "x": a["x"] + 500,
        "y": a["y"] + 700,
    }

    translated_b = {
        **b,
        "x": b["x"] + 500,
        "y": b["y"] + 700,
    }

    translated = (
        calculate_manhattan_boundary_distance(
            translated_a,
            translated_b,
        )
    )

    check(
        "Translation preserves horizontal gap",

        translated["horizontal_gap"]
        == original["horizontal_gap"],
    )

    check(
        "Translation preserves vertical gap",

        translated["vertical_gap"]
        == original["vertical_gap"],
    )

    check(
        "Translation preserves total distance",

        translated["distance"]
        == original["distance"],
    )

    check(
        "Source room identity retained",

        original["source_room_id"] == "room_a",
    )

    check(
        "Target room identity retained",

        original["target_room_id"] == "room_b",
    )

    # ========================================================
    # 5. PROXIMITY REQUIREMENT EVALUATION
    # ========================================================

    print("\n===== PROXIMITY REQUIREMENT TESTS =====")

    # Actual Manhattan distance = 60 inches.

    proximity_cases = [

        ("near", 72, True, 0),

        ("near", 60, True, 0),

        ("near", 48, False, 12),

        ("near", 0, False, 60),

        ("far_from", 48, True, 0),

        ("far_from", 60, True, 0),

        ("far_from", 72, False, 12),

        ("far_from", 0, True, 0),
    ]

    for kind, threshold, satisfied, violation in (
        proximity_cases
    ):

        result = (
            evaluate_proximity_distance_requirement(
                a,
                b,
                kind,
                threshold,
            )
        )

        label = f"{kind}/{threshold}"

        check(
            f"{label}: correct relationship result",

            result["satisfied"] is satisfied,
        )

        check(
            f"{label}: threshold result correct",

            result["threshold_satisfied"]
            is satisfied,
        )

        check(
            f"{label}: actual distance correct",

            result["actual_distance"] == 60,
        )

        check(
            f"{label}: threshold preserved",

            result["distance_threshold"]
            == threshold,
        )

        check(
            f"{label}: violation distance correct",

            result["violation_distance"]
            == violation,
        )

        check(
            f"{label}: geometry valid",

            result["geometry_valid"] is True,
        )

        check(
            f"{label}: correct comparison operator",

            result["distance_operator"]
            == ("<=" if kind == "near" else ">="),
        )

        check(
            f"{label}: JSON serializable",

            isinstance(
                json.dumps(
                    result,
                    allow_nan=False,
                ),
                str,
            ),
        )

    # ========================================================
    # 6. ZERO DISTANCE AND OVERLAP SAFETY
    # ========================================================

    print("\n===== ZERO DISTANCE AND OVERLAP =====")

    touching = make_rectangle(
        120, 0, 96, 72
    )

    result = evaluate_proximity_distance_requirement(
        a, touching, "near", 0
    )

    check(
        "Zero-distance near accepts shared wall",

        result["satisfied"] is True,
    )

    check(
        "Shared wall has valid geometry",

        result["geometry_valid"] is True,
    )

    corner = make_rectangle(
        120, 96, 96, 72
    )

    result = evaluate_proximity_distance_requirement(
        a, corner, "near", 0
    )

    check(
        "Zero-distance near accepts corner contact",

        result["satisfied"] is True,
    )

    overlapping = make_rectangle(
        60, 48, 96, 72
    )

    result = evaluate_proximity_distance_requirement(
        a, overlapping, "near", 60
    )

    check(
        "Overlapping rectangles have zero distance",

        result["actual_distance"] == 0,
    )

    check(
        "Numerical threshold may still be satisfied",

        result["threshold_satisfied"] is True,
    )

    check(
        "Interior overlap makes geometry invalid",

        result["geometry_valid"] is False,
    )

    check(
        "Overlapping geometry cannot pass evaluation",

        result["satisfied"] is False,
    )

    check(
        "Overlap area correctly calculated",

        result["geometry"]["overlap_area"]
        == 60 * 48,
    )

    result = evaluate_proximity_distance_requirement(
        a, overlapping, "far_from", 0
    )

    check(
        "Zero far threshold does not permit overlap",

        result["satisfied"] is False,
    )

    # ========================================================
    # 7. INVALID PROXIMITY REQUIREMENTS
    # ========================================================

    print("\n===== INVALID PROXIMITY REQUIREMENTS =====")

    for kind in [
        None,
        "",
        "connected",
        "between",
        "NEAR",
        [],
    ]:

        check(
            f"Invalid relationship rejected: {kind}",

            raises_value_error(
                lambda: (
                    evaluate_proximity_distance_requirement(
                        a, b, kind, 60
                    )
                )
            ),
        )

    for threshold in [
        -1,
        2.5,
        True,
        "60",
        None,
        float("inf"),
        float("nan"),
    ]:

        check(
            f"Invalid threshold rejected: {threshold}",

            raises_value_error(
                lambda: (
                    evaluate_proximity_distance_requirement(
                        a, b, "near", threshold
                    )
                )
            ),
        )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print("\n===== DISTANCE GEOMETRY SUMMARY =====")

    print(
        json.dumps(
            {
                "distance_metric":
                    "manhattan_boundary",

                "distance_unit":
                    "inch",

                "rectangle_configurations":
                    len(cases),

                "proximity_configurations":
                    len(proximity_cases),

                "independent_geometry_implemented":
                    True,

                "cp_sat_distance_constraints_implemented":
                    False,

                "soft_optimization_implemented":
                    False,

                "tests_passed":
                    passed,
            },
            indent=4,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll rectangle distance geometry tests passed!"
    )


if __name__ == "__main__":

    main()
