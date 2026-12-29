
"""
Independent Connectivity Verification Tests
===========================================

Stage 4 - Milestone 6 - Step 6.8.6
"""

import json
import math

from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    verify_combined_connectivity_solution,
    verify_mandatory_connectivity_geometry,
    evaluate_soft_connectivity_geometry,
    verify_connectivity_constraint_coverage,
    build_combined_connectivity_verification_report,
    extract_solved_directional_geometry,
    CONNECTIVITY_REGISTRY_CATEGORIES,
    REIFIED_CONTACT_CATEGORY,
    create_cp_sat_solver,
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

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
)

from utils.test_reified_contact_constraints_v1 import (
    raises_value_error,
)


def get_semantic_records(context):

    return [
        record
        for record in context["constraint_registry"]
        if record.get("category")
        in CONNECTIVITY_REGISTRY_CATEGORIES
    ]


def get_activation_records(context):

    return [
        record
        for record in context["constraint_registry"]
        if record.get("category")
        == REIFIED_CONTACT_CATEGORY
        and record.get("type")
        == "mandatory_contact_activation"
    ]


def disconnect_room(rectangles, room_id):
    """
    Deliberately disconnect a room for independent
    geometry verification testing.
    """

    modified = deepcopy(rectangles)

    maximum_x = max(
        room["x"] + room["width"]
        for room in modified.values()
    )

    modified[room_id]["x"] = maximum_x + 100

    return modified


