
from unittest.mock import Mock

import httpx

from google.genai.errors import APIError

from utils.gemini_reliability_v2 import (
    execute_request_with_retry,
)


print("\n===== MILESTONE 7: STEP 3 TESTS =====")

MODEL = "gemini-3.6-flash"


# ============================================================
# SIMULATE API ERROR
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
# TEST 1: SUCCESS ON FIRST ATTEMPT
# ============================================================

request = Mock(
    return_value="Successful response"
)

sleep = Mock()

result = execute_request_with_retry(

    request_function=request,

    model=MODEL,

    sleep_function=sleep,

)

assert result["success"] is True

assert result["attempts"] == 1

assert result["response"] == "Successful response"

assert request.call_count == 1

sleep.assert_not_called()

print("\nTest 1: First attempt success - PASS")


# ============================================================
# TEST 2: RECOVERY AFTER 504 ERROR
# ============================================================

request = Mock(

    side_effect=[

        simulate_api_error(504),

        "Recovered successfully",

    ]

)

sleep = Mock()

result = execute_request_with_retry(

    request_function=request,

    model=MODEL,

    sleep_function=sleep,

)

assert result["success"] is True

assert result["attempts"] == 2

assert request.call_count == 2

assert result["response"] == "Recovered successfully"

sleep.assert_called_once_with(2)

print("Test 2: Recovery after 504 error - PASS")


# ============================================================
# TEST 3: MAXIMUM ATTEMPTS REACHED
# ============================================================

request = Mock(

    side_effect=simulate_api_error(503)

)

sleep = Mock()

result = execute_request_with_retry(

    request_function=request,

    model=MODEL,

    sleep_function=sleep,

)

assert result["success"] is False

assert result["attempts"] == 2

assert result["error"]["error_code"] == 503

assert result["error"]["fallback_allowed"] is True

assert request.call_count == 2

sleep.assert_called_once_with(2)

print("Test 3: Maximum attempts reached - PASS")


# ============================================================
# TEST 4: AUTHENTICATION ERROR
# ============================================================

request = Mock(

    side_effect=simulate_api_error(401)

)

sleep = Mock()

result = execute_request_with_retry(

    request_function=request,

    model=MODEL,

    sleep_function=sleep,

)

assert result["success"] is False

assert result["attempts"] == 1

assert result["error"]["action"] == "stop"

assert request.call_count == 1

sleep.assert_not_called()

print("Test 4: Authentication error - PASS")


# ============================================================
# TEST 5: MODEL UNAVAILABLE
# ============================================================

request = Mock(

    side_effect=simulate_api_error(404)

)

sleep = Mock()

result = execute_request_with_retry(

    request_function=request,

    model=MODEL,

    sleep_function=sleep,

)

assert result["success"] is False

assert result["attempts"] == 1

assert result["error"]["action"] == "fallback"

assert request.call_count == 1

sleep.assert_not_called()

print("Test 5: Model unavailable - PASS")


# ============================================================
# TEST 6: NETWORK ERROR RECOVERY
# ============================================================

request = Mock(

    side_effect=[

        httpx.ConnectError("Connection failed"),

        "Connection restored",

    ]

)

sleep = Mock()

result = execute_request_with_retry(

    request_function=request,

    model=MODEL,

    sleep_function=sleep,

)

assert result["success"] is True

assert result["attempts"] == 2

assert result["response"] == "Connection restored"

sleep.assert_called_once_with(2)

print("Test 6: Network error recovery - PASS")


# ============================================================
# TEST 7: UNKNOWN PROGRAMMING ERROR
# ============================================================

request = Mock(

    side_effect=ValueError("Unexpected error")

)

sleep = Mock()

result = execute_request_with_retry(

    request_function=request,

    model=MODEL,

    sleep_function=sleep,

)

assert result["success"] is False

assert result["attempts"] == 1

assert result["error"]["action"] == "stop"

assert request.call_count == 1

sleep.assert_not_called()

print("Test 7: Unknown programming error - PASS")


# ============================================================
# TEST 8: ATTEMPT HISTORY
# ============================================================

request = Mock(

    side_effect=[

        simulate_api_error(504),

        "Success",

    ]

)

result = execute_request_with_retry(

    request_function=request,

    model=MODEL,

    sleep_function=Mock(),

)

history = result["attempt_history"]

assert len(history) == 2

assert history[0]["status"] == "failed"

assert history[0]["error"]["error_code"] == 504

assert history[0]["retry_delay_seconds"] == 2

assert history[1]["status"] == "success"

print("Test 8: Attempt history - PASS")


# ============================================================
# TEST 9: INVALID ATTEMPT LIMIT
# ============================================================

request = Mock()

try:

    execute_request_with_retry(

        request_function=request,

        model=MODEL,

        max_attempts=0,

    )

except ValueError:

    print("Test 9: Invalid attempt limit - PASS")

else:

    raise AssertionError(
        "Invalid attempt limit was accepted."
    )

request.assert_not_called()


# ============================================================
# TEST 10: SINGLE ATTEMPT BUDGET
# ============================================================

request = Mock(

    side_effect=simulate_api_error(504)

)

sleep = Mock()

result = execute_request_with_retry(

    request_function=request,

    model=MODEL,

    max_attempts=1,

    sleep_function=sleep,

)

assert result["success"] is False

assert result["attempts"] == 1

assert request.call_count == 1

sleep.assert_not_called()

print("Test 10: Single attempt budget - PASS")


print("\nAll Milestone 7 Step 3 tests passed!")
