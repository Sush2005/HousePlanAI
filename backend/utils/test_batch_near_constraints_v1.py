
"""
Batch Hard Near Constraint Tests

Stage 4 - Milestone 7 - Step 7.3.2
"""

import json

from copy import deepcopy

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (
    validate_hard_near_batch,
    group_hard_near_relationships,
    add_all_hard_near_constraints,
    get_applied_near_batch_thresholds,
    get_applied_hard_near_constraints,
    get_near_batch_constraint_summary,
    create_room_pair_distance_variables,
    verify_all_solved_room_pair_distances,
    verify_solved_room_pair_distance,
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


def get_model_counts(context):

    return (

        len(context["model"].proto.variables),

        len(context["model"].proto.constraints),

        len(context["constraint_registry"]),
    )


def make_multiple_requirements():

    return [

        make_near_relationship(
            KITCHEN, DINING, 60
        ),

        make_near_relationship(
            DINING, KITCHEN, 36
        ),

        make_near_relationship(
            KITCHEN, DINING, 48
        ),

        make_near_relationship(
            DINING, LIVING, 72
        ),

        make_near_relationship(
            MASTER, LIVING, 60,
            distance_source="default",
        ),
    ]


def main():

    print(
        "\n===== BATCH HARD NEAR CONSTRAINT TESTS ====="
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
    # 1. BATCH VALIDATION
    # ========================================================

    print("\n===== BATCH VALIDATION =====")

    context = create_context()

    requirements = make_multiple_requirements()

    check(
        "Valid batch accepted",

        validate_hard_near_batch(
            context,
            requirements,
        ) is True,
    )

    check(
        "Empty batch accepted",

        validate_hard_near_batch(
            context,
            [],
        ) is True,
    )

    invalid_batches = [

        None,

        {},

        "near",

        [None],

        [
            make_near_relationship(
                distance=-1
            )
        ],

        [
            {
                **make_near_relationship(),
                "priority": "soft",
            }
        ],

        [
            make_near_relationship(
                target="unknown"
            )
        ],
    ]

    for index, invalid in enumerate(
        invalid_batches,
        start=1,
    ):

        check(
            f"Invalid batch {index} rejected",

            raises_value_error(
                lambda: validate_hard_near_batch(
                    context,
                    invalid,
                )
            ),
        )

    # ========================================================
    # 2. CANONICAL GROUPING
    # ========================================================

    print("\n===== CANONICAL GROUPING =====")

    original = deepcopy(requirements)

    before = get_model_counts(context)

    groups = group_hard_near_relationships(
        context,
        requirements,
    )

    check(
        "Five requirements form three groups",

        len(groups) == 3,
    )

    check(
        "All five requirements preserved",

        sum(
            group["requirement_count"]
            for group in groups
        ) == 5,
    )

    group_lookup = {

        tuple(group["canonical_pair"]): group

        for group in groups
    }

    kitchen_pair = tuple(
        sorted((KITCHEN, DINING))
    )

    kitchen_group = group_lookup[
        kitchen_pair
    ]

    check(
        "Reversed pairs grouped together",

        kitchen_group["requirement_count"] == 3,
    )

    check(
        "Strictest threshold is 36 inches",

        kitchen_group[
            "effective_maximum_distance"
        ] == 36,
    )

    check(
        "Strictest threshold is 3 feet",

        kitchen_group[
            "effective_maximum_distance_ft"
        ] == 3.0,
    )

    check(
        "Two redundant thresholds identified",

        kitchen_group[
            "redundant_threshold_count"
        ] == 2,
    )

    check(
        "Original requirement indices preserved",

        kitchen_group[
            "requirement_indices"
        ] == [0, 1, 2],
    )

    check(
        "One strictest requirement identified",

        kitchen_group[
            "strictest_requirement_count"
        ] == 1,
    )

    check(
        "Original requirements unchanged",

        requirements == original,
    )

    check(
        "Grouping does not mutate model",

        get_model_counts(context) == before,
    )

    check(
        "Groups are JSON serializable",

        isinstance(
            json.dumps(groups, allow_nan=False),
            str,
        ),
    )

    kitchen_group["requirements"][0][
        "distance"
    ] = 999

    check(
        "Grouping protects original inputs",

        requirements[0]["distance"] == 60,
    )

    # ========================================================
    # 3. EXACT DUPLICATES AND ZERO THRESHOLDS
    # ========================================================

    print("\n===== DUPLICATE AND ZERO THRESHOLDS =====")

    duplicate = make_near_relationship(
        KITCHEN, DINING, 60
    )

    groups = group_hard_near_relationships(

        context,

        [
            duplicate,
            deepcopy(duplicate),

            make_near_relationship(
                DINING, KITCHEN, 60
            ),
        ],
    )

    check(
        "Exact duplicates form one group",

        len(groups) == 1,
    )

    check(
        "All duplicate semantics preserved",

        groups[0]["requirement_count"] == 3,
    )

    check(
        "Equal strictest thresholds counted",

        groups[0][
            "strictest_requirement_count"
        ] == 3,
    )

    check(
        "Two duplicate thresholds avoided",

        groups[0][
            "redundant_threshold_count"
        ] == 2,
    )

    groups = group_hard_near_relationships(

        context,

        [
            make_near_relationship(
                distance=60
            ),

            make_near_relationship(
                distance=0
            ),

            make_near_relationship(
                distance=12
            ),
        ],
    )

    check(
        "Zero becomes strictest threshold",

        groups[0][
            "effective_maximum_distance"
        ] == 0,
    )

    check(
        "Zero threshold preserves all requirements",

        groups[0]["requirement_count"] == 3,
    )

    # ========================================================
    # 4. BATCH CONSTRAINT CREATION
    # ========================================================

    print("\n===== BATCH CONSTRAINT CREATION =====")

    context = create_context()

    requirements = make_multiple_requirements()

    before = get_model_counts(context)

    result = add_all_hard_near_constraints(
        context,
        requirements,
    )

    after = get_model_counts(context)

    check(
        "Batch initialized",

        context["near_batch_initialized"] is True,
    )

    check(
        "Nine distance variables added",

        after[0] - before[0] == 9,
    )

    check(
        "Twelve mathematical constraints added",

        after[1] - before[1] == 12,
    )

    check(
        "Seventeen registry records added",

        after[2] - before[2] == 17,
    )

    check(
        "Three unique distance pairs",

        len(
            context["room_pair_distance_variables"]
        ) == 3,
    )

    check(
        "Five semantic requirements registered",

        len(
            get_applied_hard_near_constraints(
                context
            )
        ) == 5,
    )

    check(
        "Three mathematical thresholds registered",

        len(
            get_applied_near_batch_thresholds(
                context
            )
        ) == 3,
    )

    check(
        "Two redundant thresholds avoided",

        result[
            "redundant_thresholds_avoided"
        ] == 2,
    )

    check(
        "Model remains valid",

        context["model"].validate() == "",
    )

    check(
        "Batch information is JSON serializable",

        isinstance(
            json.dumps(result, allow_nan=False),
            str,
        ),
    )

    semantic_records = (
        get_applied_hard_near_constraints(
            context
        )
    )

    check(
        "All semantic records use grouped enforcement",

        all(

            record["enforcement_mode"]
            == "grouped_threshold"

            for record in semantic_records
        ),
    )

    check(
        "No individual threshold falsely reported",

        all(

            record["individual_threshold_added"]
            is False

            for record in semantic_records
        ),
    )

    check(
        "All original indices preserved",

        sorted(

            record["requirement_index"]

            for record in semantic_records

        ) == list(range(5)),
    )

    check(
        "Every effective threshold preserves requirement",

        all(

            record["effective_maximum_distance"]
            <= record["maximum_distance"]

            for record in semantic_records
        ),
    )

    # ========================================================
    # 5. INITIALIZATION AND VALIDATION SAFETY
    # ========================================================

    print("\n===== INITIALIZATION SAFETY =====")

    before = get_model_counts(context)

    check(
        "Repeated initialization rejected",

        raises_value_error(
            lambda: add_all_hard_near_constraints(
                context,
                requirements,
            )
        ),
    )

    check(
        "Repeated initialization does not mutate model",

        get_model_counts(context) == before,
    )

    invalid_context = create_context()

    before = get_model_counts(
        invalid_context
    )

    invalid_requirements = [

        make_near_relationship(),

        make_near_relationship(
            distance=-10
        ),
    ]

    check(
        "Partially invalid batch rejected",

        raises_value_error(
            lambda: add_all_hard_near_constraints(
                invalid_context,
                invalid_requirements,
            )
        ),
    )

    check(
        "Invalid batch adds no model objects",

        get_model_counts(
            invalid_context
        ) == before,
    )

    check(
        "Invalid batch not initialized",

        not invalid_context.get(
            "near_batch_initialized",
            False,
        ),
    )

    from utils.spatial_constraint_solver_v1 import (
        add_hard_near_constraint,
    )

    individual_context = create_context()

    add_hard_near_constraint(
        individual_context,
        make_near_relationship(),
    )

    before = get_model_counts(
        individual_context
    )

    check(
        "Existing individual constraints rejected",

        raises_value_error(
            lambda: add_all_hard_near_constraints(
                individual_context,
                requirements,
            )
        ),
    )

    check(
        "Existing individual model unchanged",

        get_model_counts(
            individual_context
        ) == before,
    )

    # ========================================================
    # 6. EXISTING DISTANCE VARIABLE REUSE
    # ========================================================

    print("\n===== DISTANCE VARIABLE REUSE =====")

    reuse_context = create_context()

    existing = create_room_pair_distance_variables(
        reuse_context,
        DINING,
        KITCHEN,
    )

    before = get_model_counts(
        reuse_context
    )

    add_all_hard_near_constraints(

        reuse_context,

        [
            make_near_relationship(
                KITCHEN, DINING, 60
            ),

            make_near_relationship(
                DINING, KITCHEN, 36
            ),
        ],
    )

    after = get_model_counts(
        reuse_context
    )

    check(
        "Existing distance variables reused",

        after[0] == before[0],
    )

    check(
        "Only one mathematical threshold added",

        after[1] - before[1] == 1,
    )

    check(
        "Three registry records added",

        after[2] - before[2] == 3,
    )

    check(
        "Existing distance identity preserved",

        get_applied_near_batch_thresholds(
            reuse_context
        )[0]["distance_id"]
        == existing["distance_id"],
    )

    check(
        "Existing threshold metadata updated",

        existing["threshold_constraints_added"]
        is True,
    )

    # ========================================================
    # 7. STRICTEST THRESHOLD SOLVER TESTS
    # ========================================================

    print("\n===== STRICTEST THRESHOLD ENFORCEMENT =====")

    cases = [

        (0, True),

        (24, True),

        (36, True),

        (37, False),

        (48, False),

        (60, False),
    ]

    for actual_distance, expected_feasible in cases:

        fixed_context = create_context()

        add_all_hard_near_constraints(

            fixed_context,

            [
                make_near_relationship(
                    KITCHEN, DINING, 60
                ),

                make_near_relationship(
                    DINING, KITCHEN, 36
                ),

                make_near_relationship(
                    KITCHEN, DINING, 48
                ),
            ],
        )

        fix_rectangle(
            fixed_context,
            KITCHEN,
            0, 0, 120, 120,
        )

        fix_rectangle(
            fixed_context,
            DINING,
            120 + actual_distance,
            0,
            120,
            120,
        )

        solver, status = solve_context(
            fixed_context
        )

        if expected_feasible:

            check(
                f"Distance {actual_distance}: feasible",

                status in (
                    cp_model.OPTIMAL,
                    cp_model.FEASIBLE,
                ),
            )

            report = verify_solved_room_pair_distance(
                fixed_context,
                solver,
                KITCHEN,
                DINING,
            )

            check(
                f"Distance {actual_distance}: verified",

                report["success"] is True,
            )

            check(
                f"Distance {actual_distance}: exact value",

                report["solver_values"]["distance"]
                == actual_distance,
            )

        else:

            check(
                f"Distance {actual_distance}: infeasible",

                status == cp_model.INFEASIBLE,
            )

    # ========================================================
    # 8. DYNAMIC MULTIPLE-PAIR SOLVER TEST
    # ========================================================

    print("\n===== DYNAMIC MULTIPLE-PAIR TEST =====")

    dynamic_context = create_context()

    requirements = make_multiple_requirements()

    add_all_hard_near_constraints(
        dynamic_context,
        requirements,
    )

    solver, status = solve_context(
        dynamic_context
    )

    check(
        "Dynamic multiple-pair solution available",

        status in (
            cp_model.OPTIMAL,
            cp_model.FEASIBLE,
        ),
    )

    fundamental = verify_fundamental_geometry(
        dynamic_context,
        solver,
    )

    check(
        "Fundamental geometry remains valid",

        fundamental["success"] is True,
    )

    distance_report = (
        verify_all_solved_room_pair_distances(
            dynamic_context,
            solver,
        )
    )

    check(
        "All distance pairs independently verified",

        distance_report["success"] is True,
    )

    check(
        "Three unique pairs verified",

        distance_report["verified_pairs"] == 3,
    )

    check(
        "No numerical distance discrepancies",

        distance_report[
            "maximum_absolute_difference"
        ] == 0,
    )

    for index, requirement in enumerate(
        requirements,
        start=1,
    ):

        report = verify_solved_room_pair_distance(

            dynamic_context,

            solver,

            requirement["source"],

            requirement["target"],
        )

        check(
            f"Original requirement {index}: satisfied",

            report["success"]

            and report["solver_values"]["distance"]
            <= requirement["distance"],
        )

    # ========================================================
    # 9. BATCH SUMMARY
    # ========================================================

    print("\n===== BATCH SUMMARY =====")

    summary = get_near_batch_constraint_summary(
        dynamic_context
    )

    expected = {

        "initialized": True,

        "total_hard_near_requirements": 5,

        "total_unique_near_pairs": 3,

        "total_mathematical_thresholds": 3,

        "redundant_thresholds_avoided": 2,

        "explicit_distance_requirements": 4,

        "default_distance_requirements": 1,

        "zero_distance_requirements": 0,

        "strictest_threshold_grouping": True,

        "distance_variable_reuse_enabled": True,

        "batch_near_enforcement_implemented": True,

        "independent_near_verification_implemented":
            False,

        "soft_optimization_implemented": False,

        "distance_metric": "manhattan_boundary",

        "unit": "inch",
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

    summary["thresholds"][0][
        "effective_maximum_distance"
    ] = -999

    check(
        "Summary protects original registry",

        all(

            record["effective_maximum_distance"] >= 0

            for record
            in get_applied_near_batch_thresholds(
                dynamic_context
            )
        ),
    )

    # ========================================================
    # 10. EMPTY BATCH
    # ========================================================

    print("\n===== EMPTY BATCH =====")

    empty_context = create_context()

    before = get_model_counts(
        empty_context
    )

    add_all_hard_near_constraints(
        empty_context,
        [],
    )

    empty = get_near_batch_constraint_summary(
        empty_context
    )

    check(
        "Empty batch initialized",

        empty["initialized"] is True,
    )

    check(
        "Empty batch has zero requirements",

        empty["total_hard_near_requirements"] == 0,
    )

    check(
        "Empty batch has zero thresholds",

        empty["total_mathematical_thresholds"] == 0,
    )

    check(
        "Empty batch has zero pairs",

        empty["total_unique_near_pairs"] == 0,
    )

    check(
        "Empty batch adds no model objects",

        get_model_counts(empty_context) == before,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print("\n===== BATCH NEAR CONSTRAINT SUMMARY =====")

    print(
        json.dumps(
            {
                "version": "1.0",

                "distance_metric":
                    "manhattan_boundary",

                "unit":
                    "inch",

                "dynamic_semantic_requirements":
                    5,

                "dynamic_unique_room_pairs":
                    3,

                "dynamic_mathematical_thresholds":
                    3,

                "redundant_thresholds_avoided":
                    2,

                "original_requirements_satisfied":
                    5,

                "strictest_threshold_cases":
                    len(cases),

                "batch_near_enforcement_implemented":
                    True,

                "canonical_pair_grouping_verified":
                    True,

                "distance_variable_reuse_verified":
                    True,

                "invalid_batch_prevalidation_verified":
                    True,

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
        "\nAll batch hard near constraint tests passed!"
    )


if __name__ == "__main__":

    main()
