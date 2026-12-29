
"""
Soft Connectivity Evaluation Tests
=================================

Stage 4 - Milestone 6 - Step 6.8.3
"""

import json
import math

from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    validate_soft_connectivity_weight,
    collect_soft_connectivity_requirements,
    calculate_connectivity_satisfaction,
    evaluate_soft_connectivity_geometry,
    evaluate_solved_soft_connectivity,
    verify_mandatory_connectivity_geometry,
    extract_solved_directional_geometry,
)

from utils.test_spatial_connectivity_classification_v1 import (
    create_context,
    LIVING,
    MASTER,
    KITCHEN,
    BATHROOM,
    GARDEN,
    PARKING,
)

from utils.test_combined_spatial_connectivity_v1 import (
    solve_context,
)

from utils.test_reified_contact_constraints_v1 import (
    raises_value_error,
)


def make_soft_relationship(
    relationship_type,
    source,
    target,
    weight=5,
):
    return {
        "type": relationship_type,
        "source": source,
        "target": target,
        "priority": "soft",
        "weight": weight,
    }


def set_soft_relationships(context, relationships):
    """
    Replace soft relationships for controlled
    evaluation-only tests.

    This does not modify the CP-SAT model.
    """

    context["prepared_inputs"]["relationships"]["soft"] = (
        deepcopy(relationships)
    )


