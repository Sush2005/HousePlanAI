
"""
Independent Near Constraint Verification Tests

Stage 4 - Milestone 7 - Step 7.3.3
"""

import json

from copy import deepcopy

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (
    add_hard_near_constraint,
    add_all_hard_near_constraints,
    verify_individual_near_geometry,
    verify_hard_near_geometry,
    verify_near_batch_constraint_coverage,
    extract_near_verification_rectangles,
    verify_solved_hard_near_constraints,
    verify_fundamental_geometry,
)

from utils.test_cp_sat_distance_variables_v1 import (
    LIVING,
    KITCHEN,
    DINING,
    MASTER,
    create_context,
    fix_rectangle,
    solve_context,
    raises_value_error,
)

from utils.test_individual_near_constraints_v1 import (
    make_near_relationship,
)

from utils.test_batch_near_constraints_v1 import (
    make_multiple_requirements,
    get_model_counts,
)


# ============================================================
# TEST HELPERS
# ============================================================

def make_rectangle(
    room_id,
    x,
    y,
    width=120,
    length=120,
):

    return {

        "room_id": room_id,

        "x": x,

        "y": y,

        "width": width,

        "length": length,

        "unit": "inch",
    }


def make_pair_geometry(distance=60):

    return {

        KITCHEN: make_rectangle(
            KITCHEN, 0, 0
        ),

        DINING: make_rectangle(
            DINING, 120 + distance, 0
        ),
    }


def make_batch_context():

    context = create_context()

    requirements = make_multiple_requirements()

    add_all_hard_near_constraints(
        context,
        requirements,
    )

    return context, requirements


def find_registry_record(context, category):

    return next(

        record

        for record in context[
            "constraint_registry"
        ]

        if record.get("category") == category
    )


# ============================================================
# MAIN TEST RUNNER
# ============================================================

