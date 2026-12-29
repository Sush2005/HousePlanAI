
"""
Independent and Solver Distance Comparison Tests
Stage 4 - Milestone 7 - Step 7.2.3
"""

import json

from copy import deepcopy

from itertools import combinations

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (
    create_cp_sat_solver,
    create_room_pair_distance_variables,
    calculate_manhattan_boundary_distance,
    validate_solved_distance_context,
    extract_distance_verification_rectangle,
    extract_solved_room_pair_distance,
    validate_extracted_distance_values,
    compare_room_pair_distance_geometry,
    verify_solved_room_pair_distance,
    summarize_distance_verification_reports,
    verify_all_solved_room_pair_distances,
    verify_fundamental_geometry,
)

from utils.test_cp_sat_distance_variables_v1 import (
    TEST_CONFIG,
    LIVING,
    KITCHEN,
    DINING,
    MASTER,
    create_context,
    fix_rectangle,
    solve_context,
    raises_value_error,
)


def make_rectangle(
    x,
    y,
    width,
    length,
    room_id,
):

    return {
        "room_id": room_id,
        "x": x,
        "y": y,
        "width": width,
        "length": length,
        "unit": "inch",
    }


def make_distance_values(
    horizontal,
    vertical,
    distance,
):

    return {
        "horizontal_gap":
            horizontal,

        "vertical_gap":
            vertical,

        "distance":
            distance,

        "distance_metric":
            "manhattan_boundary",

        "unit":
            "inch",
    }


