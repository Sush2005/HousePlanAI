
from unittest.mock import Mock, patch, call

from google.genai.errors import APIError

from utils.gemini_reliability_v2 import (
    execute_request_with_fallback,
)


PRIMARY = "gemini-3.6-flash"

FALLBACK_1 = "gemini-3.5-flash"

FALLBACK_2 = "gemini-3.1-flash-lite"


print("\n===== MILESTONE 7: STEP 4 TESTS =====")


# ============================================================
# SIMULATE API ERRORS
# ============================================================

def simulate_api_error(code):

    return APIError(
        code,
        {
            "error": {
                "code": code,
                "message": "Simulated API error",
                "status": "SIMULATED_ERROR",
            }
        },
    )


# ============================================================
# TEST HELPER
# ============================================================

def run_test(side_effect, budget=4, fallbacks=None):

    request = Mock(
        side_effect=side_effect
    )

    sleep = Mock()

    if fallbacks is None:

        fallbacks = (
            f"{FALLBACK_1},{FALLBACK_2}"
        )

    with patch.dict(
        "os.environ",
        {"GEMINI_FALLBACK_MODELS": fallbacks}
    ):

        result = execute_request_with_fallback(

            request_function=request,

            primary_model=PRIMARY,

            max_total_attempts=budget,

            sleep_function=sleep,

        )

    return result, request, sleep


# ============================================================
# TEST 1: PRIMARY MODEL SUCCESS
# ============================================================

result, request, sleep = run_test([
    "Primary response"
])

assert result["success"] is True
assert result["selected_model"] == PRIMARY
assert result["fallback_used"] is False
assert result["total_attempts"] == 1

request.assert_called_once_with(PRIMARY)
sleep.assert_not_called()

print("Test 1: Primary model success - PASS")


# ============================================================
# TEST 2: PRIMARY RECOVERS AFTER RETRY
# ============================================================

result, request, sleep = run_test([

    simulate_api_error(504),

    "Recovered response",

])

assert result["success"] is True
assert result["selected_model"] == PRIMARY
assert result["fallback_used"] is False
assert result["total_attempts"] == 2

sleep.assert_called_once_with(2)

print("Test 2: Primary retry success - PASS")


# ============================================================
# TEST 3: FIRST FALLBACK SUCCESS
# ============================================================

result, request, sleep = run_test([

    simulate_api_error(503),

    simulate_api_error(503),

    "Fallback response",

])

assert result["success"] is True
assert result["selected_model"] == FALLBACK_1
assert result["fallback_used"] is True
assert result["total_attempts"] == 3

assert request.call_args_list == [

    call(PRIMARY),

    call(PRIMARY),

    call(FALLBACK_1),

]

print("Test 3: First fallback success - PASS")


# ============================================================
# TEST 4: IMMEDIATE FALLBACK AFTER 404
# ============================================================

result, request, sleep = run_test([

    simulate_api_error(404),

    "Fallback response",

])

assert result["success"] is True
assert result["selected_model"] == FALLBACK_1
assert result["total_attempts"] == 2

sleep.assert_not_called()

print("Test 4: Immediate fallback after 404 - PASS")


# ============================================================
# TEST 5: SECOND FALLBACK SUCCESS
# ============================================================

result, request, sleep = run_test([

    simulate_api_error(404),

    simulate_api_error(404),

    "Second fallback response",

])

assert result["success"] is True
assert result["selected_model"] == FALLBACK_2
assert result["total_attempts"] == 3

assert result["attempted_models"] == [

    PRIMARY,

    FALLBACK_1,

    FALLBACK_2,

]

print("Test 5: Second fallback success - PASS")


# ============================================================
# TEST 6: TOTAL ATTEMPT BUDGET EXHAUSTED
# ============================================================

result, request, sleep = run_test([

    simulate_api_error(503),

    simulate_api_error(503),

    simulate_api_error(504),

    simulate_api_error(504),

])

assert result["success"] is False
assert result["total_attempts"] == 4
assert request.call_count == 4

assert result["termination_reason"] == (
    "attempt_budget_exhausted"
)

assert FALLBACK_2 not in result["attempted_models"]

print("Test 6: Total attempt budget - PASS")


# ============================================================
# TEST 7: AUTHENTICATION ERROR STOPS FALLBACK
# ============================================================

result, request, sleep = run_test([

    simulate_api_error(401),

])

assert result["success"] is False
assert result["total_attempts"] == 1

assert result["termination_reason"] == (
    "non_retryable_error"
)

assert result["attempted_models"] == [PRIMARY]

sleep.assert_not_called()

print("Test 7: Authentication error stops fallback - PASS")


# ============================================================
# TEST 8: PERMANENT ERROR ON FALLBACK MODEL
# ============================================================

result, request, sleep = run_test([

    simulate_api_error(404),

    simulate_api_error(403),

])

assert result["success"] is False
assert result["total_attempts"] == 2
assert result["error"]["error_code"] == 403

assert result["termination_reason"] == (
    "non_retryable_error"
)

assert FALLBACK_2 not in result["attempted_models"]

print("Test 8: Permanent fallback error - PASS")


# ============================================================
# TEST 9: ALL MODELS UNAVAILABLE
# ============================================================

result, request, sleep = run_test([

    simulate_api_error(404),

    simulate_api_error(404),

    simulate_api_error(404),

])

assert result["success"] is False
assert result["total_attempts"] == 3

assert result["termination_reason"] == (
    "all_models_exhausted"
)

sleep.assert_not_called()

print("Test 9: All models unavailable - PASS")


# ============================================================
# TEST 10: FALLBACK DISABLED
# ============================================================

result, request, sleep = run_test(

    [
        simulate_api_error(503),

        simulate_api_error(503),
    ],

    fallbacks="",

)

assert result["success"] is False
assert result["total_attempts"] == 2
assert result["attempted_models"] == [PRIMARY]

assert result["termination_reason"] == (
    "all_models_exhausted"
)

print("Test 10: Fallback disabled - PASS")


# ============================================================
# TEST 11: REDUCED TOTAL ATTEMPT BUDGET
# ============================================================

result, request, sleep = run_test(

    [
        simulate_api_error(404),

        simulate_api_error(503),
    ],

    budget=2,

)

assert result["success"] is False
assert result["total_attempts"] == 2
assert request.call_count == 2

sleep.assert_not_called()

print("Test 11: Reduced attempt budget - PASS")


# ============================================================
# TEST 12: COMBINED ATTEMPT HISTORY
# ============================================================

result, request, sleep = run_test([

    simulate_api_error(504),

    simulate_api_error(503),

    "Fallback success",

])

history = result["attempt_history"]

assert len(history) == 3

assert history[0]["model"] == PRIMARY
assert history[0]["error"]["error_code"] == 504

assert history[1]["model"] == PRIMARY
assert history[1]["error"]["error_code"] == 503

assert history[2]["model"] == FALLBACK_1
assert history[2]["status"] == "success"

print("Test 12: Combined attempt history - PASS")


# ============================================================
# TEST 13: INVALID TOTAL ATTEMPT BUDGET
# ============================================================

request = Mock()

try:

    execute_request_with_fallback(

        request_function=request,

        primary_model=PRIMARY,

        max_total_attempts=0,

    )

except ValueError:

    print("Test 13: Invalid attempt budget - PASS")

else:

    raise AssertionError(
        "Invalid budget was accepted."
    )

request.assert_not_called()


print("\nTotal tests passed: 13")

print("\nAll Milestone 7 Step 4 tests passed!")
