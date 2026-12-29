
import socket
import httpx

from google.genai.errors import APIError

from utils.gemini_reliability_v2 import (
    classify_gemini_error,
    create_error_classification,
)


print("\n===== MILESTONE 7: STEP 2 TESTS =====")


# ============================================================
# 1. SIMULATE GEMINI API ERRORS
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
# 2. API ERROR TEST CASES
# ============================================================

TEST_CASES = [

    (408, "retry", "temporary_api_error"),

    (429, "retry", "rate_limit"),

    (500, "retry", "temporary_api_error"),

    (502, "retry", "temporary_api_error"),

    (503, "retry", "temporary_api_error"),

    (504, "retry", "temporary_api_error"),

    (404, "fallback", "model_unavailable"),

    (400, "stop", "invalid_request"),

    (401, "stop", "authentication_error"),

    (403, "stop", "authentication_error"),

    (418, "stop", "unknown_api_error"),

]


for code, expected_action, expected_category in TEST_CASES:

    error = simulate_api_error(code)

    result = classify_gemini_error(error)

    assert result["action"] == expected_action

    assert result["category"] == expected_category

    assert result["error_code"] == code

    assert result["retryable"] == (
        expected_action == "retry"
    )

    assert result["fallback_allowed"] == (
        expected_action in {"retry", "fallback"}
    )

    print(
        f"API error {code}: "
        f"{expected_action.upper()} - PASS"
    )


# ============================================================
# 3. NETWORK ERROR TESTS
# ============================================================

NETWORK_TESTS = [

    ConnectionError(
        "Connection aborted"
    ),

    TimeoutError(
        "Request timed out"
    ),

    socket.gaierror(
        11001,
        "getaddrinfo failed"
    ),

    httpx.ConnectError(
        "Unable to connect"
    ),

    httpx.ReadTimeout(
        "Read timed out"
    ),

]


for error in NETWORK_TESTS:

    result = classify_gemini_error(error)

    assert result["action"] == "retry"

    assert result["category"] == "network_error"

    assert result["retryable"] is True

    assert result["fallback_allowed"] is True

    print(
        f"{type(error).__name__}: RETRY - PASS"
    )


# ============================================================
# 4. UNKNOWN PROGRAMMING ERROR
# ============================================================

result = classify_gemini_error(

    ValueError(
        "Unexpected invalid value"
    )

)

assert result["action"] == "stop"

assert result["category"] == "unexpected_error"

assert result["retryable"] is False

assert result["fallback_allowed"] is False

print("Unknown programming error: STOP - PASS")


# ============================================================
# 5. INVALID CLASSIFICATION ACTION
# ============================================================

try:

    create_error_classification(

        action="invalid_action",

        category="test",

        message="Test error",

    )

except ValueError:

    print("Invalid classification action - PASS")

else:

    raise AssertionError(
        "Invalid action was accepted."
    )


print("\nTotal tests passed: 18")

print("\nAll Milestone 7 Step 2 tests passed!")
