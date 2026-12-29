
from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    build_fundamental_geometry_model,
    interpret_solver_status,
    get_solver_execution_statistics,
    create_fundamental_execution_result,
    execute_fundamental_solver,
    solve_fundamental_geometry,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


# ==========================================
# Test helpers
# ==========================================

def get_case(case_name):

    for name, raw_spec, validator in VALID_CASES:

        if name == case_name:

            return deepcopy(raw_spec)

    raise ValueError(
        f"Unknown case: {case_name}"
    )


def make_context(case_name="Multiple gardens"):

    return build_fundamental_geometry_model(
        get_case(case_name)
    )


def expect_value_error(function):

    try:

        function()

    except ValueError:

        return

    raise AssertionError(
        "Expected ValueError was not raised."
    )


def main():

    print(
        "\n===== FUNDAMENTAL SOLVER "
        "EXECUTION TESTS ====="
    )

    # Test 1: OPTIMAL interpretation

    info = interpret_solver_status("OPTIMAL")

    assert info["solution_available"]

    assert info["optimality_proven"]

    print("Test 1: OPTIMAL interpretation - PASS")


    # Test 2: FEASIBLE interpretation

    info = interpret_solver_status("FEASIBLE")

    assert info["solution_available"]

    assert not info["optimality_proven"]

    print("Test 2: FEASIBLE interpretation - PASS")


    # Test 3: INFEASIBLE interpretation

    info = interpret_solver_status("INFEASIBLE")

    assert not info["solution_available"]

    assert info["infeasibility_proven"]

    print("Test 3: INFEASIBLE interpretation - PASS")


    # Test 4: UNKNOWN interpretation

    info = interpret_solver_status("UNKNOWN")

    assert not info["solution_available"]

    assert not info["infeasibility_proven"]

    print("Test 4: UNKNOWN interpretation - PASS")


    # Test 5: MODEL_INVALID interpretation

    info = interpret_solver_status("MODEL_INVALID")

    assert not info["solution_available"]

    assert not info["infeasibility_proven"]

    print("Test 5: MODEL_INVALID interpretation - PASS")


    # Test 6: Unsupported status

    expect_value_error(
        lambda: interpret_solver_status(
            "INVALID_STATUS"
        )
    )

    print("Test 6: Unsupported status rejection - PASS")


    # Test 7: Successful execution

    context = make_context()

    execution = execute_fundamental_solver(
        context
    )

    result = execution["result"]

    assert result["success"]

    assert result["solution_available"]

    assert result["solver_status"] in (
        "OPTIMAL",
        "FEASIBLE",
    )

    print("Test 7: Successful execution - PASS")


    # Test 8: Automatic verification

    assert result["verification_performed"]

    assert result["geometry_verified"]

    assert result["verification"]["success"]

    assert result["verification"][
        "violation_count"
    ] == 0

    print("Test 8: Automatic verification - PASS")


    # Test 9: Execution statistics

    statistics = result["statistics"]

    assert statistics["wall_time_seconds"] >= 0

    assert statistics["num_conflicts"] >= 0

    assert statistics["num_branches"] >= 0

    assert statistics["num_booleans"] >= 0

    print("Test 9: Execution statistics - PASS")


    # Test 10: Solver object preservation

    solver = execution["solver"]

    assert solver is not None

    variables = context["room_variables"][
        "living_1"
    ]

    assert solver.value(
        variables["width"]
    ) > 0

    print("Test 10: Solver object preservation - PASS")


    # Test 11: Actual infeasible model

    infeasible_context = make_context()

    variables = infeasible_context[
        "room_variables"
    ]["living_1"]

    infeasible_context["model"].add(
        variables["x"] == -1
    )

    infeasible_execution = (
        execute_fundamental_solver(
            infeasible_context
        )
    )

    infeasible_result = (
        infeasible_execution["result"]
    )

    assert infeasible_result[
        "solver_status"
    ] == "INFEASIBLE"

    assert not infeasible_result["success"]

    assert infeasible_result[
        "infeasibility_proven"
    ]

    print("Test 11: Actual infeasible model - PASS")


    # Test 12: Verification skipped for infeasible model

    assert not infeasible_result[
        "verification_performed"
    ]

    assert infeasible_result["verification"] is None

    assert not infeasible_result[
        "solution_available"
    ]

    print("Test 12: Infeasible verification skipped - PASS")


    # Test 13: Actual invalid mathematical model

    invalid_context = make_context()

    invalid_context["model"].new_int_var(
        10,
        5,
        "invalid_domain_variable",
    )

    assert invalid_context["model"].validate()

    invalid_execution = (
        execute_fundamental_solver(
            invalid_context
        )
    )

    invalid_result = invalid_execution["result"]

    assert invalid_result[
        "solver_status"
    ] == "MODEL_INVALID"

    assert not invalid_result["success"]

    assert invalid_execution["solver"] is None

    assert not invalid_result[
        "verification_performed"
    ]

    print("Test 13: Invalid mathematical model - PASS")


    # Test 14: UNKNOWN result handling

    unknown_result = (
        create_fundamental_execution_result(
            context,
            "UNKNOWN",
        )
    )

    assert not unknown_result["success"]

    assert not unknown_result[
        "infeasibility_proven"
    ]

    assert unknown_result["verification"] is None

    print("Test 14: UNKNOWN result handling - PASS")


    # Test 15: FEASIBLE result handling

    feasible_result = (
        create_fundamental_execution_result(
            context,
            "FEASIBLE",
            verification=result["verification"],
        )
    )

    assert feasible_result["success"]

    assert not feasible_result[
        "optimality_proven"
    ]

    print("Test 15: FEASIBLE result handling - PASS")


    # Test 16: Verification failure handling

    failed_verification = deepcopy(
        result["verification"]
    )

    failed_verification["success"] = False

    failed_verification["geometry_valid"] = False

    failed_result = (
        create_fundamental_execution_result(
            context,
            "OPTIMAL",
            verification=failed_verification,
        )
    )

    assert failed_result[
        "solution_available"
    ]

    assert failed_result[
        "verification_performed"
    ]

    assert not failed_result["success"]

    assert not failed_result["geometry_verified"]

    print("Test 16: Verification failure handling - PASS")


    # Test 17: Invalid verification attachment

    expect_value_error(
        lambda:
            create_fundamental_execution_result(
                context,
                "INFEASIBLE",
                verification=result["verification"],
            )
    )

    print("Test 17: Invalid verification rejection - PASS")


    # Test 18: Incomplete model rejection

    incomplete_context = build_geometry_model(
        get_case("Standard 2BHK")
    )

    expect_value_error(
        lambda: execute_fundamental_solver(
            incomplete_context
        )
    )

    print("Test 18: Incomplete model rejection - PASS")


    # Test 19: Missing constraint coverage

    corrupted_context = make_context()

    corrupted_context["constraint_registry"] = [
        entry
        for entry in corrupted_context[
            "constraint_registry"
        ]
        if entry["category"] != "plot_boundary"
    ]

    expect_value_error(
        lambda: execute_fundamental_solver(
            corrupted_context
        )
    )

    print("Test 19: Missing coverage rejection - PASS")


    # Test 20: Unified build and solve

    unified_execution = (
        solve_fundamental_geometry(
            get_case("Standard 2BHK")
        )
    )

    assert unified_execution["result"]["success"]

    assert unified_execution["context"] is not None

    assert unified_execution["solver"] is not None

    print("Test 20: Unified build and solve - PASS")


    # Test 21: JSON serialization

    json.dumps(result)

    json.dumps(infeasible_result)

    json.dumps(invalid_result)

    json.dumps(unknown_result)

    print("Test 21: JSON serialization - PASS")


    # Test 22: Diverse solver execution

    print("\n--- Diverse solver execution ---")

    total_rooms = 0

    total_violations = 0

    total_wall_time = 0

    for name, raw_spec, validator in VALID_CASES:

        diverse_execution = (
            solve_fundamental_geometry(
                deepcopy(raw_spec)
            )
        )

        diverse_result = (
            diverse_execution["result"]
        )

        assert diverse_result["success"], name

        assert diverse_result[
            "verification_performed"
        ]

        assert diverse_result[
            "geometry_verified"
        ]

        total_rooms += diverse_result[
            "total_rooms"
        ]

        total_violations += diverse_result[
            "verification"
        ]["violation_count"]

        wall_time = diverse_result[
            "statistics"
        ]["wall_time_seconds"]

        total_wall_time += wall_time

        print(
            f"  {name} | "
            f"{diverse_result['solver_status']} | "
            f"{wall_time:.4f}s - PASS"
        )

    assert total_rooms == 75

    assert total_violations == 0

    print("Test 22: Diverse solver execution - PASS")


    # ==========================================
    # Final summary
    # ==========================================

    print(
        "\n===== FUNDAMENTAL EXECUTION SUMMARY ====="
    )

    for key in (
        "solver_status",
        "success",
        "solution_available",
        "optimality_proven",
        "infeasibility_proven",
        "verification_performed",
        "geometry_verified",
        "total_rooms",
    ):

        print(f"{key}: {result[key]}")

    print("\n===== SOLVER STATISTICS =====")

    for key, value in statistics.items():

        print(f"{key}: {value}")

    print("\n===== FAILURE HANDLING =====")

    print(
        "Infeasible model:",
        infeasible_result["solver_status"],
    )

    print(
        "Invalid model:",
        invalid_result["solver_status"],
    )

    print(
        "Unknown status:",
        unknown_result["solver_status"],
    )

    print("\n===== DIVERSE EXECUTION SUMMARY =====")

    print("Configurations:", len(VALID_CASES))

    print("Total rooms:", total_rooms)

    print("Total violations:", total_violations)

    print(
        "Total solver wall time:",
        f"{total_wall_time:.4f}s",
    )

    print(
        "Average solver wall time:",
        f"{total_wall_time / len(VALID_CASES):.4f}s",
    )

    print(
        "\nAll fundamental solver execution "
        "tests passed!"
    )


if __name__ == "__main__":

    main()
