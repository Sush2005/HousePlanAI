
"""
Safe Connectivity Execution Tests
=================================

Stage 4 - Milestone 6 - Step 6.9.5
"""

import json

from copy import deepcopy
from unittest.mock import patch

import utils.spatial_constraint_solver_v1 as spatial

from utils.spatial_constraint_solver_v1 import (
    safely_solve_connectivity_geometry,
    build_safe_connectivity_error_response,
    get_safe_connectivity_error_message,
    CONNECTIVITY_SAFE_RESULT_STATUSES,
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
        "\n===== SAFE CONNECTIVITY EXECUTION TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    raw_spec = create_raw_spec()

    original_spec = deepcopy(raw_spec)

    original_config = deepcopy(TEST_CONFIG)

    # ========================================================
    # 1. SUCCESSFUL SAFE EXECUTION
    # ========================================================

    print("\n--- Successful safe execution ---")

    success = safely_solve_connectivity_geometry(
        raw_spec,
        config=TEST_CONFIG,
    )

    check(
        "Safe execution successful",
        success["success"],
    )

    check(
        "Success status preserved",
        success["status"] == "SUCCESS",
    )

    check(
        "Solver executed",
        success["solver"]["executed"],
    )

    check(
        "Verified geometry available",
        success["geometry_available"],
    )

    check(
        "Six rooms exported",
        len(success["geometry"]["rooms"]) == 6,
    )

    check(
        "Five contacts exported",
        success["connectivity"]["exported_contacts"] == 5,
    )

    check(
        "Full mandatory satisfaction",
        success["verification"][
            "mandatory_connectivity_satisfaction"
        ] == 100.0,
    )

    check(
        "No error object on success",
        "error" not in success,
    )

    # ========================================================
    # 2. INVALID REQUESTS
    # ========================================================

    print("\n--- Invalid requests ---")

    for invalid_input in (
        None,
        [],
        "invalid",
        {},
    ):

        response = safely_solve_connectivity_geometry(
            invalid_input
        )

        check(
            f"Invalid input {invalid_input!r} rejected",
            response["status"] == "INVALID_REQUEST",
        )

        check(
            "Invalid request remains unsuccessful",
            not response["success"],
        )

        check(
            "Solver not executed",
            response["solver"]["executed"] is False,
        )

        check(
            "Invalid request exports no geometry",
            response["geometry"] is None,
        )

    invalid_config = (
        safely_solve_connectivity_geometry(
            raw_spec,
            config={"timeout_seconds": -1},
        )
    )

    check(
        "Invalid solver configuration rejected",
        invalid_config["status"] == "INVALID_REQUEST",
    )

    invalid_option = (
        safely_solve_connectivity_geometry(
            raw_spec,
            include_detailed_verification="yes",
        )
    )

    check(
        "Invalid verification option rejected",
        invalid_option["status"] == "INVALID_REQUEST",
    )

    invalid_debug = (
        safely_solve_connectivity_geometry(
            raw_spec,
            include_error_details="yes",
        )
    )

    check(
        "Invalid debug option rejected",
        invalid_debug["status"] == "INVALID_REQUEST",
    )

    check(
        "Invalid debug option exposes no details",
        "details" not in invalid_debug["error"],
    )

    # ========================================================
    # 3. ARCHITECTURAL MODEL REJECTION
    # ========================================================

    print("\n--- Architectural model rejection ---")

    invalid_spec = deepcopy(raw_spec)

    invalid_spec["plot"]["width"] = -10

    rejected = safely_solve_connectivity_geometry(
        invalid_spec,
        config=TEST_CONFIG,
    )

    check(
        "Invalid architectural specification rejected",
        rejected["status"] == "MODEL_BUILD_REJECTED",
    )

    check(
        "Model construction failure identified",
        rejected["error"]["failed_stage"]
        == "model_construction",
    )

    check(
        "Rejected model unsuccessful",
        not rejected["success"],
    )

    check(
        "Rejected model not executed",
        rejected["solver"]["executed"] is False,
    )

    check(
        "Infeasibility not falsely proven",
        rejected["solver"]["infeasibility_proven"]
        is not True,
    )

    check(
        "Rejected model exports no geometry",
        not rejected["geometry_available"],
    )

    # ========================================================
    # 4. ERROR DETAIL CONTROL
    # ========================================================

    print("\n--- Error detail control ---")

    check(
        "Internal details hidden by default",
        "details" not in rejected["error"],
    )

    check(
        "Details availability false",
        not rejected["error"]["details_available"],
    )

    debug_response = (
        safely_solve_connectivity_geometry(
            invalid_spec,
            config=TEST_CONFIG,
            include_error_details=True,
        )
    )

    check(
        "Debug details explicitly available",
        debug_response["error"]["details_available"],
    )

    check(
        "Exception type included",
        "exception_type" in debug_response["error"],
    )

    check(
        "Exception details included",
        bool(debug_response["error"]["details"]),
    )

    # ========================================================
    # 5. UNEXPECTED MODEL CONSTRUCTION ERROR
    # ========================================================

    print("\n--- Unexpected model construction error ---")

    with patch.object(
        spatial,
        "build_connectivity_geometry_model",
        side_effect=RuntimeError(
            "Simulated internal model error"
        ),
    ), patch.object(
        spatial.CONNECTIVITY_LOGGER,
        "exception",
    ) as logger:

        internal = safely_solve_connectivity_geometry(
            raw_spec,
            config=TEST_CONFIG,
        )

        check(
            "Internal failure logged",
            logger.called,
        )

    check(
        "Unexpected construction error handled",
        internal["status"] == "INTERNAL_ERROR",
    )

    check(
        "Construction stage preserved",
        internal["error"]["failed_stage"]
        == "model_construction",
    )

    check(
        "Internal exception text hidden",
        "Simulated internal model error"
        not in json.dumps(internal),
    )

    check(
        "Internal failure exports no geometry",
        internal["geometry"] is None,
    )

    # ========================================================
    # 6. SOLVER EXECUTION EXCEPTION
    # ========================================================

    print("\n--- Solver execution exception ---")

    with patch.object(
        spatial,
        "execute_connectivity_solver",
        side_effect=RuntimeError(
            "Simulated execution failure"
        ),
    ), patch.object(
        spatial.CONNECTIVITY_LOGGER,
        "exception",
    ) as logger:

        execution_error = (
            safely_solve_connectivity_geometry(
                raw_spec,
                config=TEST_CONFIG,
            )
        )

        check(
            "Execution exception logged",
            logger.called,
        )

    check(
        "Execution exception safely handled",
        execution_error["status"] == "EXECUTION_ERROR",
    )

    check(
        "Execution stage identified",
        execution_error["error"]["failed_stage"]
        == "solver_execution",
    )

    check(
        "Execution completion not falsely claimed",
        execution_error["solver"]["executed"] is None,
    )

    check(
        "Feasibility remains undetermined",
        execution_error["solver"]["feasibility_proven"]
        is None,
    )

    check(
        "Execution failure exports no contacts",
        execution_error["connectivity"]["contacts"] == [],
    )

    # ========================================================
    # 7. SERIALIZATION EXCEPTION
    # ========================================================

    print("\n--- Serialization exception ---")

    with patch.object(
        spatial,
        "build_connectivity_structured_result",
        side_effect=RuntimeError(
            "Simulated serialization failure"
        ),
    ), patch.object(
        spatial.CONNECTIVITY_LOGGER,
        "exception",
    ) as logger:

        serialization_error = (
            safely_solve_connectivity_geometry(
                raw_spec,
                config=TEST_CONFIG,
            )
        )

        check(
            "Serialization exception logged",
            logger.called,
        )

    check(
        "Serialization exception safely handled",
        serialization_error["status"]
        == "SERIALIZATION_ERROR",
    )

    check(
        "Serialization stage identified",
        serialization_error["error"]["failed_stage"]
        == "structured_result_generation",
    )

    check(
        "Completed solver execution preserved",
        serialization_error["solver"]["executed"],
    )

    check(
        "Available mathematical solution preserved",
        serialization_error["solver"]["solution_available"],
    )

    check(
        "Proven feasibility preserved",
        serialization_error["solver"]["feasibility_proven"],
    )

    check(
        "Verified mandatory requirements preserved",
        serialization_error["implementation_status"][
            "implemented_mandatory_requirements_verified"
        ],
    )

    check(
        "Failed serialization exports no geometry",
        serialization_error["geometry"] is None,
    )

    check(
        "Failed serialization exports no contacts",
        serialization_error["connectivity"]["contacts"] == [],
    )

    # ========================================================
    # 8. ACTUAL PROVEN INFEASIBILITY
    # ========================================================

    print("\n--- Actual proven infeasibility ---")

    original_builder = (
        spatial.build_connectivity_geometry_model
    )

    def build_infeasible_model(*args, **kwargs):

        context = original_builder(
            *args,
            **kwargs,
        )

        living_x = context["room_variables"][
            LIVING
        ]["x"]

        context["model"].add(living_x == 0)

        context["model"].add(living_x == 1)

        return context

    with patch.object(
        spatial,
        "build_connectivity_geometry_model",
        side_effect=build_infeasible_model,
    ):

        infeasible = safely_solve_connectivity_geometry(
            raw_spec,
            config=TEST_CONFIG,
        )

    check(
        "Actual infeasibility preserved",
        infeasible["status"] == "INFEASIBLE",
    )

    check(
        "Infeasibility mathematically proven",
        infeasible["solver"]["infeasibility_proven"],
    )

    check(
        "Infeasible solver executed",
        infeasible["solver"]["executed"],
    )

    check(
        "Infeasible result unsuccessful",
        not infeasible["success"],
    )

    check(
        "Infeasible result exports no geometry",
        infeasible["geometry"] is None,
    )

    check(
        "Infeasibility not treated as exception",
        "error" not in infeasible,
    )

    # ========================================================
    # 9. INDEPENDENT VERIFICATION FAILURE
    # ========================================================

    print("\n--- Independent verification failure ---")

    original_verifier = (
        spatial.verify_connectivity_execution_solution
    )

    def reject_verification(context, solver):

        report = original_verifier(
            context,
            solver,
        )

        report = deepcopy(report)

        report["success"] = False

        report["geometry_verified"] = False

        report[
            "mandatory_connectivity_verified"
        ] = False

        report[
            "implemented_mandatory_requirements_verified"
        ] = False

        report[
            "all_mandatory_requirements_verified"
        ] = False

        return report

    with patch.object(
        spatial,
        "verify_connectivity_execution_solution",
        side_effect=reject_verification,
    ):

        verification_failed = (
            safely_solve_connectivity_geometry(
                raw_spec,
                config=TEST_CONFIG,
            )
        )

    check(
        "Verification failure status preserved",
        verification_failed["status"]
        == "VERIFICATION_FAILED",
    )

    check(
        "Mathematical solution still available",
        verification_failed["solver"][
            "solution_available"
        ],
    )

    check(
        "Rejected geometry excluded",
        verification_failed["geometry"] is None,
    )

    check(
        "Rejected contacts excluded",
        verification_failed["connectivity"]["contacts"] == [],
    )

    check(
        "Verification failure not treated as exception",
        "error" not in verification_failed,
    )

    # ========================================================
    # 10. OPTIONAL DETAILED VERIFICATION
    # ========================================================

    print("\n--- Optional detailed verification ---")

    detailed = safely_solve_connectivity_geometry(
        raw_spec,
        config=TEST_CONFIG,
        include_detailed_verification=True,
    )

    check(
        "Detailed safe execution successful",
        detailed["success"],
    )

    check(
        "Detailed verification exported",
        "detailed_verification" in detailed,
    )

    check(
        "Default response remains compact",
        "detailed_verification" not in success,
    )

    # ========================================================
    # 11. EMPTY CONNECTIVITY CONFIGURATION
    # ========================================================

    print("\n--- Empty connectivity configuration ---")

    empty = safely_solve_connectivity_geometry(
        create_raw_spec(
            include_requirements=False
        ),
        config=TEST_CONFIG,
    )

    check(
        "Empty connectivity accepted",
        empty["success"],
    )

    check(
        "Empty connectivity geometry available",
        empty["geometry_available"],
    )

    check(
        "Zero mandatory contacts",
        empty["connectivity"]["exported_contacts"] == 0,
    )

    # ========================================================
    # 12. ERROR RESPONSE VALIDATION
    # ========================================================

    print("\n--- Error response validation ---")

    check(
        "Unsupported error status rejected",
        raises_value_error(
            lambda:
                get_safe_connectivity_error_message(
                    "UNSUPPORTED"
                )
        ),
    )

    check(
        "Invalid error response rejected",
        raises_value_error(
            lambda:
                build_safe_connectivity_error_response(
                    "SUCCESS",
                    "test",
                )
        ),
    )

    check(
        "Ten application statuses supported",
        len(CONNECTIVITY_SAFE_RESULT_STATUSES) == 10,
    )

    # ========================================================
    # 13. RESPONSE CONSISTENCY
    # ========================================================

    print("\n--- Response consistency ---")

    responses = [
        success,
        invalid_config,
        rejected,
        debug_response,
        internal,
        execution_error,
        serialization_error,
        infeasible,
        verification_failed,
        detailed,
        empty,
    ]

    for response in responses:

        status = response["status"]

        check(
            f"{status}: recognized application status",
            status in CONNECTIVITY_SAFE_RESULT_STATUSES,
        )

        check(
            f"{status}: JSON serializable",
            json.loads(
                json.dumps(response, allow_nan=False)
            ) == response,
        )

        check(
            f"{status}: doors not falsely verified",
            not response["implementation_status"][
                "doors_verified"
            ],
        )

        check(
            f"{status}: architectural plan not falsely complete",
            not response["implementation_status"][
                "architectural_plan_complete"
            ],
        )

        if not response["success"]:

            check(
                f"{status}: failed geometry unavailable",
                not response["geometry_available"],
            )

    # ========================================================
    # 14. INPUT PRESERVATION
    # ========================================================

    print("\n--- Input preservation ---")

    check(
        "Original architectural specification unchanged",
        raw_spec == original_spec,
    )

    check(
        "Original solver configuration unchanged",
        TEST_CONFIG == original_config,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    summary = {
        "success_status": success["status"],

        "invalid_request_status":
            invalid_config["status"],

        "model_rejection_status":
            rejected["status"],

        "internal_error_status":
            internal["status"],

        "execution_error_status":
            execution_error["status"],

        "serialization_error_status":
            serialization_error["status"],

        "infeasible_status":
            infeasible["status"],

        "verification_failure_status":
            verification_failed["status"],

        "internal_details_hidden_by_default": (
            "details" not in rejected["error"]
        ),

        "serialization_preserves_solver_facts":
            serialization_error["solver"][
                "feasibility_proven"
            ],

        "all_responses_json_serializable": True,

        "tests_passed": passed,
    }

    print(
        "\n===== SAFE CONNECTIVITY EXECUTION SUMMARY ====="
    )

    print(json.dumps(summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll safe connectivity execution tests passed!"
    )


if __name__ == "__main__":

    main()