def main():

    print(
        "\n===== DISTANCE CROSS-VERIFICATION TESTS ====="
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
    # 1. INDEPENDENT COMPARISON TESTS
    # ========================================================

    print("\n===== INDEPENDENT COMPARISON =====")

    a = make_rectangle(
        0, 0, 120, 120, KITCHEN
    )

    b = make_rectangle(
        156, 144, 120, 120, DINING
    )

    correct_values = make_distance_values(
        36, 24, 60
    )

    original_values = deepcopy(
        correct_values
    )

    report = compare_room_pair_distance_geometry(
        a,
        b,
        correct_values,
    )

    check(
        "Correct values verified",

        report["success"] is True,
    )

    check(
        "Horizontal gap matches",

        report["horizontal_gap_matches"],
    )

    check(
        "Vertical gap matches",

        report["vertical_gap_matches"],
    )

    check(
        "Total distance matches",

        report["distance_matches"],
    )

    check(
        "Distance identity valid",

        report["distance_identity_valid"],
    )

    check(
        "Geometry valid",

        report["geometry_valid"],
    )

    check(
        "No violations",

        report["violation_count"] == 0,
    )

    check(
        "Zero maximum difference",

        report["maximum_absolute_difference"] == 0,
    )

    check(
        "Original values unchanged",

        correct_values == original_values,
    )

    check(
        "Report JSON serializable",

        isinstance(
            json.dumps(
                report,
                allow_nan=False,
            ),
            str,
        ),
    )

    # ========================================================
    # 2. CORRUPTED DISTANCE DETECTION
    # ========================================================

    print("\n===== CORRUPTED DISTANCE DETECTION =====")

    cases = [

        (
            "Incorrect horizontal gap",
            40, 24, 64,
            False, True, False,
        ),

        (
            "Incorrect vertical gap",
            36, 30, 66,
            True, False, False,
        ),

        (
            "Incorrect total distance",
            36, 24, 70,
            True, True, False,
        ),

        (
            "Correct total but incorrect components",
            40, 20, 60,
            False, False, True,
        ),

        (
            "Artificially zero distance",
            0, 0, 0,
            False, False, False,
        ),

        (
            "Artificially large distance",
            100, 100, 200,
            False, False, False,
        ),
    ]

    failed_reports = []

    for (
        name,
        horizontal,
        vertical,
        distance,
        horizontal_match,
        vertical_match,
        distance_match,
    ) in cases:

        values = make_distance_values(
            horizontal,
            vertical,
            distance,
        )

        result = (
            compare_room_pair_distance_geometry(
                a,
                b,
                values,
            )
        )

        failed_reports.append(result)

        check(
            f"{name}: rejected",

            result["success"] is False,
        )

        check(
            f"{name}: horizontal comparison",

            result["horizontal_gap_matches"]
            is horizontal_match,
        )

        check(
            f"{name}: vertical comparison",

            result["vertical_gap_matches"]
            is vertical_match,
        )

        check(
            f"{name}: total comparison",

            result["distance_matches"]
            is distance_match,
        )

        check(
            f"{name}: violations reported",

            result["violation_count"] > 0,
        )

        check(
            f"{name}: difference reported",

            result["maximum_absolute_difference"] > 0,
        )

    # ========================================================
    # 3. INVALID DISTANCE VALUES
    # ========================================================

    print("\n===== INVALID DISTANCE VALUES =====")

    invalid_values = [

        None,

        [],

        {},

        {
            **correct_values,
            "horizontal_gap": -1,
        },

        {
            **correct_values,
            "vertical_gap": 2.5,
        },

        {
            **correct_values,
            "distance": True,
        },

        {
            **correct_values,
            "distance": "60",
        },

        {
            **correct_values,
            "unit": "ft",
        },

        {
            **correct_values,
            "distance_metric": "euclidean",
        },
    ]

    for index, values in enumerate(
        invalid_values,
        start=1,
    ):

        check(
            f"Invalid values {index} rejected",

            raises_value_error(
                lambda: (
                    validate_extracted_distance_values(
                        values
                    )
                )
            ),
        )

    # ========================================================
    # 4. ZERO DISTANCE AND OVERLAP
    # ========================================================

    print("\n===== ZERO DISTANCE AND OVERLAP =====")

    zero_values = make_distance_values(
        0, 0, 0
    )

    touching = make_rectangle(
        120, 0, 120, 120, DINING
    )

    corner = make_rectangle(
        120, 120, 120, 120, DINING
    )

    overlapping = make_rectangle(
        60, 60, 120, 120, DINING
    )

    for name, rectangle in (
        ("Shared wall", touching),
        ("Corner contact", corner),
    ):

        result = (
            compare_room_pair_distance_geometry(
                a,
                rectangle,
                zero_values,
            )
        )

        check(
            f"{name}: valid zero distance",

            result["success"] is True,
        )

        check(
            f"{name}: valid geometry",

            result["geometry_valid"] is True,
        )

    result = compare_room_pair_distance_geometry(
        a,
        overlapping,
        zero_values,
    )

    check(
        "Overlap: numerical values match",

        result["all_values_match"] is True,
    )

    check(
        "Overlap: geometry invalid",

        result["geometry_valid"] is False,
    )

    check(
        "Overlap: verification rejected",

        result["success"] is False,
    )

    check(
        "Overlap: correct violation type",

        any(
            item["type"] == "interior_overlap"
            for item in result["violations"]
        ),
    )

    # ========================================================
    # 5. SOLVER STATUS SAFETY
    # ========================================================

    print("\n===== SOLVER STATUS SAFETY =====")

    context = create_context()

    unsolved_solver = create_cp_sat_solver(
        TEST_CONFIG
    )

    check(
        "Unsolved solver rejected",

        raises_value_error(
            lambda: validate_solved_distance_context(
                context,
                unsolved_solver,
            )
        ),
    )

    check(
        "Invalid solver rejected",

        raises_value_error(
            lambda: validate_solved_distance_context(
                context,
                None,
            )
        ),
    )

    infeasible_context = create_context()

    variable = infeasible_context[
        "room_variables"
    ][KITCHEN]["x"]

    infeasible_context["model"].add(
        variable == 0
    )

    infeasible_context["model"].add(
        variable == 1
    )

    solver, status = solve_context(
        infeasible_context
    )

    check(
        "Contradictory model is infeasible",

        status == cp_model.INFEASIBLE,
    )

    check(
        "Infeasible solution extraction rejected",

        raises_value_error(
            lambda: validate_solved_distance_context(
                infeasible_context,
                solver,
            )
        ),
    )

    # ========================================================
    # 6. FIXED GEOMETRY CROSS-VERIFICATION
    # ========================================================

    print("\n===== FIXED GEOMETRY VERIFICATION =====")

    context = create_context()

    create_room_pair_distance_variables(
        context,
        KITCHEN,
        DINING,
    )

    fix_rectangle(
        context,
        KITCHEN,
        0, 0, 120, 120,
    )

    fix_rectangle(
        context,
        DINING,
        156, 144, 120, 120,
    )

    solver, status = solve_context(
        context
    )

    check(
        "Fixed geometry solution available",

        status in (
            cp_model.OPTIMAL,
            cp_model.FEASIBLE,
        ),
    )

    values = extract_solved_room_pair_distance(
        context,
        solver,
        KITCHEN,
        DINING,
    )

    check(
        "Extracted horizontal gap is 36",

        values["horizontal_gap"] == 36,
    )

    check(
        "Extracted vertical gap is 24",

        values["vertical_gap"] == 24,
    )

    check(
        "Extracted distance is 60",

        values["distance"] == 60,
    )

    rectangle = (
        extract_distance_verification_rectangle(
            context,
            solver,
            KITCHEN,
        )
    )

    check(
        "Extracted rectangle correct",

        (
            rectangle["x"],
            rectangle["y"],
            rectangle["width"],
            rectangle["length"],
        ) == (0, 0, 120, 120),
    )

    fixed_report = (
        verify_solved_room_pair_distance(
            context,
            solver,
            KITCHEN,
            DINING,
        )
    )

    check(
        "Fixed geometry independently verified",

        fixed_report["success"] is True,
    )

    reverse_report = (
        verify_solved_room_pair_distance(
            context,
            solver,
            DINING,
            KITCHEN,
        )
    )

    check(
        "Reversed pair produces identical report",

        reverse_report == fixed_report,
    )

    check(
        "Unknown room extraction rejected",

        raises_value_error(
            lambda: (
                extract_distance_verification_rectangle(
                    context,
                    solver,
                    "unknown",
                )
            )
        ),
    )

    check(
        "Unregistered distance pair rejected",

        raises_value_error(
            lambda: extract_solved_room_pair_distance(
                context,
                solver,
                LIVING,
                MASTER,
            )
        ),
    )

    # ========================================================
    # 7. DYNAMIC MULTIPLE-PAIR VERIFICATION
    # ========================================================

    print("\n===== DYNAMIC MULTIPLE-PAIR VERIFICATION =====")

    dynamic_runs = 3

    total_dynamic_pairs = 0

    for seed in (42, 77, 101):

        context = create_context()

        room_ids = [
            LIVING,
            KITCHEN,
            DINING,
            MASTER,
        ]

        pairs = list(
            combinations(room_ids, 2)
        )

        for source, target in pairs:

            create_room_pair_distance_variables(
                context,
                source,
                target,
            )

        check(
            f"Seed {seed}: six unique pairs",

            len(
                context[
                    "room_pair_distance_variables"
                ]
            ) == 6,
        )

        check(
            f"Seed {seed}: model valid",

            context["model"].validate() == "",
        )

        solver = create_cp_sat_solver(
            {
                **TEST_CONFIG,
                "random_seed": seed,
            }
        )

        status = solver.solve(
            context["model"]
        )

        check(
            f"Seed {seed}: dynamic solution available",

            status in (
                cp_model.OPTIMAL,
                cp_model.FEASIBLE,
            ),
        )

        fundamental = verify_fundamental_geometry(
            context,
            solver,
        )

        check(
            f"Seed {seed}: fundamental geometry valid",

            fundamental["success"] is True,
        )

        summary = (
            verify_all_solved_room_pair_distances(
                context,
                solver,
            )
        )

        check(
            f"Seed {seed}: all pairs verified",

            summary["success"] is True,
        )

        check(
            f"Seed {seed}: six verified pairs",

            summary["verified_pairs"] == 6,
        )

        check(
            f"Seed {seed}: zero failed pairs",

            summary["failed_pairs"] == 0,
        )

        check(
            f"Seed {seed}: zero numerical difference",

            summary[
                "maximum_absolute_difference"
            ] == 0,
        )

        check(
            f"Seed {seed}: 100 percent verification",

            summary[
                "verification_percentage"
            ] == 100.0,
        )

        check(
            f"Seed {seed}: all registered pairs checked",

            summary[
                "all_registered_pairs_checked"
            ] is True,
        )

        check(
            f"Seed {seed}: no violations",

            summary["total_violations"] == 0,
        )

        check(
            f"Seed {seed}: JSON serializable",

            isinstance(
                json.dumps(
                    summary,
                    allow_nan=False,
                ),
                str,
            ),
        )

        for pair_report in summary["reports"]:

            distance_id = pair_report[
                "distance_id"
            ]

            check(
                f"Seed {seed}/{distance_id}: horizontal",

                pair_report[
                    "horizontal_gap_matches"
                ],
            )

            check(
                f"Seed {seed}/{distance_id}: vertical",

                pair_report[
                    "vertical_gap_matches"
                ],
            )

            check(
                f"Seed {seed}/{distance_id}: distance",

                pair_report["distance_matches"],
            )

            check(
                f"Seed {seed}/{distance_id}: geometry",

                pair_report["geometry_valid"],
            )

        total_dynamic_pairs += len(pairs)

    # ========================================================
    # 8. AGGREGATED VERIFICATION REPORTS
    # ========================================================

    print("\n===== AGGREGATED VERIFICATION =====")

    mixed = (
        summarize_distance_verification_reports(
            [
                fixed_report,
                failed_reports[0],
                failed_reports[1],
            ]
        )
    )

    check(
        "Mixed report fails verification",

        mixed["success"] is False,
    )

    check(
        "Mixed report has three pairs",

        mixed["total_pairs"] == 3,
    )

    check(
        "Mixed report has one verified pair",

        mixed["verified_pairs"] == 1,
    )

    check(
        "Mixed report has two failed pairs",

        mixed["failed_pairs"] == 2,
    )

    check(
        "Mixed report percentage correct",

        abs(
            mixed["verification_percentage"]
            - 100.0 / 3
        ) < 1e-9,
    )

    check(
        "Mixed report contains violations",

        mixed["total_violations"] > 0,
    )

    check(
        "Mixed report contains numerical differences",

        mixed["maximum_absolute_difference"] > 0,
    )

    mixed["reports"][0]["success"] = False

    check(
        "Summary protects original reports",

        fixed_report["success"] is True,
    )

    # ========================================================
    # 9. EMPTY DISTANCE CONFIGURATION
    # ========================================================

    print("\n===== EMPTY DISTANCE CONFIGURATION =====")

    context = create_context()

    solver, status = solve_context(
        context
    )

    check(
        "Empty distance configuration feasible",

        status in (
            cp_model.OPTIMAL,
            cp_model.FEASIBLE,
        ),
    )

    empty = (
        verify_all_solved_room_pair_distances(
            context,
            solver,
        )
    )

    check(
        "Empty configuration has no failures",

        empty["success"] is True,
    )

    check(
        "No verification falsely reported",

        empty["verification_performed"] is False,
    )

    check(
        "Empty configuration has zero pairs",

        empty["total_pairs"] == 0,
    )

    check(
        "Empty configuration has zero verified pairs",

        empty["verified_pairs"] == 0,
    )

    check(
        "Empty configuration has no percentage",

        empty["verification_percentage"] is None,
    )

    check(
        "Empty configuration has no violations",

        empty["total_violations"] == 0,
    )

    check(
        "Proximity thresholds not falsely verified",

        empty["proximity_thresholds_verified"]
        is False,
    )

    check(
        "Soft optimization not falsely implemented",

        empty["soft_optimization_implemented"]
        is False,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print(
        "\n===== DISTANCE CROSS-VERIFICATION SUMMARY ====="
    )

    print(
        json.dumps(
            {
                "version": "1.0",

                "distance_metric":
                    "manhattan_boundary",

                "unit":
                    "inch",

                "corrupted_distance_cases_rejected":
                    len(cases),

                "dynamic_solver_runs":
                    dynamic_runs,

                "dynamic_room_pairs_verified":
                    total_dynamic_pairs,

                "maximum_dynamic_distance_difference":
                    0,

                "dynamic_distance_verification_percentage":
                    100.0,

                "independent_distance_implemented":
                    True,

                "cp_sat_distance_implemented":
                    True,

                "distance_cross_verification_implemented":
                    True,

                "proximity_thresholds_implemented":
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
        "\nAll distance cross-verification tests passed!"
    )


if __name__ == "__main__":

    main()