def main():

    print(
        "\n===== INDEPENDENT NEAR VERIFICATION TESTS ====="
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
    # 1. INDIVIDUAL GEOMETRY VERIFICATION
    # ========================================================

    print("\n===== INDIVIDUAL GEOMETRY VERIFICATION =====")

    context = create_context()

    cases = [

        ("Zero distance", 0, 60, True),

        ("Below threshold", 36, 60, True),

        ("Exactly threshold", 60, 60, True),

        ("One-inch violation", 61, 60, False),

        ("Large violation", 120, 60, False),

        ("Zero threshold satisfied", 0, 0, True),

        ("Zero threshold violated", 1, 0, False),

        ("One-inch threshold", 1, 1, True),
    ]

    for name, actual, maximum, expected in cases:

        rectangles = make_pair_geometry(actual)

        relationship = make_near_relationship(
            distance=maximum
        )

        report = verify_individual_near_geometry(

            context,

            relationship,

            rectangles,
        )

        check(
            f"{name}: correct result",

            report["success"] == expected,
        )

        check(
            f"{name}: satisfaction correct",

            report["satisfied"] == expected,
        )

        check(
            f"{name}: exact distance",

            report["actual_distance"] == actual,
        )

        check(
            f"{name}: correct violation magnitude",

            report["violation_distance"]
            == max(0, actual - maximum),
        )

        check(
            f"{name}: valid geometry",

            report["geometry_valid"] is True,
        )

        check(
            f"{name}: independent calculation",

            report["independent_geometry_calculation"]
            is True

            and report["solver_distance_variables_used"]
            is False,
        )

    # ========================================================
    # 2. DIAGONAL AND REVERSED GEOMETRY
    # ========================================================

    print("\n===== DIAGONAL AND REVERSED GEOMETRY =====")

    rectangles = {

        KITCHEN: make_rectangle(
            KITCHEN, 0, 0
        ),

        DINING: make_rectangle(
            DINING, 156, 144
        ),
    }

    forward = verify_individual_near_geometry(

        context,

        make_near_relationship(
            KITCHEN, DINING, 60
        ),

        rectangles,
    )

    reverse = verify_individual_near_geometry(

        context,

        make_near_relationship(
            DINING, KITCHEN, 60
        ),

        rectangles,
    )

    check(
        "Diagonal distance equals 60 inches",

        forward["actual_distance"] == 60,
    )

    check(
        "Horizontal gap equals 36 inches",

        forward["geometry"]["horizontal_gap"] == 36,
    )

    check(
        "Vertical gap equals 24 inches",

        forward["geometry"]["vertical_gap"] == 24,
    )

    check(
        "Reversed distance is identical",

        reverse["actual_distance"]
        == forward["actual_distance"],
    )

    check(
        "Both directions satisfy threshold",

        forward["success"] and reverse["success"],
    )

    check(
        "Canonical pair remains identical",

        forward["canonical_pair"]
        == reverse["canonical_pair"],
    )

    # ========================================================
    # 3. CORRUPTED AND MISSING GEOMETRY
    # ========================================================

    print("\n===== CORRUPTED AND MISSING GEOMETRY =====")

    relationship = make_near_relationship()

    corrupted_cases = [

        (
            "Missing kitchen",
            lambda r: r.pop(KITCHEN),
        ),

        (
            "Missing dining",
            lambda r: r.pop(DINING),
        ),

        (
            "Negative coordinate",
            lambda r: r[KITCHEN].update(x=-1),
        ),

        (
            "Zero width",
            lambda r: r[KITCHEN].update(width=0),
        ),

        (
            "Negative length",
            lambda r: r[DINING].update(length=-5),
        ),

        (
            "Floating-point coordinate",
            lambda r: r[KITCHEN].update(x=1.5),
        ),

        (
            "Boolean width",
            lambda r: r[KITCHEN].update(width=True),
        ),

        (
            "Incorrect unit",
            lambda r: r[DINING].update(unit="ft"),
        ),

        (
            "Incorrect room identity",
            lambda r: r[KITCHEN].update(
                room_id=DINING
            ),
        ),

        (
            "Invalid rectangle object",
            lambda r: r.update({KITCHEN: None}),
        ),
    ]

    for name, corrupt in corrupted_cases:

        rectangles = make_pair_geometry()

        corrupt(rectangles)

        report = verify_individual_near_geometry(

            context,

            relationship,

            rectangles,
        )

        check(
            f"{name}: rejected",

            report["success"] is False,
        )

        check(
            f"{name}: invalid geometry detected",

            report["geometry_valid"] is False,
        )

        check(
            f"{name}: diagnostic provided",

            len(report["violations"]) > 0,
        )

    overlap = make_pair_geometry()

    overlap[DINING]["x"] = 60

    report = verify_individual_near_geometry(

        context,

        relationship,

        overlap,
    )

    check(
        "Interior overlap rejected",

        report["success"] is False,
    )

    check(
        "Overlap geometry invalid",

        report["geometry_valid"] is False,
    )

    check(
        "Overlap distance is zero",

        report["actual_distance"] == 0,
    )

    check(
        "Zero distance does not hide overlap",

        report["threshold_satisfied"] is True

        and report["satisfied"] is False,
    )

    # ========================================================
    # 4. MULTIPLE ORIGINAL REQUIREMENTS
    # ========================================================

    print("\n===== MULTIPLE ORIGINAL REQUIREMENTS =====")

    requirements = [

        make_near_relationship(
            KITCHEN, DINING, 60
        ),

        make_near_relationship(
            DINING, KITCHEN, 36
        ),

        make_near_relationship(
            KITCHEN, DINING, 48
        ),
    ]

    rectangles = make_pair_geometry(48)

    original = deepcopy(rectangles)

    report = verify_hard_near_geometry(

        context,

        requirements,

        rectangles,
    )

    check(
        "Three original requirements evaluated",

        report["total_requirements"] == 3,
    )

    check(
        "One unique room pair",

        report["total_unique_pairs"] == 1,
    )

    check(
        "Two requirements satisfied",

        report["satisfied_requirements"] == 2,
    )

    check(
        "One requirement violated",

        report["unsatisfied_requirements"] == 1,
    )

    check(
        "Combined verification fails",

        report["success"] is False,
    )

    check(
        "Correct satisfaction percentage",

        abs(

            report["satisfaction_percentage"]

            - 200 / 3

        ) < 1e-9,
    )

    check(
        "Maximum violation is 12 inches",

        report["maximum_violation_distance"] == 12,
    )

    check(
        "Total violation is 12 inches",

        report["total_violation_distance"] == 12,
    )

    check(
        "Correct original requirement identified",

        report["violations"][0]["requirement_index"]
        == 1,
    )

    check(
        "Input geometry unchanged",

        rectangles == original,
    )

    check(
        "Report is JSON serializable",

        isinstance(
            json.dumps(report, allow_nan=False),
            str,
        ),
    )

    # ========================================================
    # 5. VALID REGISTRY COVERAGE
    # ========================================================

    print("\n===== VALID REGISTRY COVERAGE =====")

    context, requirements = make_batch_context()

    before = get_model_counts(context)

    coverage = verify_near_batch_constraint_coverage(

        context,

        requirements,
    )

    check(
        "Registry coverage succeeds",

        coverage["success"] is True,
    )

    check(
        "Five expected requirements",

        coverage["expected_requirements"] == 5,
    )

    check(
        "Five registered requirements",

        coverage["registered_requirements"] == 5,
    )

    check(
        "All five requirements verified",

        coverage["verified_requirements"] == 5,
    )

    check(
        "Three expected unique pairs",

        coverage["expected_unique_pairs"] == 3,
    )

    check(
        "Three grouped thresholds registered",

        coverage["registered_thresholds"] == 3,
    )

    check(
        "All three groups verified",

        coverage["verified_unique_pairs"] == 3,
    )

    check(
        "No coverage violations",

        coverage["violation_count"] == 0,
    )

    check(
        "Coverage verification does not mutate model",

        get_model_counts(context) == before,
    )

    check(
        "Mathematical encoding not falsely certified",

        coverage[
            "mathematical_encoding_independently_verified"
        ] is False,
    )

    # ========================================================
    # 6. CORRUPTED REGISTRY DETECTION
    # ========================================================

    print("\n===== CORRUPTED REGISTRY DETECTION =====")

    corruptions = [

        (
            "Missing semantic record",

            lambda c: c["constraint_registry"].remove(

                find_registry_record(
                    c, "near_relationship"
                )
            ),
        ),

        (
            "Missing grouped threshold",

            lambda c: c["constraint_registry"].remove(

                find_registry_record(
                    c, "near_batch_threshold"
                )
            ),
        ),

        (
            "Duplicate semantic record",

            lambda c: c["constraint_registry"].append(

                deepcopy(

                    find_registry_record(
                        c, "near_relationship"
                    )
                )
            ),
        ),

        (
            "Duplicate grouped threshold",

            lambda c: c["constraint_registry"].append(

                deepcopy(

                    find_registry_record(
                        c, "near_batch_threshold"
                    )
                )
            ),
        ),

        (
            "Incorrect semantic threshold",

            lambda c: find_registry_record(

                c, "near_relationship"

            ).update(maximum_distance=999),
        ),

        (
            "Incorrect effective threshold",

            lambda c: find_registry_record(

                c, "near_batch_threshold"

            ).update(effective_maximum_distance=999),
        ),

        (
            "Incorrect semantic distance identity",

            lambda c: find_registry_record(

                c, "near_relationship"

            ).update(distance_id="invalid"),
        ),

        (
            "Incorrect threshold distance identity",

            lambda c: find_registry_record(

                c, "near_batch_threshold"

            ).update(distance_id="invalid"),
        ),

        (
            "Incorrect requirement index",

            lambda c: find_registry_record(

                c, "near_relationship"

            ).update(requirement_index=999),
        ),

        (
            "Incorrect distance operator",

            lambda c: find_registry_record(

                c, "near_batch_threshold"

            ).update(distance_operator=">="),
        ),

        (
            "Missing distance variable record",

            lambda c: c[
                "room_pair_distance_variables"
            ].pop(

                next(iter(

                    c["room_pair_distance_variables"]
                ))
            ),
        ),

        (
            "False initialization metadata",

            lambda c: c.update(
                near_batch_initialized=False
            ),
        ),
    ]

    for name, corrupt in corruptions:

        corrupted, requirements = make_batch_context()

        corrupt(corrupted)

        coverage = verify_near_batch_constraint_coverage(

            corrupted,

            requirements,
        )

        check(
            f"{name}: coverage rejected",

            coverage["success"] is False,
        )

        check(
            f"{name}: violation detected",

            coverage["violation_count"] > 0,
        )

        check(
            f"{name}: diagnostics available",

            len(coverage["violations"]) > 0,
        )

    # ========================================================
    # 7. SOLVER INTEGRATION
    # ========================================================

    print("\n===== SOLVER INTEGRATION =====")

    context, requirements = make_batch_context()

    solver, status = solve_context(context)

    check(
        "Dynamic solution available",

        status in (
            cp_model.OPTIMAL,
            cp_model.FEASIBLE,
        ),
    )

    rectangles = extract_near_verification_rectangles(

        context,

        solver,
    )

    check(
        "All room rectangles extracted",

        set(rectangles) == set(context["room_ids"]),
    )

    check(
        "All extracted rectangles use inches",

        all(

            rectangle["unit"] == "inch"

            for rectangle in rectangles.values()
        ),
    )

    fundamental = verify_fundamental_geometry(

        context,

        solver,
    )

    check(
        "Fundamental geometry verified",

        fundamental["success"] is True,
    )

    report = verify_solved_hard_near_constraints(

        context,

        solver,

        requirements,
    )

    check(
        "Combined near verification succeeds",

        report["success"] is True,
    )

    check(
        "Independent near geometry verified",

        report["near_geometry_verified"] is True,
    )

    check(
        "Registry coverage verified",

        report["registry_coverage_verified"] is True,
    )

    check(
        "Distance consistency verified",

        report["distance_consistency_verified"] is True,
    )

    check(
        "All five requirements satisfied",

        report["satisfied_requirements"] == 5,
    )

    check(
        "No unsatisfied requirements",

        report["unsatisfied_requirements"] == 0,
    )

    check(
        "Satisfaction is 100 percent",

        report["satisfaction_percentage"] == 100.0,
    )

    check(
        "Maximum violation is zero",

        report["maximum_violation_distance"] == 0,
    )

    check(
        "Combined report is JSON serializable",

        isinstance(
            json.dumps(report, allow_nan=False),
            str,
        ),
    )

    # ========================================================
    # 8. POST-SOLUTION GEOMETRY CORRUPTION
    # ========================================================

    print("\n===== POST-SOLUTION GEOMETRY CORRUPTION =====")

    modified = deepcopy(rectangles)

    # Move the kitchen sufficiently far to the
    # right to violate its near requirements.
    # This intentionally corrupted geometry
    # need not remain inside the plot.

    modified[KITCHEN]["x"] = (

        modified[DINING]["x"]

        + modified[DINING]["width"]

        + 120
    )

    modified_report = verify_hard_near_geometry(

        context,

        requirements,

        modified,
    )

    check(
        "Modified geometry rejected",

        modified_report["success"] is False,
    )

    check(
        "At least three requirements violated",

        modified_report["unsatisfied_requirements"]
        >= 3,
    )

    check(
        "Positive violation magnitude detected",

        modified_report["maximum_violation_distance"]
        > 0,
    )

    original_report = verify_hard_near_geometry(

        context,

        requirements,

        rectangles,
    )

    check(
        "Original solved geometry remains valid",

        original_report["success"] is True,
    )

    # ========================================================
    # 9. INITIALIZATION SAFETY
    # ========================================================

    print("\n===== INITIALIZATION SAFETY =====")

    context, requirements = make_batch_context()

    before = get_model_counts(context)

    check(
        "Individual constraint after batch rejected",

        raises_value_error(

            lambda: add_hard_near_constraint(

                context,

                make_near_relationship(),
            )
        ),
    )

    check(
        "Rejected operation leaves model unchanged",

        get_model_counts(context) == before,
    )

    # ========================================================
    # 10. INFEASIBLE SOLVER STATUS
    # ========================================================

    print("\n===== INFEASIBLE SOLVER STATUS =====")

    context = create_context()

    requirements = [
        make_near_relationship(distance=0)
    ]

    add_all_hard_near_constraints(

        context,

        requirements,
    )

    fix_rectangle(
        context, KITCHEN,
        0, 0, 120, 120,
    )

    fix_rectangle(
        context, DINING,
        240, 0, 120, 120,
    )

    solver, status = solve_context(context)

    check(
        "Infeasibility proven",

        status == cp_model.INFEASIBLE,
    )

    check(
        "Infeasible geometry extraction rejected",

        raises_value_error(

            lambda: extract_near_verification_rectangles(

                context,

                solver,
            )
        ),
    )

    check(
        "Infeasible combined verification rejected",

        raises_value_error(

            lambda: verify_solved_hard_near_constraints(

                context,

                solver,

                requirements,
            )
        ),
    )

    # ========================================================
    # 11. EMPTY REQUIREMENTS
    # ========================================================

    print("\n===== EMPTY REQUIREMENTS =====")

    context = create_context()

    add_all_hard_near_constraints(
        context,
        [],
    )

    report = verify_hard_near_geometry(

        context,

        [],

        {},
    )

    check(
        "Empty requirement verification succeeds",

        report["success"] is True,
    )

    check(
        "Zero requirements evaluated",

        report["total_requirements"] == 0,
    )

    check(
        "Empty satisfaction is 100 percent",

        report["satisfaction_percentage"] == 100.0,
    )

    check(
        "Empty violation magnitude is zero",

        report["maximum_violation_distance"] == 0,
    )

    coverage = verify_near_batch_constraint_coverage(

        context,

        [],
    )

    check(
        "Empty registry coverage succeeds",

        coverage["success"] is True,
    )

    check(
        "Zero registered thresholds",

        coverage["registered_thresholds"] == 0,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print(
        "\n===== NEAR VERIFICATION SUMMARY ====="
    )

    print(

        json.dumps(

            {

                "version": "1.0",

                "distance_metric":
                    "manhattan_boundary",

                "unit":
                    "inch",

                "individual_geometry_cases":
                    len(cases),

                "corrupted_geometry_cases":
                    len(corrupted_cases) + 1,

                "corrupted_registry_cases":
                    len(corruptions),

                "dynamic_requirements_verified":
                    5,

                "dynamic_satisfaction_percentage":
                    100.0,

                "independent_near_verification_implemented":
                    True,

                "registry_coverage_verification_implemented":
                    True,

                "post_solution_corruption_detection":
                    True,

                "batch_initialization_safety_verified":
                    True,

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
        "\nAll independent near verification tests passed!"
    )


if __name__ == "__main__":

    main()
