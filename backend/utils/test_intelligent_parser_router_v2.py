
import json
import subprocess

from copy import deepcopy
from unittest.mock import patch

from utils.intelligent_parser_router_v2 import (
    handle_intelligent_house_prompt_v2,
    execute_bounded_gemini_parser,
    create_online_result,
)

from utils.offline_house_parser_v2 import (
    handle_offline_house_prompt_v2,
)


PROMPT = (
    "Design a 2BHK house on a "
    "40 by 50 feet plot."
)


def run_tests():

    passed = 0
    failed = 0

    def check(name, actual, expected):

        nonlocal passed, failed

        if actual == expected:

            passed += 1

            print(f"[PASS] {name}")

        else:

            failed += 1

            print(f"[FAIL] {name}")
            print("  Expected:", expected)
            print("  Actual:", actual)

    print("=" * 65)
    print("INTELLIGENT PARSER ROUTER V2")
    print("=" * 65)

    # Prepare real local parser responses.
    # No Gemini calls are made.

    valid_result = (
        handle_offline_house_prompt_v2(PROMPT)
    )

    clarification_result = (
        handle_offline_house_prompt_v2(
            "Design a 2BHK house."
        )
    )

    unsupported_result = (
        handle_offline_house_prompt_v2(
            "Design a duplex house "
            "on a 40 by 50 feet plot."
        )
    )

    def simulate_online_success(result):

        def executor(prompt, timeout):

            return create_online_result(
                success=True,
                result=deepcopy(result),
                elapsed_seconds=0.1,
            )

        return executor

    def simulate_online_failure(reason):

        def executor(prompt, timeout):

            return create_online_result(
                success=False,
                failure_reason=reason,
                elapsed_seconds=0.1,
            )

        return executor

    def forbidden_parser(*args, **kwargs):

        raise AssertionError(
            "This parser must not be called."
        )

    # -----------------------------------------------------
    # 1. Successful Gemini response
    # -----------------------------------------------------

    result = handle_intelligent_house_prompt_v2(

        PROMPT,

        online_executor=simulate_online_success(
            valid_result
        ),

        offline_parser=forbidden_parser,
    )

    check(
        "Gemini selected",
        result["router"]["parser_used"],
        "gemini",
    )

    check(
        "No fallback on success",
        result["router"]["fallback_used"],
        False,
    )

    check(
        "Generation permitted",
        result["user_response"]["can_generate_plan"],
        True,
    )

    # -----------------------------------------------------
    # 2. Legitimate clarification
    # -----------------------------------------------------

    result = handle_intelligent_house_prompt_v2(

        "Design a 2BHK house.",

        online_executor=simulate_online_success(
            clarification_result
        ),

        offline_parser=forbidden_parser,
    )

    check(
        "Gemini clarification preserved",
        result["parser_response"]["status"],
        "clarification_required",
    )

    check(
        "No fallback on clarification",
        result["router"]["fallback_used"],
        False,
    )

    # -----------------------------------------------------
    # 3. Unsupported response
    # -----------------------------------------------------

    result = handle_intelligent_house_prompt_v2(

        "Design a duplex house.",

        online_executor=simulate_online_success(
            unsupported_result
        ),

        offline_parser=forbidden_parser,
    )

    check(
        "Unsupported response preserved",
        result["parser_response"]["status"],
        "unsupported",
    )

    check(
        "No fallback on unsupported response",
        result["router"]["fallback_used"],
        False,
    )

    # -----------------------------------------------------
    # 4. Simulated API failures
    # -----------------------------------------------------

    failure_reasons = [

        "rate_limit",

        "temporary_api_error",

        "network_error",

        "authentication_error",

        "model_unavailable",

        "online_timeout",

        "worker_process_failed",

        "invalid_worker_response",
    ]

    for reason in failure_reasons:

        result = handle_intelligent_house_prompt_v2(

            PROMPT,

            online_executor=(
                simulate_online_failure(reason)
            ),
        )

        check(
            reason + " selects offline parser",
            result["router"]["parser_used"],
            "offline",
        )

        check(
            reason + " activates fallback",
            result["router"]["fallback_used"],
            True,
        )

        check(
            reason + " produces valid specification",
            result["parser_response"]["status"],
            "success",
        )

        check(
            reason + " preserves fallback reason",
            result["router"]["fallback_reason"],
            reason,
        )

    # -----------------------------------------------------
    # 5. Forced offline mode
    # -----------------------------------------------------

    result = handle_intelligent_house_prompt_v2(

        PROMPT,

        force_offline=True,

        online_executor=forbidden_parser,
    )

    check(
        "Forced offline parser",
        result["router"]["parser_used"],
        "offline",
    )

    check(
        "Online parser not attempted",
        result["router"]["online_attempted"],
        False,
    )

    check(
        "Forced offline generation permitted",
        result["user_response"]["can_generate_plan"],
        True,
    )

    check(
        "Offline review requirement disclosed",
        result["router"][
            "requires_specification_review"
        ],
        True,
    )

    # -----------------------------------------------------
    # 6. Invalid Gemini result
    # -----------------------------------------------------

    result = handle_intelligent_house_prompt_v2(

        PROMPT,

        online_executor=simulate_online_success(
            {"invalid": True}
        ),
    )

    check(
        "Invalid Gemini response triggers fallback",
        result["router"]["parser_used"],
        "offline",
    )

    # -----------------------------------------------------
    # 7. Offline clarification
    # -----------------------------------------------------

    result = handle_intelligent_house_prompt_v2(

        "Design a 2BHK house.",

        online_executor=simulate_online_failure(
            "online_timeout"
        ),
    )

    check(
        "Offline clarification preserved",
        result["parser_response"]["status"],
        "clarification_required",
    )

    check(
        "Incomplete specification blocks generation",
        result["user_response"]["can_generate_plan"],
        False,
    )

    # -----------------------------------------------------
    # 8. Offline unsupported response
    # -----------------------------------------------------

    result = handle_intelligent_house_prompt_v2(

        "Design a duplex house "
        "on a 40 by 50 feet plot.",

        online_executor=simulate_online_failure(
            "network_error"
        ),
    )

    check(
        "Offline unsupported preserved",
        result["parser_response"]["status"],
        "unsupported",
    )

    check(
        "Unsupported request blocks generation",
        result["user_response"]["can_generate_plan"],
        False,
    )

    # -----------------------------------------------------
    # 9. Gemini parser error response
    # -----------------------------------------------------

    error_result = deepcopy(valid_result)

    error_result["parser_response"]["status"] = (
        "error"
    )

    error_result["parser_response"][
        "specification"
    ] = None

    error_result["prepared_inputs"] = None

    error_result["user_response"][
        "can_generate_plan"
    ] = False

    result = handle_intelligent_house_prompt_v2(

        PROMPT,

        online_executor=simulate_online_success(
            error_result
        ),
    )

    check(
        "Gemini error response triggers fallback",
        result["router"]["parser_used"],
        "offline",
    )

    check(
        "Gemini parser error recorded",
        result["router"]["fallback_reason"],
        "gemini_parser_error",
    )

    # -----------------------------------------------------
    # 10. Test subprocess timeout handling
    # -----------------------------------------------------

    with patch(
        "utils.intelligent_parser_router_v2.subprocess.run",

        side_effect=subprocess.TimeoutExpired(
            cmd="gemini_worker",
            timeout=0.5,
        ),
    ) as mocked_run:

        result = execute_bounded_gemini_parser(
            PROMPT,
            timeout_seconds=0.5,
        )

        check(
            "Subprocess timeout detected",
            result["failure_reason"],
            "online_timeout",
        )

        check(
            "Timeout passed to subprocess",
            mocked_run.call_args.kwargs["timeout"],
            0.5,
        )

    # -----------------------------------------------------
    # 11. Test worker JSON protocol
    # -----------------------------------------------------

    worker_output = json.dumps({

        "worker_success": True,

        "result": valid_result,
    })

    completed = subprocess.CompletedProcess(

        args=["gemini_worker"],

        returncode=0,

        stdout=worker_output,

        stderr="",
    )

    with patch(
        "utils.intelligent_parser_router_v2.subprocess.run",

        return_value=completed,
    ):

        result = execute_bounded_gemini_parser(
            PROMPT
        )

        check(
            "Worker JSON successfully decoded",
            result["success"],
            True,
        )

        check(
            "Worker specification preserved",
            result["result"]["parser_response"][
                "specification"
            ],
            valid_result["parser_response"][
                "specification"
            ],
        )

    # -----------------------------------------------------
    # 12. Display final router response
    # -----------------------------------------------------

    result = handle_intelligent_house_prompt_v2(

        PROMPT,

        online_executor=simulate_online_failure(
            "online_timeout"
        ),
    )

    print("\nROUTER METADATA")

    print(
        json.dumps(
            result["router"],
            indent=4,
        )
    )

    print("\n" + "=" * 65)
    print("FINAL TEST SUMMARY")
    print("=" * 65)

    print("Passed:", passed)
    print("Failed:", failed)
    print("Total:", passed + failed)

    if failed:

        raise AssertionError(
            f"{failed} router tests failed."
        )


if __name__ == "__main__":
    run_tests()