def main():

    print(
        "\n===== SOFT CONNECTIVITY "
        "EVALUATION TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. WEIGHT VALIDATION
    # ========================================================

    print("\n--- Weight validation ---")

    for weight in (1, 5, 10):

        check(
            f"Weight {weight} accepted",
            validate_soft_connectivity_weight(weight)
            == weight,
        )

    for weight in (0, -1, 11, True, 2.5, "5", None):

        check(
            f"Invalid weight {weight!r} rejected",
            raises_value_error(
                lambda: validate_soft_connectivity_weight(
                    weight
                )
            ),
        )

    # ========================================================
    # 2. SATISFACTION CALCULATIONS
    # ========================================================

    print("\n--- Satisfaction calculations ---")

    check(
        "Full satisfaction calculated",
        calculate_connectivity_satisfaction(5, 5)
        == 100.0,
    )

    check(
        "Zero satisfaction calculated",
        calculate_connectivity_satisfaction(0, 5)
        == 0.0,
    )

    check(
        "Partial satisfaction calculated",
        calculate_connectivity_satisfaction(3, 4)
        == 75.0,
    )

    check(
        "Empty preferences considered satisfied",
        calculate_connectivity_satisfaction(0, 0)
        == 100.0,
    )

    check(
        "Negative satisfaction rejected",
        raises_value_error(
            lambda: calculate_connectivity_satisfaction(
                -1, 5
            )
        ),
    )

    check(
        "Excessive satisfaction rejected",
        raises_value_error(
            lambda: calculate_connectivity_satisfaction(
                6, 5
            )
        ),
    )

    check(
        "Invalid numeric type rejected",
        raises_value_error(
            lambda: calculate_connectivity_satisfaction(
                2.5, 5
            )
        ),
    )

    # ========================================================
    # 3. PREPARE AND SOLVE MODEL
    # ========================================================

    print("\n--- Model preparation ---")

    context = create_context()

    solver = solve_context(context)

    geometry = extract_solved_directional_geometry(
        context,
        solver,
    )

    rectangles = geometry["rectangles"]

    building = geometry["building"]

    original_rectangles = deepcopy(rectangles)

    original_building = deepcopy(building)

    original_hard = deepcopy(
        context["prepared_inputs"]["relationships"]["hard"]
    )

    original_attachments = deepcopy(
        context["prepared_inputs"]["attachments"]
    )

    preferences = [

        make_soft_relationship(
            "adjacent_to",
            KITCHEN,
            LIVING,
            weight=8,
        ),

        make_soft_relationship(
            "connected",
            LIVING,
            PARKING,
            weight=2,
        ),

        make_soft_relationship(
            "access",
            LIVING,
            GARDEN,
            weight=10,
        ),
    ]

    set_soft_relationships(
        context,
        preferences,
    )

    original_soft = deepcopy(
        context["prepared_inputs"]["relationships"]["soft"]
    )

    original_constraint_count = len(
        context["model"].proto.constraints
    )

    check(
        "Six room rectangles available",
        len(rectangles) == 6,
    )

    check(
        "Building geometry available",
        building["width"] > 0
        and building["length"] > 0,
    )

    # ========================================================
    # 4. SOFT REQUIREMENT COLLECTION
    # ========================================================

    print("\n--- Soft requirement collection ---")

    requirements = collect_soft_connectivity_requirements(
        context
    )

    check(
        "Three soft preferences collected",
        len(requirements) == 3,
    )

    check(
        "All preferences remain soft",
        all(
            item["priority"] == "soft"
            for item in requirements
        ),
    )

    check(
        "Three connectivity categories preserved",
        {
            item["verification_category"]
            for item in requirements
        } == {
            "adjacency",
            "connection",
            "access",
        },
    )

    check(
        "Preference weights preserved",
        sorted(
            item["weight"]
            for item in requirements
        ) == [2, 8, 10],
    )

    check(
        "Total preference weight correct",
        sum(
            item["weight"]
            for item in requirements
        ) == 20,
    )

    check(
        "Attachments excluded from soft collection",
        all(
            item["type"] not in (
                "attachment",
                "attached_to",
            )
            for item in requirements
        ),
    )

    # ========================================================
    # 5. FULL PREFERENCE SATISFACTION
    # ========================================================

    print("\n--- Full preference satisfaction ---")

    report = evaluate_solved_soft_connectivity(
        context,
        solver,
    )

    check(
        "Evaluation completed successfully",
        report["success"],
    )

    check(
        "Actual CP-SAT geometry evaluated",
        report["geometry_source"] == "cp_sat_solution",
    )

    check(
        "All preferences satisfied",
        report["all_preferences_satisfied"],
    )

    check(
        "Three preferences evaluated",
        report["total_soft_requirements"] == 3,
    )

    check(
        "Three preferences satisfied",
        report["satisfied_soft_requirements"] == 3,
    )

    check(
        "Zero unsatisfied preferences",
        report["unsatisfied_soft_requirements"] == 0,
    )

    check(
        "Full unweighted satisfaction",
        report["satisfaction_percentage"] == 100.0,
    )

    check(
        "Total weight is twenty",
        report["total_weight"] == 20,
    )

    check(
        "Full weight earned",
        report["satisfied_weight"] == 20,
    )

    check(
        "Zero weight lost",
        report["unsatisfied_weight"] == 0,
    )

    check(
        "Full weighted satisfaction",
        report["weighted_satisfaction_percentage"]
        == 100.0,
    )

    check(
        "Three unique geometric contacts",
        report["unique_geometric_contacts"] == 3,
    )

    check(
        "All unique contacts satisfied",
        report["satisfied_unique_contacts"] == 3,
    )

    check(
        "No unsatisfied preferences recorded",
        report["unsatisfied_preferences"] == [],
    )

    check(
        "Soft optimization not falsely implemented",
        not report["soft_optimization_implemented"],
    )

    check(
        "Actual doors not falsely verified",
        not report["doors_verified"],
    )

    # ========================================================
    # 6. CATEGORY-WISE EVALUATION
    # ========================================================

    print("\n--- Category-wise evaluation ---")

    expected_weights = {
        "adjacency": 8,
        "connection": 2,
        "access": 10,
    }

    for category, weight in expected_weights.items():

        summary = report["category_summary"][category]

        check(
            f"{category}: one preference",
            summary["total"] == 1,
        )

        check(
            f"{category}: correct total weight",
            summary["total_weight"] == weight,
        )

        check(
            f"{category}: full weight earned",
            summary["satisfied_weight"] == weight,
        )

        check(
            f"{category}: full weighted satisfaction",
            summary["weighted_satisfaction_percentage"]
            == 100.0,
        )

    # ========================================================
    # 7. HIGH-WEIGHT PREFERENCE FAILURE
    # ========================================================

    print("\n--- High-weight preference failure ---")

    modified = deepcopy(rectangles)

    modified[GARDEN]["x"] = max(
        room["x"] + room["width"]
        for room in rectangles.values()
    ) + 100

    high_weight_failure = evaluate_soft_connectivity_geometry(
        context,
        modified,
        building,
    )

    check(
        "Evaluation succeeds despite preference failure",
        high_weight_failure["success"],
    )

    check(
        "Not all preferences satisfied",
        not high_weight_failure[
            "all_preferences_satisfied"
        ],
    )

    check(
        "Two preferences remain satisfied",
        high_weight_failure[
            "satisfied_soft_requirements"
        ] == 2,
    )

    check(
        "One preference unsatisfied",
        high_weight_failure[
            "unsatisfied_soft_requirements"
        ] == 1,
    )

    check(
        "Unweighted satisfaction approximately 66.67 percent",
        math.isclose(
            high_weight_failure["satisfaction_percentage"],
            2 / 3 * 100,
        ),
    )

    check(
        "Ten weight points earned",
        high_weight_failure["satisfied_weight"] == 10,
    )

    check(
        "Ten weight points lost",
        high_weight_failure["unsatisfied_weight"] == 10,
    )

    check(
        "Weighted satisfaction is 50 percent",
        high_weight_failure[
            "weighted_satisfaction_percentage"
        ] == 50.0,
    )

    check(
        "Failed access preference identified",
        high_weight_failure[
            "unsatisfied_preferences"
        ][0]["relationship_type"] == "access",
    )

    check(
        "Failed preference weight preserved",
        high_weight_failure[
            "unsatisfied_preferences"
        ][0]["weight"] == 10,
    )

    check(
        "One unique contact unsatisfied",
        high_weight_failure[
            "unsatisfied_unique_contacts"
        ] == 1,
    )

    # ========================================================
    # 8. LOW-WEIGHT PREFERENCE FAILURE
    # ========================================================

    print("\n--- Low-weight preference failure ---")

    modified = deepcopy(rectangles)

    modified[PARKING]["x"] = max(
        room["x"] + room["width"]
        for room in rectangles.values()
    ) + 100

    low_weight_failure = evaluate_soft_connectivity_geometry(
        context,
        modified,
        building,
    )

    check(
        "One low-weight preference failed",
        low_weight_failure[
            "unsatisfied_soft_requirements"
        ] == 1,
    )

    check(
        "Same unweighted satisfaction",
        math.isclose(
            low_weight_failure["satisfaction_percentage"],
            high_weight_failure["satisfaction_percentage"],
        ),
    )

    check(
        "Eighteen weight points earned",
        low_weight_failure["satisfied_weight"] == 18,
    )

    check(
        "Two weight points lost",
        low_weight_failure["unsatisfied_weight"] == 2,
    )

    check(
        "Weighted satisfaction is 90 percent",
        low_weight_failure[
            "weighted_satisfaction_percentage"
        ] == 90.0,
    )

    check(
        "Low-weight failure scores better",
        low_weight_failure[
            "weighted_satisfaction_percentage"
        ] > high_weight_failure[
            "weighted_satisfaction_percentage"
        ],
    )

    # ========================================================
    # 9. SOFT-ONLY FAILURE INDEPENDENCE
    # ========================================================

    print("\n--- Soft-only failure independence ---")

    # Remove mandatory connectivity requirements
    # from a separate evaluation context.

    empty_context = create_context(
        include_requirements=False
    )

    empty_solver = solve_context(empty_context)

    empty_geometry = extract_solved_directional_geometry(
        empty_context,
        empty_solver,
    )

    set_soft_relationships(
        empty_context,
        [
            make_soft_relationship(
                "adjacent_to",
                KITCHEN,
                LIVING,
                weight=8,
            ),
        ],
    )

    disconnected = deepcopy(
        empty_geometry["rectangles"]
    )

    disconnected[KITCHEN]["x"] = max(
        room["x"] + room["width"]
        for room in disconnected.values()
    ) + 100

    soft_only_report = evaluate_soft_connectivity_geometry(
        empty_context,
        disconnected,
        empty_geometry["building"],
    )

    mandatory_report = verify_mandatory_connectivity_geometry(
        empty_context,
        disconnected,
        empty_geometry["building"],
    )

    check(
        "Soft-only preference unsatisfied",
        not soft_only_report[
            "all_preferences_satisfied"
        ],
    )

    check(
        "Soft evaluation still successful",
        soft_only_report["success"],
    )

    check(
        "Soft failure does not invalidate mandatory connectivity",
        mandatory_report["success"],
    )

    check(
        "Soft preference has no mandatory validity effect",
        not soft_only_report[
            "affects_mandatory_validity"
        ],
    )

    check(
        "Zero weighted satisfaction correctly reported",
        soft_only_report[
            "weighted_satisfaction_percentage"
        ] == 0.0,
    )

    # ========================================================
    # 10. EQUIVALENT CONTACT REUSE
    # ========================================================

    print("\n--- Equivalent soft contact reuse ---")

    set_soft_relationships(
        context,
        [
            make_soft_relationship(
                "adjacent_to",
                KITCHEN,
                LIVING,
                weight=3,
            ),

            make_soft_relationship(
                "connected",
                LIVING,
                KITCHEN,
                weight=7,
            ),
        ],
    )

    reuse_report = evaluate_soft_connectivity_geometry(
        context,
        rectangles,
        building,
    )

    check(
        "Two semantic preferences preserved",
        reuse_report["total_soft_requirements"] == 2,
    )

    check(
        "One equivalent geometric contact",
        reuse_report["unique_geometric_contacts"] == 1,
    )

    check(
        "Both preference weights preserved",
        reuse_report["total_weight"] == 10,
    )

    check(
        "Both preferences satisfied",
        reuse_report["satisfied_soft_requirements"] == 2,
    )

    # ========================================================
    # 11. EMPTY PREFERENCE CONFIGURATION
    # ========================================================

    print("\n--- Empty soft preferences ---")

    set_soft_relationships(context, [])

    empty_report = evaluate_soft_connectivity_geometry(
        context,
        rectangles,
        building,
    )

    check(
        "Empty evaluation succeeds",
        empty_report["success"],
    )

    check(
        "Zero soft requirements",
        empty_report["total_soft_requirements"] == 0,
    )

    check(
        "Zero total weight",
        empty_report["total_weight"] == 0,
    )

    check(
        "Empty unweighted satisfaction is 100 percent",
        empty_report["satisfaction_percentage"] == 100.0,
    )

    check(
        "Empty weighted satisfaction is 100 percent",
        empty_report[
            "weighted_satisfaction_percentage"
        ] == 100.0,
    )

    check(
        "Empty preferences considered satisfied",
        empty_report["all_preferences_satisfied"],
    )

    # ========================================================
    # 12. INVALID PREFERENCES
    # ========================================================

    print("\n--- Invalid soft preferences ---")

    set_soft_relationships(
        context,
        [
            make_soft_relationship(
                "adjacent_to",
                KITCHEN,
                LIVING,
                weight=11,
            ),
        ],
    )

    check(
        "Invalid preference weight rejected",
        raises_value_error(
            lambda: collect_soft_connectivity_requirements(
                context
            )
        ),
    )

    set_soft_relationships(
        context,
        preferences,
    )

    incomplete = deepcopy(rectangles)

    del incomplete[GARDEN]

    check(
        "Missing required geometry rejected",
        raises_value_error(
            lambda: evaluate_soft_connectivity_geometry(
                context,
                incomplete,
                building,
            )
        ),
    )

    check(
        "Missing perimeter geometry rejected",
        raises_value_error(
            lambda: evaluate_soft_connectivity_geometry(
                context,
                rectangles,
            )
        ),
    )

    # ========================================================
    # 13. INPUT AND MODEL PRESERVATION
    # ========================================================

    print("\n--- Input and model preservation ---")

    check(
        "Original hard relationships unchanged",
        context["prepared_inputs"]["relationships"]["hard"]
        == original_hard,
    )

    check(
        "Original attachments unchanged",
        context["prepared_inputs"]["attachments"]
        == original_attachments,
    )

    check(
        "Soft preferences preserved",
        context["prepared_inputs"]["relationships"]["soft"]
        == original_soft,
    )

    check(
        "Original rectangles unchanged",
        rectangles == original_rectangles,
    )

    check(
        "Original building unchanged",
        building == original_building,
    )

    check(
        "No mathematical constraints added",
        len(context["model"].proto.constraints)
        == original_constraint_count,
    )

    check(
        "Evaluation report JSON serializable",
        json.loads(json.dumps(report)) == report,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    compact_summary = {
        key: value
        for key, value in report.items()
        if key != "reports"
    }

    print(
        "\n===== SOFT CONNECTIVITY "
        "EVALUATION SUMMARY ====="
    )

    print(json.dumps(compact_summary, indent=4))

    print("\n===== WEIGHTED COMPARISON =====")

    print(json.dumps({
        "all_preferences_satisfied": 100.0,

        "high_weight_failure":
            high_weight_failure[
                "weighted_satisfaction_percentage"
            ],

        "low_weight_failure":
            low_weight_failure[
                "weighted_satisfaction_percentage"
            ],
    }, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll soft connectivity evaluation "
        "tests passed!"
    )


if __name__ == "__main__":

    main()
