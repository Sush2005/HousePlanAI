
import json

from unittest.mock import Mock, patch

from google.genai.errors import APIError

from utils.gemini_house_parser_v2 import (
    handle_house_prompt_v2,
    create_parser_response,
)


print("\n===== MILESTONE 7: STEP 5 TESTS =====")


PARSER_MODULE = "utils.gemini_house_parser_v2"

RELIABILITY_MODULE = "utils.gemini_reliability_v2"

PRIMARY = "gemini-3.6-flash"

FALLBACK = "gemini-3.5-flash"

PROMPT = "Generate a 1BHK house on a 40 x 60 feet plot."


# ============================================================
# 1. TEST RESPONSE HELPERS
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


def simulate_response(data):

    return Mock(
        text=json.dumps(data)
    )


def create_success_response():

    return create_parser_response(

        status="success",

        specification={

            "plot": {
                "width": 40,
                "length": 60,
                "unit": "ft",
            },

            "house_type": "1BHK",

            "rooms": [

                {
                    "id": "living_1",
                    "type": "LivingRoom",
                },

                {
                    "id": "master_1",
                    "type": "MasterRoom",
                },

                {
                    "id": "kitchen_1",
                    "type": "Kitchen",
                },

                {
                    "id": "bathroom_1",
                    "type": "Bathroom",
                },

            ],

            "relationships": [],

        },

    )


# ============================================================
# 2. MOCK INTEGRATION HELPER
# ============================================================

def run_test(side_effect, prompt=PROMPT):

    config = {
        "model": PRIMARY,
    }

    with (
        patch(
            f"{PARSER_MODULE}.get_gemini_config",
            return_value=config,
        ),

        patch(
            f"{PARSER_MODULE}.request_gemini_response",
            side_effect=side_effect,
        ) as request,

        patch(
            f"{PARSER_MODULE}.execute_request_with_fallback",
            side_effect=execute_without_waiting,
        ),

        patch.dict(
            "os.environ",
            {
                "GEMINI_FALLBACK_MODELS": FALLBACK
            },
        ),
    ):

        result = handle_house_prompt_v2(prompt)

    return result, request


def execute_without_waiting(**kwargs):

    from utils.gemini_reliability_v2 import (
        execute_request_with_fallback,
    )

    return execute_request_with_fallback(

        **kwargs,

        sleep_function=Mock(),

    )


# ============================================================
# TEST 1: PRIMARY MODEL SUCCESS
# ============================================================

result, request = run_test([

    simulate_response(
        create_success_response()
    ),

])

assert result["user_response"]["status"] == "success"

assert result["user_response"]["can_generate_plan"] is True

assert result["prepared_inputs"] is not None

assert result["reliability"]["total_attempts"] == 1

assert result["reliability"]["selected_model"] == PRIMARY

print("Test 1: Primary model success - PASS")


# ============================================================
# TEST 2: RETRY RECOVERY
# ============================================================

result, request = run_test([

    simulate_api_error(504),

    simulate_response(
        create_success_response()
    ),

])

assert result["user_response"]["status"] == "success"

assert result["reliability"]["total_attempts"] == 2

assert result["reliability"]["fallback_used"] is False

print("Test 2: Retry recovery - PASS")


# ============================================================
# TEST 3: FALLBACK RECOVERY
# ============================================================

result, request = run_test([

    simulate_api_error(503),

    simulate_api_error(503),

    simulate_response(
        create_success_response()
    ),

])

assert result["user_response"]["status"] == "success"

assert result["reliability"]["fallback_used"] is True

assert result["reliability"]["selected_model"] == FALLBACK

assert result["reliability"]["total_attempts"] == 3

print("Test 3: Fallback recovery - PASS")


# ============================================================
# TEST 4: ALL ATTEMPTS FAIL
# ============================================================

result, request = run_test([

    simulate_api_error(503),

    simulate_api_error(503),

    simulate_api_error(504),

    simulate_api_error(504),

])

assert result["user_response"]["status"] == "error"

assert result["user_response"]["can_generate_plan"] is False

assert result["prepared_inputs"] is None

assert result["reliability"]["total_attempts"] == 4

print("Test 4: All attempts fail gracefully - PASS")


# ============================================================
# TEST 5: AUTHENTICATION ERROR
# ============================================================

result, request = run_test([

    simulate_api_error(401),

])

assert result["user_response"]["status"] == "error"

assert result["prepared_inputs"] is None

assert request.call_count == 1

print("Test 5: Authentication error - PASS")


# ============================================================
# TEST 6: INVALID JSON
# ============================================================

result, request = run_test([

    Mock(text="This is not JSON"),

])

assert result["user_response"]["status"] == "error"

assert result["prepared_inputs"] is None

print("Test 6: Invalid JSON handling - PASS")


# ============================================================
# TEST 7: EMPTY GEMINI RESPONSE
# ============================================================

result, request = run_test([

    Mock(text=""),

])

assert result["user_response"]["status"] == "error"

assert result["prepared_inputs"] is None

print("Test 7: Empty response handling - PASS")


# ============================================================
# TEST 8: CLARIFICATION REQUIRED
# ============================================================

response = create_parser_response(

    status="clarification_required",

    questions=[
        "What is your plot size?"
    ],

)

result, request = run_test([

    simulate_response(response),

])

assert result["user_response"]["status"] == (
    "clarification_required"
)

assert result["user_response"]["can_generate_plan"] is False

assert result["prepared_inputs"] is None

assert request.call_count == 1

print("Test 8: Clarification handling - PASS")


# ============================================================
# TEST 9: UNSUPPORTED REQUIREMENT
# ============================================================

response = create_parser_response(

    status="unsupported",

    unsupported_requirements=[
        "Multi-storey buildings are unsupported."
    ],

)

result, request = run_test([

    simulate_response(response),

])

assert result["user_response"]["status"] == "unsupported"

assert result["prepared_inputs"] is None

assert request.call_count == 1

print("Test 9: Unsupported requirement handling - PASS")


# ============================================================
# TEST 10: ARCHITECTURAL CONTRADICTION
# ============================================================

response = create_success_response()

response["specification"]["relationships"] = [

    {
        "type": "left_of",
        "source": "master_1",
        "target": "kitchen_1",
        "priority": "hard",
    },

    {
        "type": "left_of",
        "source": "kitchen_1",
        "target": "master_1",
        "priority": "hard",
    },

]

result, request = run_test([

    simulate_response(response),

])

assert result["user_response"]["status"] == "error"

assert result["user_response"]["can_generate_plan"] is False

assert result["prepared_inputs"] is None

print("Test 10: Architectural contradiction - PASS")


# ============================================================
# TEST 11: EMPTY USER PROMPT
# ============================================================

result, request = run_test(

    [],

    prompt="",

)

assert result["user_response"]["status"] == "error"

assert result["prepared_inputs"] is None

request.assert_not_called()

print("Test 11: Empty user prompt - PASS")


# ============================================================
# TEST 12: RELIABILITY METADATA SERIALIZATION
# ============================================================

result, request = run_test([

    simulate_api_error(504),

    simulate_response(
        create_success_response()
    ),

])

serialized = json.dumps(
    result["reliability"]
)

assert isinstance(serialized, str)

assert "504" in serialized

print("Test 12: Reliability metadata - PASS")


print("\nAll Milestone 7 Step 5 tests passed!")
