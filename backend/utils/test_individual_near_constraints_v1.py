
"""
Individual Hard Near Constraint Tests

Stage 4 - Milestone 7 - Step 7.3.1
"""

import json

from copy import deepcopy

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (
    build_fundamental_geometry_model,
    create_room_pair_distance_variables,
    validate_near_constraint_prerequisites,
    validate_hard_near_relationship,
    add_hard_near_constraint,
    get_applied_hard_near_constraints,
    get_hard_near_constraint_summary,
    verify_solved_room_pair_distance,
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


def make_near_relationship(
    source=KITCHEN,
    target=DINING,
    distance=60,
    distance_source="explicit",
):

    return {

        "type": "near",

        "source": source,

        "target": target,

        "priority": "hard",

        "category": "proximity",

        "distance": distance,

        "distance_unit": "inch",

        "distance_metric": "manhattan_boundary",

        "distance_operator": "<=",

        "distance_source": distance_source,
    }


def main():

    print(
        "\n===== INDIVIDUAL HARD NEAR CONSTRAINT TESTS ====="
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
    # 1. PREREQUISITE VALIDATION
    # ========================================================

    print("\n===== PREREQUISITE VALIDATION =====")

    context = create_context()

    check(
        "Valid context accepted",

        validate_near_constraint_prerequisites(
            context
        ) is True,
    )

    for invalid in (
        None,
        [],
        {},
    ):

        check(
            f"Invalid context rejected: {invalid}",

            raises_value_error(
                lambda: (
                    validate_near_constraint_prerequisites(
                        invalid
                    )
                )
            ),
        )

    invalid = dict(context)

    invalid["room_pair_distance_variables"] = []

    check(
        "Invalid distance registry rejected",

        raises_value_error(
            lambda: (
                validate_near_constraint_prerequisites(
                    invalid
                )
            )
        ),
    )

    # ========================================================
    # 2. VALID NEAR RELATIONSHIPS
    # ========================================================

    print("\n===== VALID NEAR RELATIONSHIPS =====")

    valid_relationships = [

        make_near_relationship(
            distance=60
        ),

        make_near_relationship(
            distance=0
        ),

        make_near_relationship(
            distance=1
        ),

        make_near_relationship(
            distance=120
        ),

        make_near_relationship(
            distance=60,
            distance_source="default",
        ),

        make_near_relationship(
            source=DINING,
            target=KITCHEN,
        ),

        make_near_relationship(
            source=LIVING,
            target=MASTER,
        ),
    ]

    for index, relationship in enumerate(
        valid_relationships,
        start=1,
    ):

        check(
            f"Valid relationship {index} accepted",

            validate_hard_near_relationship(
                context,
                relationship,
            ) is True,
        )

    # ========================================================
    # 3. INVALID NEAR RELATIONSHIPS
    # ========================================================

    print("\n===== INVALID NEAR RELATIONSHIPS =====")

    valid = make_near_relationship()

    invalid_relationships = [

        ("None", None),

        ("List", []),

        ("Empty dictionary", {}),

        (
            "Incorrect type",
            {**valid, "type": "far_from"},
        ),

        (
            "Soft priority",
            {**valid, "priority": "soft"},
        ),

        (
            "Hard relationship with weight",
            {**valid, "weight": 5},
        ),

        (
            "Unknown source",
            {**valid, "source": "unknown"},
        ),

        (
            "Unknown target",
            {**valid, "target": "unknown"},
        ),

        (
            "Identical room IDs",
            {**valid, "target": KITCHEN},
        ),

        (
            "Negative distance",
            {**valid, "distance": -1},
        ),

        (
            "Floating-point distance",
            {**valid, "distance": 5.5},
        ),

        (
            "Boolean distance",
            {**valid, "distance": True},
        ),

        (
            "String distance",
            {**valid, "distance": "60"},
        ),

        (
            "Missing distance",
            {**valid, "distance": None},
        ),

        (
            "Incorrect distance unit",
            {**valid, "distance_unit": "ft"},
        ),

        (
            "Incorrect distance metric",
            {**valid, "distance_metric": "euclidean"},
        ),

        (
            "Incorrect comparison operator",
            {**valid, "distance_operator": ">="},
        ),

        (
            "Incorrect distance source",
            {**valid, "distance_source": "unknown"},
        ),

        (
            "Incorrect default distance",
            {
                **valid,
                "distance": 72,
                "distance_source": "default",
            },
        ),
    ]

    for name, relationship in invalid_relationships:

        check(
            f"{name} rejected",

            raises_value_error(
                lambda: validate_hard_near_relationship(
                    context,
                    relationship,
                )
            ),
        )

    # ========================================================
    # 4. INDIVIDUAL CONSTRAINT CREATION
    # ========================================================

    print("\n===== INDIVIDUAL CONSTRAINT CREATION =====")

    context = create_context()

    model = context["model"]

    initial_variables = len(
        model.proto.variables
    )

    initial_constraints = len(
        model.proto.constraints
    )

    initial_registry = len(
        context["constraint_registry"]
    )

    relationship = make_near_relationship()

    original_relationship = deepcopy(
        relationship
    )

    record = add_hard_near_constraint(
        context,
        relationship,
    )

    check(
        "Three distance variables created",

        len(model.proto.variables)
        == initial_variables + 3,
    )

    check(
        "Four mathematical constraints created",

        len(model.proto.constraints)
        == initial_constraints + 4,
    )

    check(
        "Four registry entries created",

        len(context["constraint_registry"])
        == initial_registry + 4,
    )

    check(
        "Correct constraint category",

        record["category"]
        == "near_relationship",
    )

    check(
        "Correct constraint type",

        record["type"] == "near",
    )

    check(
        "Hard priority preserved",

        record["priority"] == "hard",
    )

    check(
        "Source preserved",

        record["source"] == KITCHEN,
    )

    check(
        "Target preserved",

        record["target"] == DINING,
    )

    check(
        "Maximum distance is 60 inches",

        record["maximum_distance"] == 60,
    )

    check(
        "Maximum distance is 5 feet",

        record["maximum_distance_ft"] == 5.0,
    )

    check(
        "Correct comparison operator",

        record["distance_operator"] == "<=",
    )

    check(
        "Constraint is mandatory",

        record["mandatory"] is True,
    )

    check(
        "Shared boundary not falsely required",

        record["requires_shared_boundary"] is False,
    )

    check(
        "Direct access not falsely required",

        record["requires_direct_access"] is False,
    )

    check(
        "Original relationship unchanged",

        relationship == original_relationship,
    )

    check(
        "Record is JSON serializable",

        isinstance(
            json.dumps(record, allow_nan=False),
            str,
        ),
    )

    check(
        "Model remains valid",

        model.validate() == "",
    )

    pair = tuple(
        sorted((KITCHEN, DINING))
    )

    distance_record = context[
        "room_pair_distance_variables"
    ][pair]

    check(
        "Distance identity correctly referenced",

        record["distance_id"]
        == distance_record["distance_id"],
    )

    check(
        "Threshold metadata updated",

        distance_record[
            "threshold_constraints_added"
        ] is True,
    )

    # ========================================================
    # 5. EXISTING DISTANCE VARIABLE REUSE
    # ========================================================

    print("\n===== EXISTING DISTANCE VARIABLE REUSE =====")

    context = create_context()

    existing = create_room_pair_distance_variables(
        context,
        DINING,
        KITCHEN,
    )

    model = context["model"]

    initial_variables = len(
        model.proto.variables
    )

    initial_constraints = len(
        model.proto.constraints
    )

    record = add_hard_near_constraint(
        context,
        make_near_relationship(),
    )

    check(
        "No additional distance variables created",

        len(model.proto.variables)
        == initial_variables,
    )

    check(
        "Exactly one threshold constraint added",

        len(model.proto.constraints)
        == initial_constraints + 1,
    )

    check(
        "Existing distance identity reused",

        record["distance_id"]
        == existing["distance_id"],
    )

    check(
        "Only one unique distance pair exists",

        len(
            context["room_pair_distance_variables"]
        ) == 1,
    )

    check(
        "Existing threshold metadata updated",

        existing["threshold_constraints_added"]
        is True,
    )

    # ========================================================
    # 6. FIXED GEOMETRY FEASIBILITY TESTS
    # ========================================================

    print("\n===== FIXED GEOMETRY FEASIBILITY =====")

    # All coordinates and distances are in inches.
    #
    # Kitchen rectangle:
    # (0, 0, 120, 120)

    cases = [

        (
            "Below maximum distance",
            (156, 0, 120, 120),
            60,
            36,
            True,
        ),

        (
            "Exactly maximum distance",
            (180, 0, 120, 120),
            60,
            60,
            True,
        ),

        (
            "One inch above maximum",
            (181, 0, 120, 120),
            60,
            61,
            False,
        ),

        (
            "Far beyond maximum",
            (240, 0, 120, 120),
            60,
            120,
            False,
        ),

        (
            "Diagonal distance at threshold",
            (156, 144, 120, 120),
            60,
            60,
            True,
        ),

        (
            "Diagonal distance above threshold",
            (156, 145, 120, 120),
            60,
            61,
            False,
        ),

        (
            "Zero distance shared wall",
            (120, 0, 120, 120),
            0,
            0,
            True,
        ),

        (
            "Zero distance corner contact",
            (120, 120, 120, 120),
            0,
            0,
            True,
        ),

        (
            "Zero threshold with one-inch gap",
            (121, 0, 120, 120),
            0,
            1,
            False,
        ),

        (
            "One-inch threshold",
            (121, 0, 120, 120),
            1,
            1,
            True,
        ),

        (
            "Interior overlap remains forbidden",
            (60, 60, 120, 120),
            60,
            0,
            False,
        ),
    ]

    feasible_cases = 0

    infeasible_cases = 0

    for (
        name,
        dining_rectangle,
        threshold,
        expected_distance,
        expected_feasible,
    ) in cases:

        context = create_context()

        add_hard_near_constraint(
            context,

            make_near_relationship(
                distance=threshold
            ),
        )

        fix_rectangle(
            context,
            KITCHEN,
            0, 0, 120, 120,
        )

        fix_rectangle(
            context,
            DINING,
            *dining_rectangle,
        )

        check(
            f"{name}: model valid",

            context["model"].validate() == "",
        )

        solver, status = solve_context(
            context
        )

        if expected_feasible:

            feasible_cases += 1

            check(
                f"{name}: solution available",

                status in (
                    cp_model.OPTIMAL,
                    cp_model.FEASIBLE,
                ),
            )

            report = (
                verify_solved_room_pair_distance(
                    context,
                    solver,
                    KITCHEN,
                    DINING,
                )
            )

            check(
                f"{name}: distance independently verified",

                report["success"] is True,
            )

            actual_distance = report[
                "solver_values"
            ]["distance"]

            check(
                f"{name}: expected distance correct",

                actual_distance == expected_distance,
            )

            check(
                f"{name}: near threshold satisfied",

                actual_distance <= threshold,
            )

        else:

            infeasible_cases += 1

            check(
                f"{name}: infeasibility proven",

                status == cp_model.INFEASIBLE,
            )

    # ========================================================
    # 7. DYNAMIC NEAR CONSTRAINT TESTS
    # ========================================================

    print("\n===== DYNAMIC NEAR CONSTRAINT TESTS =====")

    dynamic_thresholds = (
        0,
        12,
        36,
        60,
        120,
    )

    for threshold in dynamic_thresholds:

        context = create_context()

        add_hard_near_constraint(
            context,

            make_near_relationship(
                distance=threshold
            ),
        )

        # Room positions and dimensions
        # are NOT manually fixed.

        solver, status = solve_context(
            context
        )

        check(
            f"Threshold {threshold}: solution available",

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
            f"Threshold {threshold}: fundamental geometry valid",

            fundamental["success"] is True,
        )

        report = verify_solved_room_pair_distance(
            context,
            solver,
            KITCHEN,
            DINING,
        )

        check(
            f"Threshold {threshold}: distance verified",

            report["success"] is True,
        )

        check(
            f"Threshold {threshold}: mandatory near satisfied",

            report["solver_values"]["distance"]
            <= threshold,
        )

    # ========================================================
    # 8. DEFAULT DISTANCE ENFORCEMENT
    # ========================================================

    print("\n===== DEFAULT DISTANCE ENFORCEMENT =====")

    context = create_context()

    record = add_hard_near_constraint(
        context,

        make_near_relationship(
            distance=60,
            distance_source="default",
        ),
    )

    check(
        "Default distance source preserved",

        record["distance_source"] == "default",
    )

    check(
        "Default threshold is 60 inches",

        record["maximum_distance"] == 60,
    )

    solver, status = solve_context(
        context
    )

    check(
        "Default distance solution available",

        status in (
            cp_model.OPTIMAL,
            cp_model.FEASIBLE,
        ),
    )

    report = verify_solved_room_pair_distance(
        context,
        solver,
        KITCHEN,
        DINING,
    )

    check(
        "Default distance independently verified",

        report["success"] is True,
    )

    check(
        "Default distance requirement satisfied",

        report["solver_values"]["distance"] <= 60,
    )

    # ========================================================
    # 9. CONSTRAINT SUMMARY
    # ========================================================

    print("\n===== CONSTRAINT SUMMARY =====")

    summary = get_hard_near_constraint_summary(
        context
    )

    expected = {

        "total_hard_near_constraints": 1,

        "total_unique_near_pairs": 1,

        "explicit_distance_constraints": 0,

        "default_distance_constraints": 1,

        "zero_distance_constraints": 0,

        "default_near_distance_inches": 60,

        "default_near_distance_ft": 5.0,

        "distance_operator": "<=",

        "distance_metric": "manhattan_boundary",

        "unit": "inch",

        "individual_near_enforcement_implemented":
            True,

        "batch_near_enforcement_implemented":
            False,

        "independent_near_verification_implemented":
            False,

        "soft_optimization_implemented":
            False,
    }

    for key, value in expected.items():

        check(
            f"Summary {key} correct",

            summary[key] == value,
        )

    check(
        "Summary is JSON serializable",

        isinstance(
            json.dumps(summary, allow_nan=False),
            str,
        ),
    )

    records = get_applied_hard_near_constraints(
        context
    )

    check(
        "One applied near constraint retrieved",

        len(records) == 1,
    )

    records[0]["maximum_distance"] = 999

    check(
        "Retrieved records protect original metadata",

        get_applied_hard_near_constraints(
            context
        )[0]["maximum_distance"] == 60,
    )

    empty = get_hard_near_constraint_summary(
        create_context()
    )

    check(
        "Empty context has zero near constraints",

        empty["total_hard_near_constraints"] == 0,
    )

    check(
        "Empty context has zero near pairs",

        empty["total_unique_near_pairs"] == 0,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print(
        "\n===== INDIVIDUAL NEAR CONSTRAINT SUMMARY ====="
    )

    print(
        json.dumps(
            {
                "version": "1.0",

                "distance_metric":
                    "manhattan_boundary",

                "unit":
                    "inch",

                "default_near_distance_inches":
                    60,

                "fixed_geometry_cases":
                    len(cases),

                "feasible_cases_verified":
                    feasible_cases,

                "infeasible_cases_verified":
                    infeasible_cases,

                "dynamic_thresholds_verified":
                    len(dynamic_thresholds),

                "individual_near_enforcement_implemented":
                    True,

                "distance_variable_reuse_verified":
                    True,

                "zero_distance_supported":
                    True,

                "batch_near_enforcement_implemented":
                    False,

                "independent_near_verification_implemented":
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
        "\nAll individual hard near constraint tests passed!"
    )


if __name__ == "__main__":

    main()
