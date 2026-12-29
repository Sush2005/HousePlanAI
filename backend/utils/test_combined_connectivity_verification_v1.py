
"""
Combined Connectivity Verification Tests
========================================

Stage 4 - Milestone 6 - Step 6.8.5
"""

import json

from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    summarize_combined_verification_layers,
    build_combined_connectivity_verification_report,
    verify_combined_connectivity_solution,
    get_combined_connectivity_verification_summary,
    CONNECTIVITY_REGISTRY_CATEGORIES,
)

from utils.test_spatial_connectivity_classification_v1 import (
    create_context,
)

from utils.test_combined_spatial_connectivity_v1 import (
    solve_context,
)


def main():

    print(
        "\n===== COMBINED CONNECTIVITY "
        "VERIFICATION TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. MODEL PREPARATION
    # ========================================================

    print("\n--- Model preparation ---")

    context = create_context()

    original_inputs = deepcopy(
        context["prepared_inputs"]
    )

    original_registry = deepcopy(
        context["constraint_registry"]
    )

    original_constraint_count = len(
        context["model"].proto.constraints
    )

    solver = solve_context(context)

    report = verify_combined_connectivity_solution(
        context,
        solver,
    )

    check(
        "Actual CP-SAT solution evaluated",
        report["geometry_source"] == "cp_sat_solution",
    )

    check(
        "Feasible solver status",
        report["solver_status"] in (
            "OPTIMAL",
            "FEASIBLE",
        ),
    )

    check(
        "Six rooms verified",
        report["total_rooms"] == 6,
    )

    # ========================================================
    # 2. COMBINED VERIFICATION
    # ========================================================

    print("\n--- Combined verification ---")

    check(
        "Combined verification successful",
        report["success"],
    )

    check(
        "Verification performed",
        report["verification_performed"],
    )

    check(
        "Fundamental geometry verified",
        report["fundamental_verified"],
    )

    check(
        "Directional geometry verified",
        report["directional_verified"],
    )

    check(
        "Mandatory connectivity verified",
        report["mandatory_connectivity_verified"],
    )

    check(
        "Constraint coverage verified",
        report["constraint_coverage_verified"],
    )

    check(
        "Soft connectivity evaluated",
        report["soft_connectivity_evaluated"],
    )

    check(
        "Overall implemented geometry verified",
        report["geometry_verified"],
    )

    check(
        "Implemented mandatory requirements verified",
        report[
            "implemented_mandatory_requirements_verified"
        ],
    )

    # ========================================================
    # 3. VERIFICATION LAYERS
    # ========================================================

    print("\n--- Verification layers ---")

    layers = report["layer_summary"]

    check(
        "Four mandatory verification layers",
        layers["total_mandatory_layers"] == 4,
    )

    check(
        "Four mandatory layers passed",
        len(layers["passed_mandatory_layers"]) == 4,
    )

    check(
        "No failed mandatory layers",
        layers["failed_mandatory_layers"] == [],
    )

    check(
        "No failed optional evaluations",
        layers["failed_optional_evaluations"] == [],
    )

    check(
        "Full mandatory layer satisfaction",
        layers[
            "mandatory_layer_satisfaction_percentage"
        ] == 100.0,
    )

    check(
        "Five verification layers available",
        len(layers["layers"]) == 5,
    )

    check(
        "Soft connectivity remains optional",
        not layers["layers"][
            "soft_connectivity"
        ]["mandatory"],
    )

    # ========================================================
    # 4. CONNECTIVITY METRICS
    # ========================================================

    print("\n--- Connectivity metrics ---")

    check(
        "Full mandatory connectivity satisfaction",
        report[
            "mandatory_connectivity_satisfaction"
        ] == 100.0,
    )

    check(
        "Five unique mandatory contacts",
        report["unique_mandatory_contacts"] == 5,
    )

    check(
        "All unique mandatory contacts verified",
        report[
            "verified_unique_mandatory_contacts"
        ] == 5,
    )

    check(
        "Four direct access geometries ready",
        report["direct_access_geometry_ready"] == 4,
    )

    check(
        "Four semantic door requirements pending",
        report["door_requirements_pending"] == 4,
    )

    # ========================================================
    # 5. PENDING IMPLEMENTATION
    # ========================================================

    print("\n--- Pending implementation ---")

    pending = report["pending_requirements"]

    check(
        "Doors not falsely verified",
        not report["doors_verified"],
    )

    check(
        "Circulation not falsely verified",
        not report["circulation_verified"],
    )

    check(
        "Complete mandatory verification not falsely claimed",
        not report[
            "all_mandatory_requirements_verified"
        ],
    )

    check(
        "Mathematical encoding proof not falsely claimed",
        not report[
            "mathematical_encoding_independently_verified"
        ],
    )

    check(
        "Soft optimization remains pending",
        pending["soft_optimization_pending"],
    )

    check(
        "Advanced spatial constraints remain pending",
        not pending[
            "advanced_spatial_constraints_implemented"
        ],
    )

    check(
        "Door planning remains pending",
        not pending["door_planning_implemented"],
    )

    # ========================================================
    # 6. CONTROLLED LAYER FAILURE TESTS
    # ========================================================

    print("\n--- Mandatory layer failure detection ---")

    fundamental = report["fundamental_report"]

    directional = report["directional_report"]

    mandatory = report[
        "mandatory_connectivity_report"
    ]

    coverage = report[
        "constraint_coverage_report"
    ]

    soft = report["soft_connectivity_report"]

    base_reports = [
        fundamental,
        directional,
        mandatory,
        coverage,
        soft,
    ]

    layer_names = (
        "fundamental_geometry",
        "directional_geometry",
        "mandatory_connectivity",
        "constraint_coverage",
    )

    for index, name in enumerate(layer_names):

        modified = deepcopy(base_reports)

        modified[index]["success"] = False

        failure = (
            summarize_combined_verification_layers(
                *modified
            )
        )

        check(
            f"{name}: failure detected",
            not failure["success"],
        )

        check(
            f"{name}: mandatory validity rejected",
            not failure[
                "mandatory_requirements_satisfied"
            ],
        )

        check(
            f"{name}: correct layer identified",
            failure["failed_mandatory_layers"]
            == [name],
        )

        check(
            f"{name}: three mandatory layers remain valid",
            len(
                failure["passed_mandatory_layers"]
            ) == 3,
        )

        check(
            f"{name}: layer satisfaction is 75 percent",
            failure[
                "mandatory_layer_satisfaction_percentage"
            ] == 75.0,
        )

    # ========================================================
    # 7. SOFT PREFERENCE FAILURE
    # ========================================================

    print("\n--- Soft preference independence ---")

    modified_soft = deepcopy(soft)

    modified_soft["success"] = True

    modified_soft[
        "all_preferences_satisfied"
    ] = False

    modified_soft[
        "weighted_satisfaction_percentage"
    ] = 50.0

    modified_soft[
        "satisfaction_percentage"
    ] = 50.0

    soft_failure = (
        build_combined_connectivity_verification_report(
            context,
            fundamental,
            directional,
            mandatory,
            coverage,
            modified_soft,
        )
    )

    check(
        "Unsatisfied soft preference accepted",
        soft_failure["success"],
    )

    check(
        "Mandatory validity preserved",
        soft_failure[
            "implemented_mandatory_requirements_verified"
        ],
    )

    check(
        "Soft preference failure preserved",
        not soft_failure[
            "all_soft_connectivity_preferences_satisfied"
        ],
    )

    check(
        "Weighted score preserved",
        soft_failure[
            "weighted_soft_connectivity_satisfaction"
        ] == 50.0,
    )

    # ========================================================
    # 8. SOFT EVALUATION FAILURE
    # ========================================================

    print("\n--- Soft evaluation failure ---")

    failed_evaluation = deepcopy(soft)

    failed_evaluation["success"] = False

    evaluation_failure = (
        summarize_combined_verification_layers(
            fundamental,
            directional,
            mandatory,
            coverage,
            failed_evaluation,
        )
    )

    check(
        "Evaluation failure detected",
        not evaluation_failure["success"],
    )

    check(
        "Mandatory geometry validity preserved",
        evaluation_failure[
            "mandatory_requirements_satisfied"
        ],
    )

    check(
        "Optional evaluation failure identified",
        evaluation_failure[
            "failed_optional_evaluations"
        ] == ["soft_connectivity"],
    )

    # ========================================================
    # 9. ACTUAL REGISTRY TAMPERING
    # ========================================================

    print("\n--- Actual registry tampering ---")

    damaged_context = create_context()

    damaged_solver = solve_context(
        damaged_context
    )

    record = next(
        item
        for item in damaged_context[
            "constraint_registry"
        ]
        if item.get("category")
        in CONNECTIVITY_REGISTRY_CATEGORIES
    )

    damaged_context[
        "constraint_registry"
    ].remove(record)

    damaged_report = (
        verify_combined_connectivity_solution(
            damaged_context,
            damaged_solver,
        )
    )

    check(
        "Missing registry requirement detected",
        not damaged_report["success"],
    )

    check(
        "Constraint coverage failed",
        not damaged_report[
            "constraint_coverage_verified"
        ],
    )

    check(
        "Mandatory connectivity geometry still valid",
        damaged_report[
            "mandatory_connectivity_verified"
        ],
    )

    check(
        "Implemented mandatory verification rejected",
        not damaged_report[
            "implemented_mandatory_requirements_verified"
        ],
    )

    check(
        "Correct failed verification layer identified",
        damaged_report[
            "layer_summary"
        ]["failed_mandatory_layers"]
        == ["constraint_coverage"],
    )

    # ========================================================
    # 10. EMPTY CONNECTIVITY CONFIGURATION
    # ========================================================

    print("\n--- Empty connectivity configuration ---")

    empty_context = create_context(
        include_requirements=False
    )

    empty_solver = solve_context(
        empty_context
    )

    empty_report = (
        verify_combined_connectivity_solution(
            empty_context,
            empty_solver,
        )
    )

    check(
        "Empty connectivity verification successful",
        empty_report["success"],
    )

    check(
        "Zero mandatory contacts",
        empty_report["unique_mandatory_contacts"] == 0,
    )

    check(
        "Zero pending semantic doors",
        empty_report["door_requirements_pending"] == 0,
    )

    check(
        "Empty mandatory connectivity satisfied",
        empty_report[
            "mandatory_connectivity_satisfaction"
        ] == 100.0,
    )

    check(
        "Empty soft connectivity satisfied",
        empty_report[
            "weighted_soft_connectivity_satisfaction"
        ] == 100.0,
    )

    # ========================================================
    # 11. COMPACT REPORT
    # ========================================================

    print("\n--- Compact verification report ---")

    compact = (
        get_combined_connectivity_verification_summary(
            report
        )
    )

    check(
        "Compact summary preserves success",
        compact["success"] == report["success"],
    )

    check(
        "Compact summary preserves mandatory score",
        compact[
            "mandatory_connectivity_satisfaction"
        ] == report[
            "mandatory_connectivity_satisfaction"
        ],
    )

    check(
        "Compact summary preserves weighted score",
        compact[
            "weighted_soft_connectivity_satisfaction"
        ] == report[
            "weighted_soft_connectivity_satisfaction"
        ],
    )

    check(
        "Detailed reports excluded from compact summary",
        "fundamental_report" not in compact,
    )

    check(
        "Original detailed report preserved",
        "fundamental_report" in report,
    )

    check(
        "Compact report JSON serializable",
        json.loads(json.dumps(compact)) == compact,
    )

    # ========================================================
    # 12. INPUT PRESERVATION
    # ========================================================

    print("\n--- Input and model preservation ---")

    check(
        "Original prepared inputs unchanged",
        context["prepared_inputs"] == original_inputs,
    )

    check(
        "Original registry unchanged",
        context["constraint_registry"]
        == original_registry,
    )

    check(
        "No mathematical constraints added",
        len(context["model"].proto.constraints)
        == original_constraint_count,
    )

    check(
        "Full report JSON serializable",
        json.loads(json.dumps(report)) == report,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print(
        "\n===== COMBINED CONNECTIVITY "
        "VERIFICATION SUMMARY ====="
    )

    print(json.dumps(compact, indent=4))

    print("\n===== VERIFICATION LAYERS =====")

    print(json.dumps(
        report["layer_summary"],
        indent=4,
    ))

    print("\n===== PENDING REQUIREMENTS =====")

    print(json.dumps(
        report["pending_requirements"],
        indent=4,
    ))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll combined connectivity "
        "verification tests passed!"
    )


if __name__ == "__main__":

    main()
