
"""
Connectivity Solver Execution Tests
===================================

Stage 4 - Milestone 6 - Step 6.9.3
"""

import json

from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_directional_geometry_model,
    build_connectivity_geometry_model,
    interpret_connectivity_solver_status,
    execute_connectivity_solver,
    solve_connectivity_geometry,
    verify_connectivity_execution_solution,
    CONNECTIVITY_REGISTRY_CATEGORIES,
)

from utils.test_connectivity_model_builder_v1 import (
    create_raw_spec,
    LIVING,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
)

from utils.test_reified_contact_constraints_v1 import (
    raises_value_error,
)


def main():

    print(
        "\n===== CONNECTIVITY SOLVER EXECUTION TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. SOLVER STATUS INTERPRETATION
    # ========================================================

    print("\n--- Solver status interpretation ---")

    optimal = interpret_connectivity_solver_status(
        "OPTIMAL"
    )

    check(
        "Optimal solution available",
        optimal["solution_available"],
    )

    check(
        "Optimality proven",
        optimal["optimality_proven"],
    )

    check(
        "Optimal solution requires verification",
        optimal["verification_required"],
    )

    feasible = interpret_connectivity_solver_status(
        "FEASIBLE"
    )

    check(
        "Feasible solution available",
        feasible["solution_available"],
    )

    check(
        "Feasibility proven",
        feasible["feasibility_proven"],
    )

    check(
        "Feasible status does not prove optimality",
        not feasible["optimality_proven"],
    )

    infeasible = interpret_connectivity_solver_status(
        "INFEASIBLE"
    )

    check(
        "Infeasibility proven",
        infeasible["infeasibility_proven"],
    )

    check(
        "Infeasible solution unavailable",
        not infeasible["solution_available"],
    )

    check(
        "Infeasible geometry verification not required",
        not infeasible["verification_required"],
    )

    unknown = interpret_connectivity_solver_status(
        "UNKNOWN"
    )

    check(
        "Unknown feasibility undetermined",
        unknown["feasibility_undetermined"],
    )

    check(
        "Unknown does not prove infeasibility",
        not unknown["infeasibility_proven"],
    )

    check(
        "Unknown solution unavailable",
        not unknown["solution_available"],
    )

    invalid = interpret_connectivity_solver_status(
        "MODEL_INVALID"
    )

    check(
        "Invalid model correctly identified",
        invalid["model_invalid"],
    )

    check(
        "Invalid model solution unavailable",
        not invalid["solution_available"],
    )

    check(
        "Unsupported status rejected",
        raises_value_error(
            lambda:
                interpret_connectivity_solver_status(
                    "INVALID_STATUS"
                )
        ),
    )

    # ========================================================
    # 2. COMPLETE MODEL PREPARATION
    # ========================================================

    print("\n--- Complete model preparation ---")

    raw_spec = create_raw_spec()

    original_spec = deepcopy(raw_spec)

    context = build_connectivity_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    original_inputs = deepcopy(
        context["prepared_inputs"]
    )

    original_registry = deepcopy(
        context["constraint_registry"]
    )

    original_variables = len(
        context["model"].proto.variables
    )

    original_constraints = len(
        context["model"].proto.constraints
    )

    check(
        "Connectivity model initialized",
        context["connectivity_model"]["initialized"],
    )

    check(
        "Model initially unsolved",
        not context["connectivity_model"][
            "solver_executed"
        ],
    )

    # ========================================================
    # 3. ACTUAL CONNECTIVITY SOLVER EXECUTION
    # ========================================================

    print("\n--- Actual connectivity solver execution ---")

    execution = execute_connectivity_solver(
        context
    )

    solver = execution["solver"]

    result = execution["result"]

    check(
        "Execution successful",
        result["success"],
    )

    check(
        "Solver object returned",
        solver is not None,
    )

    check(
        "Solver executed",
        result["solver_executed"],
    )

    check(
        "Feasible solver status",
        result["solver_status"] in {
            "OPTIMAL",
            "FEASIBLE",
        },
    )

    check(
        "Solution available",
        result["solution_available"],
    )

    check(
        "Feasibility proven",
        result["feasibility_proven"],
    )

    check(
        "Infeasibility not falsely claimed",
        not result["infeasibility_proven"],
    )

    check(
        "Six rooms reported",
        result["total_rooms"] == 6,
    )

    # ========================================================
    # 4. AUTOMATIC INDEPENDENT VERIFICATION
    # ========================================================

    print("\n--- Automatic independent verification ---")

    verification = result["verification"]

    check(
        "Verification automatically performed",
        result["verification_performed"],
    )

    check(
        "Geometry independently verified",
        result["geometry_verified"],
    )

    check(
        "Implemented mandatory requirements verified",
        result[
            "implemented_mandatory_requirements_verified"
        ],
    )

    check(
        "Fundamental geometry verified",
        verification["fundamental_verified"],
    )

    check(
        "Directional geometry verified",
        verification["directional_verified"],
    )

    check(
        "Mandatory connectivity verified",
        verification["mandatory_connectivity_verified"],
    )

    check(
        "Constraint coverage verified",
        verification["constraint_coverage_verified"],
    )

    check(
        "Soft connectivity evaluated",
        verification["soft_connectivity_evaluated"],
    )

    check(
        "Full mandatory connectivity satisfaction",
        verification[
            "mandatory_connectivity_satisfaction"
        ] == 100.0,
    )

    check(
        "Five unique mandatory contacts verified",
        verification[
            "verified_unique_mandatory_contacts"
        ] == 5,
    )

    check(
        "Four semantic door requirements pending",
        verification["door_requirements_pending"] == 4,
    )

    # ========================================================
    # 5. MODEL AND EXECUTION STATISTICS
    # ========================================================

    print("\n--- Model and execution statistics ---")

    model_statistics = result["model_statistics"]

    execution_statistics = result[
        "execution_statistics"
    ]

    check(
        "Eighty-eight mathematical variables",
        model_statistics["variables"][
            "actual_cp_sat_variables"
        ] == 88,
    )

    check(
        "Two hundred and fifteen constraints",
        model_statistics["constraints"][
            "actual_cp_sat_constraints"
        ] == 215,
    )

    check(
        "Pre-execution statistics remain unsolved snapshot",
        not model_statistics["solver_executed"],
    )

    check(
        "Wall time available",
        execution_statistics["wall_time_seconds"] >= 0,
    )

    check(
        "Conflict count available",
        execution_statistics["num_conflicts"] >= 0,
    )

    check(
        "Branch count available",
        execution_statistics["num_branches"] >= 0,
    )

    check(
        "Boolean count available",
        execution_statistics["num_booleans"] >= 0,
    )

    # ========================================================
    # 6. EXECUTION METADATA
    # ========================================================

    print("\n--- Execution metadata ---")

    metadata = context["connectivity_model"]

    execution_metadata = context[
        "connectivity_execution"
    ]

    check(
        "Model marked as executed",
        metadata["solver_executed"],
    )

    check(
        "Model geometry marked as verified",
        metadata["geometry_verified"],
    )

    check(
        "Execution metadata successful",
        execution_metadata["success"],
    )

    check(
        "Execution status preserved",
        execution_metadata["solver_status"]
        == result["solver_status"],
    )

    check(
        "Execution metadata records verification",
        execution_metadata["verification_performed"],
    )

    # ========================================================
    # 7. SINGLE FUNCTION SOLVING
    # ========================================================

    print("\n--- Single function solving ---")

    complete = solve_connectivity_geometry(
        raw_spec,
        config=TEST_CONFIG,
    )

    check(
        "Complete context returned",
        "context" in complete,
    )

    check(
        "Complete solver returned",
        "solver" in complete,
    )

    check(
        "Complete result returned",
        "result" in complete,
    )

    check(
        "Single function solving successful",
        complete["result"]["success"],
    )

    check(
        "Single function geometry verified",
        complete["result"]["geometry_verified"],
    )

    # ========================================================
    # 8. PROVEN INFEASIBILITY
    # ========================================================

    print("\n--- Proven infeasibility ---")

    infeasible_context = (
        build_connectivity_geometry_model(
            raw_spec,
            config=TEST_CONFIG,
        )
    )

    model = infeasible_context["model"]

    living_x = infeasible_context[
        "room_variables"
    ][LIVING]["x"]

    # Controlled mathematical contradiction.

    model.add(living_x == 0)

    model.add(living_x == 1)

    failed_execution = execute_connectivity_solver(
        infeasible_context
    )

    failed = failed_execution["result"]

    check(
        "Infeasible execution unsuccessful",
        not failed["success"],
    )

    check(
        "Infeasible solver status",
        failed["solver_status"] == "INFEASIBLE",
    )

    check(
        "Infeasibility proven",
        failed["infeasibility_proven"],
    )

    check(
        "No solution available",
        not failed["solution_available"],
    )

    check(
        "Geometry verification skipped",
        not failed["verification_performed"],
    )

    check(
        "No verification report created",
        failed["verification"] is None,
    )

    check(
        "Geometry not falsely verified",
        not failed["geometry_verified"],
    )

    check(
        "Solver execution still recorded",
        failed["solver_executed"],
    )

    check(
        "Direct verification rejects infeasible solution",
        raises_value_error(
            lambda:
                verify_connectivity_execution_solution(
                    infeasible_context,
                    failed_execution["solver"],
                )
        ),
    )

    # ========================================================
    # 9. INVALID MODEL READINESS
    # ========================================================

    print("\n--- Invalid model readiness ---")

    directional = build_directional_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    check(
        "Directional-only execution rejected",
        raises_value_error(
            lambda:
                execute_connectivity_solver(
                    directional
                )
        ),
    )

    damaged = build_connectivity_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    record = next(
        item
        for item in damaged["constraint_registry"]
        if item.get("category")
        in CONNECTIVITY_REGISTRY_CATEGORIES
    )

    damaged["constraint_registry"].remove(record)

    check(
        "Damaged coverage rejected before solving",
        raises_value_error(
            lambda:
                execute_connectivity_solver(
                    damaged
                )
        ),
    )

    check(
        "Damaged model remains unsolved",
        not damaged["connectivity_model"][
            "solver_executed"
        ],
    )

    # ========================================================
    # 10. EMPTY CONNECTIVITY CONFIGURATION
    # ========================================================

    print("\n--- Empty connectivity configuration ---")

    empty = solve_connectivity_geometry(
        create_raw_spec(
            include_requirements=False
        ),
        config=TEST_CONFIG,
    )

    empty_result = empty["result"]

    check(
        "Empty connectivity solving successful",
        empty_result["success"],
    )

    check(
        "Empty geometry verified",
        empty_result["geometry_verified"],
    )

    check(
        "Zero mandatory contacts",
        empty_result["verification"][
            "unique_mandatory_contacts"
        ] == 0,
    )

    check(
        "Zero pending semantic doors",
        empty_result["verification"][
            "door_requirements_pending"
        ] == 0,
    )

    # ========================================================
    # 11. HONEST IMPLEMENTATION STATUS
    # ========================================================

    print("\n--- Honest implementation status ---")

    check(
        "Actual doors not falsely verified",
        not result["doors_verified"],
    )

    check(
        "Circulation not falsely verified",
        not result["circulation_verified"],
    )

    check(
        "Soft optimization remains unimplemented",
        not result["soft_optimization_implemented"],
    )

    check(
        "Complete architectural verification not claimed",
        not result[
            "all_mandatory_requirements_verified"
        ],
    )

    # ========================================================
    # 12. INPUT AND MODEL PRESERVATION
    # ========================================================

    print("\n--- Input and model preservation ---")

    check(
        "Original raw specification unchanged",
        raw_spec == original_spec,
    )

    check(
        "Original prepared inputs unchanged",
        context["prepared_inputs"] == original_inputs,
    )

    check(
        "Original constraint registry unchanged",
        context["constraint_registry"]
        == original_registry,
    )

    check(
        "No additional mathematical variables",
        len(context["model"].proto.variables)
        == original_variables,
    )

    check(
        "No additional mathematical constraints",
        len(context["model"].proto.constraints)
        == original_constraints,
    )

    check(
        "Successful result JSON serializable",
        json.loads(json.dumps(result)) == result,
    )

    check(
        "Infeasible result JSON serializable",
        json.loads(json.dumps(failed)) == failed,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    summary = {
        "success": result["success"],

        "solver_status": result["solver_status"],

        "solution_available":
            result["solution_available"],

        "feasibility_proven":
            result["feasibility_proven"],

        "verification_performed":
            result["verification_performed"],

        "geometry_verified":
            result["geometry_verified"],

        "implemented_mandatory_requirements_verified":
            result[
                "implemented_mandatory_requirements_verified"
            ],

        "mandatory_connectivity_satisfaction":
            verification[
                "mandatory_connectivity_satisfaction"
            ],

        "soft_connectivity_satisfaction":
            verification[
                "weighted_soft_connectivity_satisfaction"
            ],

        "unique_mandatory_contacts":
            verification[
                "unique_mandatory_contacts"
            ],

        "door_requirements_pending":
            verification["door_requirements_pending"],

        "infeasible_solution_correctly_rejected":
            failed["infeasibility_proven"],

        "execution_statistics":
            execution_statistics,

        "doors_verified": False,

        "circulation_verified": False,

        "tests_passed": passed,
    }

    print(
        "\n===== CONNECTIVITY SOLVER EXECUTION SUMMARY ====="
    )

    print(json.dumps(summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll connectivity solver execution tests passed!"
    )


if __name__ == "__main__":

    main()
