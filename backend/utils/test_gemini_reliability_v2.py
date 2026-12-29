
from unittest.mock import patch


from utils.gemini_house_parser_v2 import (
    get_gemini_config,
)

from utils.gemini_reliability_v2 import (

    build_model_fallback_order,

    calculate_retry_delay,

    RETRYABLE_API_ERROR_CODES,

    NON_RETRYABLE_API_ERROR_CODES,

    MODEL_FALLBACK_ERROR_CODES,

    MAX_ATTEMPTS_PER_MODEL,

    MAX_TOTAL_ATTEMPTS,

)


print("\n===== MILESTONE 7: STEP 1 TESTS =====")


# TEST 1: CONFIGURED MODEL ORDER

config = get_gemini_config()

models = build_model_fallback_order(
    config["model"]
)

assert models[0] == config["model"]

assert len(models) == len(set(models))

print("\nTest 1: Configured model order - PASS")

print("Model order:", models)


# TEST 2: DEFAULT FALLBACK MODELS

with patch.dict("os.environ", {}, clear=True):

    models = build_model_fallback_order(
        "gemini-3.6-flash"
    )

    assert models == [

        "gemini-3.6-flash",

        "gemini-3.5-flash",

        "gemini-3.1-flash-lite",

    ]

print("Test 2: Default fallback models - PASS")


# TEST 3: DUPLICATE MODEL REMOVAL

with patch.dict(
    "os.environ",
    {
        "GEMINI_FALLBACK_MODELS": (
            "gemini-3.6-flash,"
            "gemini-3.5-flash,"
            "gemini-3.5-flash"
        )
    }
):

    models = build_model_fallback_order(
        "gemini-3.6-flash"
    )

    assert models == [

        "gemini-3.6-flash",

        "gemini-3.5-flash",

    ]

print("Test 3: Duplicate removal - PASS")


# TEST 4: EXPONENTIAL BACKOFF

assert calculate_retry_delay(0) == 2

assert calculate_retry_delay(1) == 4

assert calculate_retry_delay(2) == 8

print("Test 4: Exponential backoff - PASS")


# TEST 5: MAXIMUM RETRY DELAY

assert calculate_retry_delay(3) == 15

assert calculate_retry_delay(10) == 15

print("Test 5: Maximum retry delay - PASS")


# TEST 6: RETRYABLE ERROR CODES

assert 503 in RETRYABLE_API_ERROR_CODES

assert 504 in RETRYABLE_API_ERROR_CODES

assert 429 in RETRYABLE_API_ERROR_CODES

print("Test 6: Retryable error codes - PASS")


# TEST 7: NON-RETRYABLE ERROR CODES

assert 401 in NON_RETRYABLE_API_ERROR_CODES

assert 403 in NON_RETRYABLE_API_ERROR_CODES

assert 400 in NON_RETRYABLE_API_ERROR_CODES

print("Test 7: Non-retryable error codes - PASS")


# TEST 8: MODEL AVAILABILITY ERRORS

assert 404 in MODEL_FALLBACK_ERROR_CODES

print("Test 8: Model availability errors - PASS")


# TEST 9: INVALID MODEL NAME

try:

    build_model_fallback_order("")

except ValueError:

    print("Test 9: Invalid model name - PASS")

else:

    raise AssertionError(
        "Empty model name was accepted."
    )


# TEST 10: INVALID RETRY INDEX

try:

    calculate_retry_delay(-1)

except ValueError:

    print("Test 10: Invalid retry index - PASS")

else:

    raise AssertionError(
        "Negative retry index was accepted."
    )


# TEST 11: ATTEMPT LIMITS

assert MAX_ATTEMPTS_PER_MODEL == 2

assert MAX_TOTAL_ATTEMPTS == 4

print("Test 11: Attempt limits - PASS")


# TEST 12: DISABLED FALLBACK

with patch.dict(
    "os.environ",
    {"GEMINI_FALLBACK_MODELS": ""}
):

    models = build_model_fallback_order(
        "gemini-3.6-flash"
    )

    assert models == ["gemini-3.6-flash"]

print("Test 12: Disabled fallback - PASS")


print("\nAll Milestone 7 Step 1 tests passed!")
