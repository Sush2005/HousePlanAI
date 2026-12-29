
from copy import deepcopy
from unittest.mock import patch
import json

from utils.spatial_constraint_solver_v1 import (
    safely_solve_fundamental_geometry,
    classify_fundamental_execution,
    create_safe_solver_response,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
    INVALID_CASES,
)


MODULE = "utils.spatial_constraint_solver_v1"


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


def expect_value_error(function):

    try:

        function()

    except ValueError:

        return

    raise AssertionError(
        "Expected ValueError was not raised."
    )


def make_simulated_execution(
    original_result,
    status,
    solution_available=False,
    verification_performed=False,
):

    result = deepcopy(original_result)

    result["success"] = False

    result["solver_status"] = status

    result["solution_available"] = (
        solution_available
    )

    result["verification_performed"] = (
        verification_performed
    )

    result["geometry_verified"] = False

    result["optimality_proven"] = (
        status == "OPTIMAL"
    )

    result["infeasibility_proven"] = (
        status == "INFEASIBLE"
    )

    if verification_performed:

        result["verification"]["success"] = False

        result["verification"][
            "geometry_valid"
        ] = False

    else:

        result["verification"] = None

    result["message"] = (
        f"Simulated {status} outcome."
    )

    return {
        "solver": None,
        "result": result,
    }


# ==========================================
# Main test runner
# ==========================================

