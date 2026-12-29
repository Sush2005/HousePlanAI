
"""
Directional Solver Execution Tests
==================================

Tests unified execution, solver statuses,
independent verification and deferred requirements.
"""

from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_directional_geometry_model,
    build_fundamental_geometry_model,
    execute_directional_solver,
    solve_directional_geometry,
    create_directional_execution_result,
)

from utils.test_directional_model_builder_v1 import (
    make_spec,
)

from utils.test_directional_coverage_v1 import (
    get_relationships,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
    get_case,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


# ============================================================
# 1. TEST HELPERS
# ============================================================

def make_context(relationships=None):

    return build_directional_geometry_model(
        make_spec(relationships),
        config=TEST_CONFIG,
    )


def execute(context):

    return execute_directional_solver(
        context
    )


def expect_value_error(function, *args):

    try:

        function(*args)

    except ValueError:

        return

    raise AssertionError(
        "Expected ValueError."
    )


# ============================================================
# 2. TEST EXECUTION
# ============================================================

def main():

    print(
        "\n===== DIRECTIONAL SOLVER EXECUTION TESTS ====="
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
    # SUCCESSFUL EXECUTION
    # ========================================================

    context = make_context()

    execution = execute(context)

    result = execution["result"]

    check(
        "Successful directional execution",
        result["success"],
    )

    check(
        "Valid solver status",
        result["solver_status"]
        in ("OPTIMAL", "FEASIBLE"),
    )

    check(
        "Solution availability",
        result["solution_available"],
    )

    check(
        "Verification performed",
        result["verification_performed"],
    )

    check(
        "Fundamental geometry verified",
        result["fundamental_verified"],
    )

    check(
        "Directional geometry verified",
        result["directional_verified"],
    )

    check(
        "Combined geometry verified",
        result["geometry_verified"],
    )

    check(
        "Zero hard violations",
        result["verification"][
            "hard_violation_count"
        ] == 0,
    )

    check(
        "Complete hard directional satisfaction",
        result["verification"][
            "hard_directional_satisfaction"
        ] == 100,
    )

    check(
        "Directional stage metadata",
        result["stage"] == "directional_geometry",
    )

    check(
        "Execution statistics available",
        result["statistics"] is not None,
    )

    check(
        "Nonnegative execution time",
        result["statistics"]["wall_time_seconds"] >= 0,
    )

    check(
        "Solver object returned",
        execution["solver"] is not None,
    )

    check(
        "Complete hard relationship verification",
        result["all_hard_relationships_verified"],
    )


    # ========================================================
    # EMPTY DIRECTIONAL REQUIREMENTS
    # ========================================================

    empty = execute(
        make_context([])
    )["result"]

    check(
        "Empty directional execution",
        empty["success"],
    )

    check(
        "Empty directional accounting",
        empty["total_hard_directional"] == 0,
    )


    # ========================================================
    # SOFT REQUIREMENTS
    # ========================================================

    relationships = get_relationships()

    relationships.append({
        "type": "right_of",
        "source": "kitchen_1",
        "target": "living_1",
        "priority": "soft",
        "weight": 7,
    })

    soft = execute(
        make_context(relationships)
    )["result"]

    check(
        "Soft violation preserves success",
        soft["success"],
    )

    check(
        "Soft optimization pending",
        soft["soft_optimization_pending"],
    )

    check(
        "Soft relationship accounting",
        soft["soft_directional_deferred"] == 1,
    )

    check(
        "Actual soft violation measured",
        soft["verification"][
            "directional_report"
        ]["soft_violation_count"] == 1,
    )


    # ========================================================
    # DEFERRED HARD REQUIREMENTS
    # ========================================================

    relationships = get_relationships()

    relationships.append({
        "type": "adjacent_to",
        "source": "kitchen_1",
        "target": "dining_1",
        "priority": "hard",
    })

    deferred = execute(
        make_context(relationships)
    )["result"]

    check(
        "Deferred relationship preserves stage success",
        deferred["success"],
    )

    check(
        "Deferred hard relationship accounting",
        deferred[
            "non_directional_hard_deferred"
        ] == 1,
    )

    check(
        "Incomplete hard verification reported",
        not deferred[
            "all_hard_relationships_verified"
        ],
    )

    check(
        "Incomplete mandatory verification reported",
        not deferred[
            "all_mandatory_requirements_verified"
        ],
    )


    # ========================================================
    # INVALID MODEL BEFORE EXECUTION
    # ========================================================

    corrupted = make_context()

    entry = next(
        entry
        for entry in corrupted["constraint_registry"]
        if entry["category"]
        == "horizontal_relationship"
    )

    corrupted["constraint_registry"].remove(
        entry
    )

    invalid_execution = execute(corrupted)

    invalid = invalid_execution["result"]

    check(
        "Missing coverage rejects execution",
        not invalid["success"],
    )

    check(
        "Invalid model status",
        invalid["solver_status"] == "MODEL_INVALID",
    )

    check(
        "Invalid model not executed",
        invalid_execution["solver"] is None,
    )

    check(
        "Invalid model has no verification",
        not invalid["verification_performed"],
    )

    check(
        "Pre-execution failure diagnostics",
        invalid["diagnostics"]["phase"]
        == "pre_execution_validation",
    )


    # ========================================================
    # ACTUAL INFEASIBLE MODEL
    # ========================================================

    infeasible_context = make_context()

    variables = infeasible_context[
        "room_variables"
    ]

    # Existing hard requirement:
    # kitchen.x_end <= living.x
    #
    # Force the opposite geometry.

    infeasible_context["model"].add(
        variables["kitchen_1"]["x"]
        >= variables["living_1"]["x_end"]
    )

    infeasible = execute(
        infeasible_context
    )["result"]

    check(
        "Actual infeasible model detected",
        infeasible["solver_status"] == "INFEASIBLE",
    )

    check(
        "Infeasibility proven",
        infeasible["infeasibility_proven"],
    )

    check(
        "No infeasible solution available",
        not infeasible["solution_available"],
    )

    check(
        "Infeasible verification skipped",
        infeasible["verification"] is None,
    )

    check(
        "Infeasible execution unsuccessful",
        not infeasible["success"],
    )


    # ========================================================
    # STATUS HANDLING
    # ========================================================

    unknown = create_directional_execution_result(
        context,
        status_name="UNKNOWN",
    )

    check(
        "Unknown status handling",
        not unknown["success"]
        and not unknown["solution_available"],
    )

    check(
        "Unknown is not proven infeasible",
        not unknown["infeasibility_proven"],
    )

    feasible = create_directional_execution_result(
        context,

        status_name="FEASIBLE",

        verification=result["verification"],
    )

    check(
        "Feasible solution accepted",
        feasible["success"],
    )

    check(
        "Feasible does not prove optimality",
        not feasible["optimality_proven"],
    )


    # ========================================================
    # VERIFICATION FAILURE HANDLING
    # ========================================================

    failed_verification = deepcopy(
        result["verification"]
    )

    failed_verification["success"] = False

    failed_verification[
        "directional_verified"
    ] = False

    failed = create_directional_execution_result(
        context,

        status_name="OPTIMAL",

        verification=failed_verification,
    )

    check(
        "Verification failure rejects success",
        not failed["success"],
    )

    check(
        "Failed verification retains solution status",
        failed["solution_available"],
    )

    check(
        "Failed geometry not certified",
        not failed["geometry_verified"],
    )


    # ========================================================
    # UNINITIALIZED MODEL
    # ========================================================

    fundamental = build_fundamental_geometry_model(
        make_spec(),
        config=TEST_CONFIG,
    )

    expect_value_error(
        execute_directional_solver,
        fundamental,
    )

    check(
        "Uninitialized directional model rejected",
        True,
    )


    # ========================================================
    # UNIFIED ENTRY POINT
    # ========================================================

    specification = make_spec()

    original = deepcopy(specification)

    unified = solve_directional_geometry(
        specification,
        config=TEST_CONFIG,
    )

    check(
        "Unified directional entry point",
        unified["result"]["success"],
    )

    check(
        "Complete execution structure",
        set(unified) == {
            "context",
            "solver",
            "result",
        },
    )

    check(
        "Raw specification preservation",
        specification == original,
    )

    check(
        "Execution result JSON serialization",
        json.loads(
            json.dumps(unified["result"])
        ) == unified["result"],
    )


    # ========================================================
    # ATTACHMENT DEFERRAL
    # ========================================================

    attached_spec = deepcopy(
        get_case("Multiple attached bathrooms")
    )

    attached = solve_directional_geometry(
        attached_spec,
        config=TEST_CONFIG,
    )["result"]

    check(
        "Attachment configuration execution",
        attached["success"],
    )

    check(
        "Deferred attachments explicitly reported",
        attached["attachments_deferred"] > 0,
    )

    check(
        "Attachments prevent complete certification",
        not attached[
            "all_mandatory_requirements_verified"
        ],
    )


    # ========================================================
    # DIVERSE CONFIGURATION EXECUTION
    # ========================================================

    print(
        "\n--- Diverse directional execution ---"
    )

    diverse_results = []

    total_rooms = 0

    total_hard = 0

    total_violations = 0

    for name, raw_spec, validator in VALID_CASES:

        execution = solve_directional_geometry(
            deepcopy(raw_spec),
            config=TEST_CONFIG,
        )

        report = execution["result"]

        assert report["success"], report

        assert report["fundamental_verified"]

        assert report["directional_verified"]

        violations = report["verification"][
            "hard_violation_count"
        ]

        assert violations == 0

        total_rooms += report["total_rooms"]

        total_hard += report[
            "total_hard_directional"
        ]

        total_violations += violations

        diverse_results.append({
            "configuration": name,

            "solver_status": report[
                "solver_status"
            ],

            "rooms": report["total_rooms"],

            "hard_directional": report[
                "total_hard_directional"
            ],

            "hard_violations": violations,

            "success": report["success"],
        })

        check(
            f"{name} | "
            f"Rooms: {report['total_rooms']} | "
            f"Status: {report['solver_status']}",
            report["success"],
        )


    # ========================================================
    # FINAL COVERAGE CHECKS
    # ========================================================

    check(
        "All diverse configurations executed",
        len(diverse_results) == 11,
    )

    check(
        "Diverse room accounting",
        total_rooms == 75,
    )

    check(
        "Diverse directional accounting",
        total_hard == 4,
    )

    check(
        "Zero diverse hard violations",
        total_violations == 0,
    )

    check(
        "Diverse result serialization",
        json.loads(
            json.dumps(diverse_results)
        ) == diverse_results,
    )


    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print(
        "\n===== DIRECTIONAL EXECUTION SUMMARY ====="
    )

    summary_keys = [
        "stage",
        "success",
        "solver_status",
        "solution_available",
        "verification_performed",
        "geometry_verified",
        "fundamental_verified",
        "directional_verified",
        "total_rooms",
        "total_hard_directional",
        "all_hard_relationships_verified",
        "all_mandatory_requirements_verified",
        "attachments_deferred",
    ]

    print(json.dumps({
        key: result[key]
        for key in summary_keys
    }, indent=4))

    print(
        "\n===== DIVERSE EXECUTION SUMMARY ====="
    )

    print(json.dumps({
        "configurations": len(diverse_results),

        "room_instances": total_rooms,

        "hard_directional_relationships":
            total_hard,

        "hard_violations": total_violations,
    }, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll directional solver execution tests passed!"
    )
    check(
    "Execution statistics available",
    result["statistics"] is not None,
    )

    print("\n===== DEBUG STATISTICS =====")
    print(json.dumps(result["statistics"], indent=4))



if __name__ == "__main__":

    main()
