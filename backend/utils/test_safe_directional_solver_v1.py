
"""
Safe Directional Solver Tests
=============================

Tests structured error handling, status
classification and safe execution.
"""

from copy import deepcopy
from unittest.mock import patch
import json

from utils.spatial_constraint_solver_v1 import (
    safely_solve_directional_geometry,
    classify_directional_execution,
    create_safe_directional_response,
    build_directional_geometry_model,
)

from utils.test_directional_model_builder_v1 import (
    make_spec,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
    get_case,
)


MODULE = "utils.spatial_constraint_solver_v1"


# ============================================================
# 1. TEST HELPERS
# ============================================================

def solve(spec=None):

    if spec is None:

        spec = make_spec()

    return safely_solve_directional_geometry(
        spec,
        config=TEST_CONFIG,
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
        "\n===== SAFE DIRECTIONAL SOLVER TESTS ====="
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
    # SUCCESSFUL SAFE EXECUTION
    # ========================================================

    execution = solve()

    result = execution["result"]

    check(
        "Successful safe execution",
        result["success"],
    )

    check(
        "Success application status",
        result["application_status"] == "SUCCESS",
    )

    check(
        "Valid CP-SAT status",
        result["solver_status"]
        in ("OPTIMAL", "FEASIBLE"),
    )

    check(
        "Geometry independently verified",
        result["geometry_verified"],
    )

    check(
        "Complete execution structure",
        set(execution) == {
            "context",
            "solver",
            "result",
        },
    )

    check(
        "Successful context retained",
        execution["context"] is not None,
    )

    check(
        "Successful solver retained",
        execution["solver"] is not None,
    )

    check(
        "No exception on success",
        result["error"] is None,
    )

    check(
        "Execution result preserved",
        result["execution_result"]["success"],
    )

    check(
        "Complete hard relationship verification",
        result["all_hard_relationships_verified"],
    )


    # ========================================================
    # CONTRADICTORY SPECIFICATION
    # ========================================================

    contradictory = make_spec([
        {
            "type": "left_of",
            "source": "kitchen_1",
            "target": "living_1",
            "priority": "hard",
        },
        {
            "type": "left_of",
            "source": "living_1",
            "target": "kitchen_1",
            "priority": "hard",
        },
    ])

    rejected_execution = solve(
        contradictory
    )

    rejected = rejected_execution["result"]

    check(
        "Contradictory specification rejected",
        not rejected["success"],
    )

    check(
        "Construction rejection status",
        rejected["application_status"]
        == "MODEL_BUILD_REJECTED",
    )

    check(
        "Construction failure phase",
        rejected["phase"]
        == "model_construction",
    )

    check(
        "Construction error details available",
        rejected["error"]["type"]
        == "ValueError",
    )

    check(
        "Rejected model has no context",
        rejected_execution["context"] is None,
    )

    check(
        "Rejected model has no solver",
        rejected_execution["solver"] is None,
    )

    check(
        "Rejected model has no CP-SAT status",
        rejected["solver_status"] is None,
    )

    check(
        "Unknown deferred counts not reported as zero",
        rejected["deferred_requirements"][
            "attachments"
        ] is None,
    )


    # ========================================================
    # ACTUAL INFEASIBLE CP-SAT MODEL
    # ========================================================

    infeasible_context = (
        build_directional_geometry_model(
            make_spec(),
            config=TEST_CONFIG,
        )
    )

    variables = infeasible_context[
        "room_variables"
    ]

    infeasible_context["model"].add(
        variables["kitchen_1"]["x"]
        >= variables["living_1"]["x_end"]
    )

    with patch(
        MODULE + ".build_directional_geometry_model",
        return_value=infeasible_context,
    ):

        infeasible_execution = solve()

    infeasible = infeasible_execution["result"]

    check(
        "Actual infeasible model detected",
        infeasible["application_status"]
        == "INFEASIBLE",
    )

    check(
        "Infeasible execution unsuccessful",
        not infeasible["success"],
    )

    check(
        "No infeasible solution available",
        not infeasible["solution_available"],
    )

    check(
        "Infeasible geometry not verified",
        not infeasible["geometry_verified"],
    )

    check(
        "Infeasibility proof preserved",
        infeasible["execution_result"][
            "infeasibility_proven"
        ],
    )


    # ========================================================
    # INVALID CONSTRAINT COVERAGE
    # ========================================================

    invalid_context = (
        build_directional_geometry_model(
            make_spec(),
            config=TEST_CONFIG,
        )
    )

    entry = next(
        entry
        for entry in invalid_context[
            "constraint_registry"
        ]
        if entry["category"]
        == "horizontal_relationship"
    )

    invalid_context[
        "constraint_registry"
    ].remove(entry)

    with patch(
        MODULE + ".build_directional_geometry_model",
        return_value=invalid_context,
    ):

        invalid_execution = solve()

    invalid = invalid_execution["result"]

    check(
        "Invalid coverage classified correctly",
        invalid["application_status"]
        == "MODEL_INVALID",
    )

    check(
        "Invalid model unsuccessful",
        not invalid["success"],
    )

    check(
        "Invalid model not executed",
        invalid_execution["solver"] is None,
    )


    # ========================================================
    # SIMULATED CONSTRUCTION EXCEPTION
    # ========================================================

    with patch(
        MODULE + ".build_directional_geometry_model",
        side_effect=RuntimeError(
            "Simulated construction failure"
        ),
    ):

        internal = solve()["result"]

    check(
        "Unexpected construction error captured",
        internal["application_status"]
        == "INTERNAL_ERROR",
    )

    check(
        "Internal error type preserved",
        internal["error"]["type"]
        == "RuntimeError",
    )

    check(
        "Internal error message preserved",
        "Simulated construction failure"
        in internal["error"]["detail"],
    )


    # ========================================================
    # SIMULATED EXECUTION EXCEPTION
    # ========================================================

    with patch(
        MODULE + ".execute_directional_solver",
        side_effect=RuntimeError(
            "Simulated execution failure"
        ),
    ):

        failed_execution = solve()

    failed = failed_execution["result"]

    check(
        "Unexpected execution error captured",
        failed["application_status"]
        == "EXECUTION_ERROR",
    )

    check(
        "Execution failure phase",
        failed["phase"] == "solver_execution",
    )

    check(
        "Constructed context preserved on error",
        failed_execution["context"] is not None,
    )

    check(
        "Execution error details preserved",
        failed["error"]["type"] == "RuntimeError",
    )


    # ========================================================
    # SIMULATED UNKNOWN STATUS
    # ========================================================

    unknown_result = {
        "solver_status": "UNKNOWN",
        "success": False,
        "solution_available": False,
        "geometry_verified": False,
        "infeasibility_proven": False,
        "message": "Feasibility undetermined.",
    }

    with patch(
        MODULE + ".execute_directional_solver",
        return_value={
            "solver": None,
            "result": unknown_result,
        },
    ):

        unknown = solve()["result"]

    check(
        "Unknown status classified correctly",
        unknown["application_status"]
        == "UNKNOWN",
    )

    check(
        "Unknown status not marked successful",
        not unknown["success"],
    )

    check(
        "Unknown is not proven infeasible",
        not unknown["execution_result"][
            "infeasibility_proven"
        ],
    )


    # ========================================================
    # SIMULATED VERIFICATION FAILURE
    # ========================================================

    verification_failure = deepcopy(
        result["execution_result"]
    )

    verification_failure["success"] = False

    verification_failure[
        "geometry_verified"
    ] = False

    verification_failure[
        "directional_verified"
    ] = False

    verification_failure["message"] = (
        "Independent verification failed."
    )

    with patch(
        MODULE + ".execute_directional_solver",
        return_value={
            "solver": None,
            "result": verification_failure,
        },
    ):

        verification_failed = solve()["result"]

    check(
        "Verification failure classified correctly",
        verification_failed["application_status"]
        == "VERIFICATION_FAILED",
    )

    check(
        "Failed verification prevents success",
        not verification_failed["success"],
    )

    check(
        "Solution availability preserved",
        verification_failed["solution_available"],
    )

    check(
        "Failed geometry not certified",
        not verification_failed["geometry_verified"],
    )


    # ========================================================
    # DEFERRED HARD REQUIREMENTS
    # ========================================================

    deferred_spec = make_spec()

    deferred_spec["relationships"].append({
        "type": "adjacent_to",
        "source": "kitchen_1",
        "target": "dining_1",
        "priority": "hard",
    })

    deferred = solve(
        deferred_spec
    )["result"]

    check(
        "Deferred requirements preserve stage success",
        deferred["success"],
    )

    check(
        "Deferred hard relationship counted",
        deferred["deferred_requirements"][
            "hard_relationships"
        ] == 1,
    )

    check(
        "Incomplete hard verification reported",
        not deferred[
            "all_hard_relationships_verified"
        ],
    )


    # ========================================================
    # DEFERRED ATTACHMENTS
    # ========================================================

    attached = solve(
        deepcopy(
            get_case("Multiple attached bathrooms")
        )
    )["result"]

    check(
        "Attachment configuration safely executed",
        attached["success"],
    )

    check(
        "Deferred attachments counted",
        attached["deferred_requirements"][
            "attachments"
        ] > 0,
    )

    check(
        "Attachments prevent full certification",
        not attached[
            "all_mandatory_requirements_verified"
        ],
    )


    # ========================================================
    # SOFT REQUIREMENT DEFERRAL
    # ========================================================

    soft_spec = make_spec()

    soft_spec["relationships"].append({
        "type": "right_of",
        "source": "kitchen_1",
        "target": "living_1",
        "priority": "soft",
        "weight": 7,
    })

    soft = solve(soft_spec)["result"]

    check(
        "Soft requirements preserve success",
        soft["success"],
    )

    check(
        "Soft optimization pending",
        soft["soft_optimization_pending"],
    )

    check(
        "Deferred soft requirement counted",
        soft["deferred_requirements"][
            "soft_directional"
        ] == 1,
    )


    # ========================================================
    # CLASSIFICATION VALIDATION
    # ========================================================

    check(
        "Unexpected solver status classified safely",
        classify_directional_execution({
            "solver_status": "UNEXPECTED",
        }) == "INTERNAL_ERROR",
    )

    expect_value_error(
        classify_directional_execution,
        None,
    )

    check(
        "Malformed execution result rejected",
        True,
    )

    expect_value_error(
        create_safe_directional_response,
        "INVALID_STATUS",
        "test",
        "Invalid status test.",
    )

    check(
        "Unsupported application status rejected",
        True,
    )


    # ========================================================
    # INPUT PRESERVATION
    # ========================================================

    specification = make_spec()

    original = deepcopy(specification)

    solve(specification)

    check(
        "Raw specification preserved",
        specification == original,
    )


    # ========================================================
    # SERIALIZATION
    # ========================================================

    responses = [
        result,
        rejected,
        infeasible,
        invalid,
        internal,
        failed,
        unknown,
        verification_failed,
        deferred,
        attached,
        soft,
    ]

    check(
        "All structured responses JSON serializable",
        json.loads(
            json.dumps(responses)
        ) == responses,
    )


    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print(
        "\n===== SAFE EXECUTION STATUS SUMMARY ====="
    )

    status_summary = {
        "valid_model": result["application_status"],

        "contradictory_specification":
            rejected["application_status"],

        "infeasible_model":
            infeasible["application_status"],

        "invalid_model":
            invalid["application_status"],

        "construction_exception":
            internal["application_status"],

        "execution_exception":
            failed["application_status"],

        "unknown_status":
            unknown["application_status"],

        "verification_failure":
            verification_failed["application_status"],
    }

    print(
        json.dumps(
            status_summary,
            indent=4,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "Application statuses covered:",
        len(set(status_summary.values())),
    )

    print(
        "\nAll safe directional solver tests passed!"
    )


if __name__ == "__main__":

    main()