def main():

    print(
        "\n===== SAFE SOLVER EXECUTION TESTS ====="
    )

    raw_spec = get_case("Multiple gardens")


    # Test 1: Successful safe execution

    execution = safely_solve_fundamental_geometry(
        raw_spec
    )

    result = execution["result"]

    assert result["success"]

    assert result["application_status"] == "SUCCESS"

    print("Test 1: Successful execution - PASS")


    # Test 2: Successful response metadata

    assert result["version"] == "1.0"

    assert result["phase"] == "completed"

    assert result["error"] is None

    assert result["solver_status"] in (
        "OPTIMAL",
        "FEASIBLE",
    )

    print("Test 2: Response metadata - PASS")


    # Test 3: Execution report preservation

    original_result = result["execution_result"]

    assert original_result["success"]

    assert original_result["geometry_verified"]

    assert original_result["verification"][
        "violation_count"
    ] == 0

    print("Test 3: Execution preservation - PASS")


    # Test 4: Context and solver preservation

    assert execution["context"] is not None

    assert execution["solver"] is not None

    print("Test 4: Solver preservation - PASS")


    # Test 5: Invalid architectural specifications

    for name, invalid_spec in INVALID_CASES:

        rejected = safely_solve_fundamental_geometry(
            deepcopy(invalid_spec)
        )

        response = rejected["result"]

        assert not response["success"], name

        assert response["application_status"] == (
            "MODEL_BUILD_REJECTED"
        ), response

        assert response["phase"] == (
            "model_construction"
        )

        assert response["solver_status"] is None

        assert response["error"] is not None

        assert rejected["context"] is None

        assert rejected["solver"] is None

    print("Test 5: Invalid specifications - PASS")


    # Test 6: Unexpected construction error

    with patch(
        f"{MODULE}.build_fundamental_geometry_model",
        side_effect=RuntimeError(
            "Simulated construction failure"
        ),
    ):

        failed = safely_solve_fundamental_geometry(
            raw_spec
        )

    response = failed["result"]

    assert not response["success"]

    assert response["application_status"] == (
        "INTERNAL_ERROR"
    )

    assert response["phase"] == "model_construction"

    assert response["solver_status"] is None

    assert response["error"]["type"] == (
        "RuntimeError"
    )

    print("Test 6: Construction error - PASS")


    # Test 7: Unexpected execution error

    with patch(
        f"{MODULE}.execute_fundamental_solver",
        side_effect=RuntimeError(
            "Simulated execution failure"
        ),
    ):

        failed = safely_solve_fundamental_geometry(
            raw_spec
        )

    response = failed["result"]

    assert not response["success"]

    assert response["application_status"] == (
        "EXECUTION_ERROR"
    )

    assert response["phase"] == "solver_execution"

    assert failed["context"] is not None

    assert failed["solver"] is None

    print("Test 7: Execution error - PASS")


    # Test 8: INFEASIBLE outcome

    simulated = make_simulated_execution(
        original_result,
        "INFEASIBLE",
    )

    with patch(
        f"{MODULE}.execute_fundamental_solver",
        return_value=simulated,
    ):

        failed = safely_solve_fundamental_geometry(
            raw_spec
        )

    response = failed["result"]

    assert not response["success"]

    assert response["application_status"] == (
        "INFEASIBLE"
    )

    assert response["solver_status"] == "INFEASIBLE"

    assert response["execution_result"][
        "infeasibility_proven"
    ]

    print("Test 8: INFEASIBLE outcome - PASS")


    # Test 9: UNKNOWN outcome

    simulated = make_simulated_execution(
        original_result,
        "UNKNOWN",
    )

    with patch(
        f"{MODULE}.execute_fundamental_solver",
        return_value=simulated,
    ):

        failed = safely_solve_fundamental_geometry(
            raw_spec
        )

    response = failed["result"]

    assert not response["success"]

    assert response["application_status"] == "UNKNOWN"

    assert not response["execution_result"][
        "infeasibility_proven"
    ]

    print("Test 9: UNKNOWN outcome - PASS")


    # Test 10: MODEL_INVALID outcome

    simulated = make_simulated_execution(
        original_result,
        "MODEL_INVALID",
    )

    with patch(
        f"{MODULE}.execute_fundamental_solver",
        return_value=simulated,
    ):

        failed = safely_solve_fundamental_geometry(
            raw_spec
        )

    response = failed["result"]

    assert not response["success"]

    assert response["application_status"] == (
        "MODEL_INVALID"
    )

    print("Test 10: MODEL_INVALID outcome - PASS")


    # Test 11: Verification failure

    simulated = make_simulated_execution(
        original_result,
        "OPTIMAL",
        solution_available=True,
        verification_performed=True,
    )

    with patch(
        f"{MODULE}.execute_fundamental_solver",
        return_value=simulated,
    ):

        failed = safely_solve_fundamental_geometry(
            raw_spec
        )

    response = failed["result"]

    assert not response["success"]

    assert response["application_status"] == (
        "VERIFICATION_FAILED"
    )

    assert response["phase"] == "verification"

    assert response["solver_status"] == "OPTIMAL"

    print("Test 11: Verification failure - PASS")


    # Test 12: Invalid application status

    expect_value_error(
        lambda: create_safe_solver_response(
            application_status="INVALID_STATUS",
            phase="test",
            message="Invalid status",
        )
    )

    print("Test 12: Invalid status rejection - PASS")


    # Test 13: Success without execution report

    expect_value_error(
        lambda: create_safe_solver_response(
            application_status="SUCCESS",
            phase="completed",
            message="Invalid success",
        )
    )

    print("Test 13: False success rejection - PASS")


    # Test 14: Report independence

    copied = create_safe_solver_response(
        application_status="SUCCESS",
        phase="completed",
        message="Verified",
        execution_result=original_result,
    )

    copied["execution_result"]["success"] = False

    assert original_result["success"]

    print("Test 14: Report independence - PASS")


    # Test 15: Input preservation

    original_spec = deepcopy(raw_spec)

    safely_solve_fundamental_geometry(raw_spec)

    assert raw_spec == original_spec

    print("Test 15: Input preservation - PASS")


    # Test 16: JSON serialization

    json.dumps(result)

    json.dumps(response)

    print("Test 16: JSON serialization - PASS")


    # Test 17: Custom solver configuration

    configured = safely_solve_fundamental_geometry(
        get_case("Standard 2BHK"),
        config={
            "timeout_seconds": 15.0,
            "num_search_workers": 1,
            "random_seed": 100,
            "log_search_progress": False,
        },
    )

    assert configured["result"]["success"]

    assert configured["context"]["config"][
        "num_search_workers"
    ] == 1

    print("Test 17: Custom configuration - PASS")


    # Test 18: Diverse safe execution

    print("\n--- Diverse safe execution ---")

    total_rooms = 0

    total_violations = 0

    for name, spec, validator in VALID_CASES:

        diverse = safely_solve_fundamental_geometry(
            deepcopy(spec)
        )

        safe_result = diverse["result"]

        assert safe_result["success"], safe_result

        assert safe_result["application_status"] == (
            "SUCCESS"
        )

        report = safe_result["execution_result"]

        total_rooms += report["total_rooms"]

        total_violations += report[
            "verification"
        ]["violation_count"]

        json.dumps(safe_result)

        print(
            f"  {name} | "
            f"{safe_result['application_status']} | "
            f"{safe_result['solver_status']} - PASS"
        )

    assert total_rooms == 75

    assert total_violations == 0

    print("Test 18: Diverse safe execution - PASS")


    # ==========================================
    # Final summary
    # ==========================================

    print("\n===== SAFE EXECUTION SUMMARY =====")

    print("Success:", result["success"])

    print(
        "Application status:",
        result["application_status"],
    )

    print("Phase:", result["phase"])

    print("Solver status:", result["solver_status"])

    print("Error:", result["error"])

    print(
        "Geometry verified:",
        original_result["geometry_verified"],
    )

    print("\n===== DIVERSE SUMMARY =====")

    print("Configurations:", len(VALID_CASES))

    print("Invalid specifications:", len(INVALID_CASES))

    print("Total rooms verified:", total_rooms)

    print("Total violations:", total_violations)

    print("\nAll safe solver execution tests passed!")


if __name__ == "__main__":

    main()