def main():

    print(
        "\n===== INDEPENDENT CONNECTIVITY "
        "VERIFICATION TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. BASELINE VALID SOLUTION
    # ========================================================

    print("\n--- Baseline valid solution ---")

    context = create_context()

    solver = solve_context(context)

    baseline = verify_combined_connectivity_solution(
        context,
        solver,
    )

    geometry = extract_solved_directional_geometry(
        context,
        solver,
    )

    rectangles = geometry["rectangles"]

    building = geometry["building"]

    original_inputs = deepcopy(
        context["prepared_inputs"]
    )

    original_registry = deepcopy(
        context["constraint_registry"]
    )

    original_rectangles = deepcopy(rectangles)

    original_building = deepcopy(building)

    check(
        "Baseline verification successful",
        baseline["success"],
    )

    check(
        "Fundamental geometry verified",
        baseline["fundamental_verified"],
    )

    check(
        "Directional geometry verified",
        baseline["directional_verified"],
    )

    check(
        "Mandatory connectivity verified",
        baseline["mandatory_connectivity_verified"],
    )

    check(
        "Constraint coverage verified",
        baseline["constraint_coverage_verified"],
    )

    check(
        "All implemented mandatory requirements verified",
        baseline[
            "implemented_mandatory_requirements_verified"
        ],
    )

    check(
        "Six mandatory requirements satisfied",
        baseline["mandatory_connectivity_report"][
            "passed_mandatory_requirements"
        ] == 6,
    )

    check(
        "Five unique contacts verified",
        baseline["verified_unique_mandatory_contacts"]
        == 5,
    )

    # ========================================================
    # 2. MISSING SEMANTIC CONSTRAINT
    # ========================================================

    print("\n--- Missing semantic constraint ---")

    damaged = create_context()

    damaged_solver = solve_context(damaged)

    record = get_semantic_records(damaged)[0]

    damaged["constraint_registry"].remove(record)

    report = verify_combined_connectivity_solution(
        damaged,
        damaged_solver,
    )

    check(
        "Missing semantic constraint rejected",
        not report["success"],
    )

    check(
        "Geometry remains valid",
        report["mandatory_connectivity_verified"],
    )

    check(
        "Constraint coverage fails",
        not report["constraint_coverage_verified"],
    )

    check(
        "Mandatory verification rejected",
        not report[
            "implemented_mandatory_requirements_verified"
        ],
    )

    check(
        "Correct failed layer identified",
        report["layer_summary"][
            "failed_mandatory_layers"
        ] == ["constraint_coverage"],
    )

    # ========================================================
    # 3. DUPLICATE SEMANTIC CONSTRAINT
    # ========================================================

    print("\n--- Duplicate semantic constraint ---")

    damaged = create_context()

    damaged_solver = solve_context(damaged)

    damaged["constraint_registry"].append(
        deepcopy(get_semantic_records(damaged)[0])
    )

    report = verify_combined_connectivity_solution(
        damaged,
        damaged_solver,
    )

    check(
        "Duplicate semantic constraint rejected",
        not report["success"],
    )

    check(
        "Duplicate count correctly identified",
        report["constraint_coverage_report"][
            "requirement_coverage"
        ]["duplicate_count"] == 1,
    )

    check(
        "Geometry remains satisfied",
        report["mandatory_connectivity_verified"],
    )

    # ========================================================
    # 4. INVALID CONTACT REFERENCE
    # ========================================================

    print("\n--- Invalid contact reference ---")

    damaged = create_context()

    damaged_solver = solve_context(damaged)

    get_semantic_records(damaged)[0][
        "contact_id"
    ] = 999999

    report = verify_combined_connectivity_solution(
        damaged,
        damaged_solver,
    )

    check(
        "Invalid contact reference rejected",
        not report["success"],
    )

    check(
        "Contact reference verification failed",
        not report["constraint_coverage_report"][
            "contact_references_verified"
        ],
    )

    check(
        "Invalid contact diagnostic available",
        any(
            "missing_geometric_contact"
            in item["violations"]
            for item in report[
                "constraint_coverage_report"
            ]["invalid_applied_records"]
        ),
    )

    # ========================================================
    # 5. MISSING ACTIVATION
    # ========================================================

    print("\n--- Missing mandatory activation ---")

    damaged = create_context()

    damaged_solver = solve_context(damaged)

    activation = get_activation_records(damaged)[0]

    damaged["constraint_registry"].remove(
        activation
    )

    report = verify_combined_connectivity_solution(
        damaged,
        damaged_solver,
    )

    check(
        "Missing activation rejected",
        not report["success"],
    )

    check(
        "Activation coverage failed",
        not report["constraint_coverage_report"][
            "mandatory_activation_coverage_verified"
        ],
    )

    check(
        "Missing activation ID identified",
        activation["contact_id"]
        in report["constraint_coverage_report"][
            "activation_coverage"
        ]["missing_activation_ids"],
    )

    # ========================================================
    # 6. DISCONNECTED BATHROOM
    # ========================================================

    print("\n--- Disconnected attached bathroom ---")

    modified = disconnect_room(
        rectangles,
        BATHROOM,
    )

    bathroom_report = (
        verify_mandatory_connectivity_geometry(
            context,
            modified,
            building,
        )
    )

    check(
        "Disconnected bathroom rejected",
        not bathroom_report["success"],
    )

    check(
        "Exactly one mandatory requirement failed",
        bathroom_report[
            "failed_mandatory_requirements"
        ] == 1,
    )

    check(
        "Five mandatory requirements remain satisfied",
        bathroom_report[
            "passed_mandatory_requirements"
        ] == 5,
    )

    check(
        "Attachment failure identified",
        bathroom_report["category_summary"][
            "attachment"
        ]["failed"] == 1,
    )

    check(
        "Bathroom failure satisfaction correct",
        math.isclose(
            bathroom_report[
                "mandatory_satisfaction_percentage"
            ],
            5 / 6 * 100,
        ),
    )

    check(
        "One unique contact failed",
        bathroom_report["failed_unique_contacts"]
        == 1,
    )

    # ========================================================
    # 7. DISCONNECTED GARDEN
    # ========================================================

    print("\n--- Disconnected garden ---")

    modified = disconnect_room(
        rectangles,
        GARDEN,
    )

    garden_report = (
        verify_mandatory_connectivity_geometry(
            context,
            modified,
            building,
        )
    )

    check(
        "Disconnected garden rejected",
        not garden_report["success"],
    )

    check(
        "Three garden requirements failed",
        garden_report[
            "failed_mandatory_requirements"
        ] == 3,
    )

    check(
        "Two unique geometric contacts failed",
        garden_report["failed_unique_contacts"]
        == 2,
    )

    check(
        "Mandatory satisfaction reduced to 50 percent",
        garden_report[
            "mandatory_satisfaction_percentage"
        ] == 50.0,
    )

    check(
        "Garden access failure identified",
        garden_report["category_summary"][
            "access"
        ]["failed"] == 1,
    )

    check(
        "Garden attachment failure identified",
        garden_report["category_summary"][
            "attachment"
        ]["failed"] == 1,
    )

    check(
        "Parking connection remains satisfied",
        garden_report["category_summary"][
            "connection"
        ]["passed"] == 1,
    )

    # ========================================================
    # 8. COMBINED REPORT FAILURE PROPAGATION
    # ========================================================

    print("\n--- Combined failure propagation ---")

    # Controlled report aggregation test.
    # The modified geometry is not a valid overall plan.
    # Other reports are retained only to isolate the
    # mandatory connectivity failure.

    combined_failure = (
        build_combined_connectivity_verification_report(
            context,
            baseline["fundamental_report"],
            baseline["directional_report"],
            garden_report,
            baseline["constraint_coverage_report"],
            baseline["soft_connectivity_report"],
        )
    )

    check(
        "Connectivity failure propagates",
        not combined_failure["success"],
    )

    check(
        "Overall geometry verification rejected",
        not combined_failure["geometry_verified"],
    )

    check(
        "Mandatory connectivity layer identified",
        combined_failure["layer_summary"][
            "failed_mandatory_layers"
        ] == ["mandatory_connectivity"],
    )

    check(
        "Failed mandatory score preserved",
        combined_failure[
            "mandatory_connectivity_satisfaction"
        ] == 50.0,
    )

    # ========================================================
    # 9. SOFT PREFERENCE INDEPENDENCE
    # ========================================================

    print("\n--- Soft preference independence ---")

    soft_context = create_context()

    soft_solver = solve_context(soft_context)

    soft_geometry = extract_solved_directional_geometry(
        soft_context,
        soft_solver,
    )

    # Inject a controlled soft preference into the
    # evaluation input without modifying the model.

    soft_context["prepared_inputs"][
        "relationships"
    ]["soft"] = [
        {
            "type": "adjacent_to",
            "source": MASTER,
            "target": GARDEN,
            "priority": "soft",
            "weight": 10,
        }
    ]

    soft_report = evaluate_soft_connectivity_geometry(
        soft_context,
        soft_geometry["rectangles"],
        soft_geometry["building"],
    )

    check(
        "Soft preference evaluated",
        soft_report["success"],
    )

    check(
        "One soft preference available",
        soft_report["total_soft_requirements"] == 1,
    )

    check(
        "Soft preference weight preserved",
        soft_report["total_weight"] == 10,
    )

    check(
        "Soft evaluation does not affect mandatory validity",
        not soft_report["affects_mandatory_validity"],
    )

    combined_soft = verify_combined_connectivity_solution(
        soft_context,
        soft_solver,
    )

    check(
        "Mandatory validity preserved",
        combined_soft[
            "implemented_mandatory_requirements_verified"
        ],
    )

    check(
        "Combined verification succeeds",
        combined_soft["success"],
    )

    # ========================================================
    # 10. DEFERRED HARD RELATIONSHIPS
    # ========================================================

    print("\n--- Deferred hard relationships ---")

    deferred_context = create_context()

    deferred_solver = solve_context(
        deferred_context
    )

    # Inject an advanced requirement to verify that
    # pending requirements are honestly reported.

    deferred_context["prepared_inputs"][
        "relationships"
    ]["hard"].append({
        "type": "near",
        "source": MASTER,
        "target": GARDEN,
        "priority": "hard",
        "distance": 60,
        "distance_unit": "inch",
    })

    deferred_report = (
        verify_combined_connectivity_solution(
            deferred_context,
            deferred_solver,
        )
    )

    check(
        "Deferred hard relationship identified",
        deferred_report["pending_requirements"][
            "deferred_hard_advanced_relationships"
        ] == 1,
    )

    check(
        "Implemented mandatory constraints remain verified",
        deferred_report[
            "implemented_mandatory_requirements_verified"
        ],
    )

    check(
        "Complete hard spatial verification not claimed",
        not deferred_report[
            "all_hard_spatial_relationships_verified"
        ],
    )

    check(
        "Complete mandatory verification remains pending",
        not deferred_report[
            "all_mandatory_requirements_verified"
        ],
    )

    # ========================================================
    # 11. INFEASIBLE MODEL
    # ========================================================

    print("\n--- Infeasible solver solution ---")

    infeasible_context = create_context()

    model = infeasible_context["model"]

    living_x = infeasible_context[
        "room_variables"
    ][LIVING]["x"]

    # Contradictory mandatory constraints.

    model.add(living_x == 0)

    model.add(living_x == 1)

    infeasible_solver = create_cp_sat_solver(
        TEST_CONFIG
    )

    status = infeasible_solver.solve(model)

    status_name = infeasible_solver.status_name(
        status
    )

    check(
        "Infeasibility proven",
        status_name == "INFEASIBLE",
    )

    check(
        "Combined verification rejects infeasible solution",
        raises_value_error(
            lambda: verify_combined_connectivity_solution(
                infeasible_context,
                infeasible_solver,
            )
        ),
    )

    check(
        "No geometry extracted from infeasible solution",
        raises_value_error(
            lambda: extract_solved_directional_geometry(
                infeasible_context,
                infeasible_solver,
            )
        ),
    )

    # ========================================================
    # 12. EMPTY REQUIREMENTS
    # ========================================================

    print("\n--- Empty connectivity requirements ---")

    empty_context = create_context(
        include_requirements=False
    )

    empty_solver = solve_context(empty_context)

    empty_report = (
        verify_combined_connectivity_solution(
            empty_context,
            empty_solver,
        )
    )

    check(
        "Empty connectivity accepted",
        empty_report["success"],
    )

    check(
        "Zero mandatory contacts",
        empty_report["unique_mandatory_contacts"] == 0,
    )

    check(
        "Zero pending semantic door requirements",
        empty_report["door_requirements_pending"] == 0,
    )

    check(
        "Empty connectivity satisfaction is 100 percent",
        empty_report[
            "mandatory_connectivity_satisfaction"
        ] == 100.0,
    )

    # ========================================================
    # 13. HONEST IMPLEMENTATION STATUS
    # ========================================================

    print("\n--- Implementation status ---")

    check(
        "Actual doors not falsely verified",
        not baseline["doors_verified"],
    )

    check(
        "Circulation not falsely verified",
        not baseline["circulation_verified"],
    )

    check(
        "Soft optimization remains pending",
        baseline["pending_requirements"][
            "soft_optimization_pending"
        ],
    )

    check(
        "Mathematical encoding proof not falsely claimed",
        not baseline[
            "mathematical_encoding_independently_verified"
        ],
    )

    # ========================================================
    # 14. INPUT PRESERVATION
    # ========================================================

    print("\n--- Input preservation ---")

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
        "Original rectangles unchanged",
        rectangles == original_rectangles,
    )

    check(
        "Original building unchanged",
        building == original_building,
    )

    check(
        "Baseline report JSON serializable",
        json.loads(json.dumps(baseline)) == baseline,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    summary = {
        "baseline_verification": baseline["success"],

        "mandatory_connectivity_satisfaction":
            baseline[
                "mandatory_connectivity_satisfaction"
            ],

        "bathroom_failure_satisfaction":
            bathroom_report[
                "mandatory_satisfaction_percentage"
            ],

        "garden_failure_satisfaction":
            garden_report[
                "mandatory_satisfaction_percentage"
            ],

        "deferred_hard_requirements":
            deferred_report["pending_requirements"][
                "deferred_hard_advanced_relationships"
            ],

        "infeasible_solution_rejected": True,

        "doors_verified": False,

        "circulation_verified": False,

        "tests_passed": passed,
    }

    print(
        "\n===== INDEPENDENT CONNECTIVITY "
        "VERIFICATION SUMMARY ====="
    )

    print(json.dumps(summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll independent connectivity "
        "verification tests passed!"
    )


if __name__ == "__main__":

    main()
