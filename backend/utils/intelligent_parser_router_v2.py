
import json
import math
import subprocess
import sys
import time

from pathlib import Path

from utils.offline_house_parser_v2 import (
    handle_offline_house_prompt_v2,
)


# =========================================================
# 1. ROUTER CONFIGURATION
# =========================================================

ROUTER_VERSION = "2.0"

DEFAULT_ONLINE_TIMEOUT_SECONDS = 25.0

BACKEND_DIRECTORY = (
    Path(__file__).resolve().parents[1]
)

VALID_PARSER_STATUSES = {
    "success",
    "clarification_required",
    "unsupported",
    "error",
}

ACCEPTED_ONLINE_STATUSES = {
    "success",
    "clarification_required",
    "unsupported",
}


# =========================================================
# 2. VALIDATE ROUTER CONFIGURATION
# =========================================================

def validate_online_timeout(timeout_seconds):

    if isinstance(timeout_seconds, bool):

        raise ValueError(
            "Timeout must be a positive number."
        )

    timeout_seconds = float(timeout_seconds)

    if (
        not math.isfinite(timeout_seconds)
        or timeout_seconds <= 0
    ):

        raise ValueError(
            "Timeout must be finite and positive."
        )

    return timeout_seconds


# =========================================================
# 3. STANDARD ONLINE EXECUTION RESULT
# =========================================================

def create_online_result(
    success,
    result=None,
    failure_reason=None,
    elapsed_seconds=0.0,
):

    return {
        "success": success,
        "result": result,
        "failure_reason": failure_reason,
        "elapsed_seconds": elapsed_seconds,
    }


# =========================================================
# 4. EXECUTE GEMINI WITH A BOUNDED WAIT
# =========================================================

def execute_bounded_gemini_parser(
    prompt,
    timeout_seconds=DEFAULT_ONLINE_TIMEOUT_SECONDS,
):

    timeout_seconds = validate_online_timeout(
        timeout_seconds
    )

    start_time = time.perf_counter()

    request = json.dumps(
        {"prompt": prompt},
        ensure_ascii=True,
    )

    try:

        completed = subprocess.run(

            [
                sys.executable,
                "-m",
                "utils.gemini_parser_worker_v2",
            ],

            input=request,

            capture_output=True,

            text=True,

            encoding="utf-8",

            cwd=str(BACKEND_DIRECTORY),

            timeout=timeout_seconds,

            check=False,
        )

        elapsed = (
            time.perf_counter() - start_time
        )

        if completed.returncode != 0:

            return create_online_result(
                success=False,
                failure_reason="worker_process_failed",
                elapsed_seconds=elapsed,
            )

        try:

            worker_response = json.loads(
                completed.stdout.strip()
            )

        except json.JSONDecodeError:

            return create_online_result(
                success=False,
                failure_reason="invalid_worker_response",
                elapsed_seconds=elapsed,
            )

        if not isinstance(worker_response, dict):

            return create_online_result(
                success=False,
                failure_reason="invalid_worker_response",
                elapsed_seconds=elapsed,
            )

        if not worker_response.get("worker_success"):

            return create_online_result(
                success=False,
                failure_reason="gemini_worker_error",
                elapsed_seconds=elapsed,
            )

        return create_online_result(
            success=True,
            result=worker_response.get("result"),
            elapsed_seconds=elapsed,
        )

    except subprocess.TimeoutExpired:

        return create_online_result(

            success=False,

            failure_reason="online_timeout",

            elapsed_seconds=(
                time.perf_counter() - start_time
            ),
        )

    except OSError:

        return create_online_result(

            success=False,

            failure_reason="worker_launch_failed",

            elapsed_seconds=(
                time.perf_counter() - start_time
            ),
        )


# =========================================================
# 5. VALIDATE COMMON PARSER RESPONSE
# =========================================================

def validate_common_parser_result(result):

    if not isinstance(result, dict):

        return False

    parser_response = result.get(
        "parser_response"
    )

    user_response = result.get(
        "user_response"
    )

    if not isinstance(parser_response, dict):

        return False

    if not isinstance(user_response, dict):

        return False

    status = parser_response.get("status")

    if status not in VALID_PARSER_STATUSES:

        return False

    can_generate = user_response.get(
        "can_generate_plan"
    )

    if status == "success":

        return (
            isinstance(
                parser_response.get("specification"),
                dict,
            )

            and result.get(
                "prepared_inputs"
            ) is not None

            and can_generate is True
        )

    return can_generate is False


# =========================================================
# 6. ATTACH ROUTER METADATA
# =========================================================

def attach_router_metadata(
    result,
    parser_used,
    fallback_used,
    fallback_reason,
    online_attempted,
    online_elapsed_seconds,
    total_elapsed_seconds,
    timeout_seconds,
):

    output = dict(result)

    output["router"] = {

        "version": ROUTER_VERSION,

        "parser_used": parser_used,

        "fallback_used": fallback_used,

        "fallback_reason": fallback_reason,

        "online_attempted": online_attempted,

        "online_timeout_seconds": timeout_seconds,

        "online_elapsed_seconds": round(
            online_elapsed_seconds,
            3,
        ),

        "total_elapsed_seconds": round(
            total_elapsed_seconds,
            3,
        ),

        "requires_specification_review": (
            parser_used == "offline"
            and result["parser_response"]["status"]
            == "success"
        ),
    }

    return output


# =========================================================
# 7. INTELLIGENT PARSER ROUTER
# =========================================================

def handle_intelligent_house_prompt_v2(
    prompt,
    timeout_seconds=DEFAULT_ONLINE_TIMEOUT_SECONDS,
    force_offline=False,
    online_executor=None,
    offline_parser=None,
):

    start_time = time.perf_counter()

    timeout_seconds = validate_online_timeout(
        timeout_seconds
    )

    if online_executor is None:

        online_executor = (
            execute_bounded_gemini_parser
        )

    if offline_parser is None:

        offline_parser = (
            handle_offline_house_prompt_v2
        )

    online_attempted = False

    online_elapsed = 0.0

    fallback_reason = None

    # -----------------------------------------------------
    # Attempt Gemini first
    # -----------------------------------------------------

    if not force_offline:

        online_attempted = True

        online = online_executor(
            prompt,
            timeout_seconds,
        )

        online_elapsed = online.get(
            "elapsed_seconds",
            0.0,
        )

        if online.get("success"):

            result = online.get("result")

            if validate_common_parser_result(
                result
            ):

                status = result[
                    "parser_response"
                ]["status"]

                if status in ACCEPTED_ONLINE_STATUSES:

                    return attach_router_metadata(

                        result=result,

                        parser_used="gemini",

                        fallback_used=False,

                        fallback_reason=None,

                        online_attempted=True,

                        online_elapsed_seconds=(
                            online_elapsed
                        ),

                        total_elapsed_seconds=(
                            time.perf_counter()
                            - start_time
                        ),

                        timeout_seconds=timeout_seconds,
                    )

                fallback_reason = (
                    "gemini_parser_error"
                )

            else:

                fallback_reason = (
                    "invalid_gemini_result"
                )

        else:

            fallback_reason = online.get(
                "failure_reason",
                "gemini_unavailable",
            )

    else:

        fallback_reason = "forced_offline"

    # -----------------------------------------------------
    # Execute local parser
    # -----------------------------------------------------

    offline_result = offline_parser(prompt)

    if not validate_common_parser_result(
        offline_result
    ):

        raise RuntimeError(
            "Offline parser returned an invalid "
            "response structure."
        )

    return attach_router_metadata(

        result=offline_result,

        parser_used="offline",

        fallback_used=online_attempted,

        fallback_reason=fallback_reason,

        online_attempted=online_attempted,

        online_elapsed_seconds=online_elapsed,

        total_elapsed_seconds=(
            time.perf_counter() - start_time
        ),

        timeout_seconds=timeout_seconds,
    )
