
import json

from utils.gemini_house_parser_v2 import (
    create_parser_response,
    process_gemini_response,
    build_user_facing_response,
)

print("\n===== STAGE 3: MILESTONE 6 TESTS =====")


# ============================================================
# TEST 1: SUCCESSFUL REQUEST
# ============================================================

success_response = create_parser_response(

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

    assumptions=[
        "Assumed single-storey house."
    ],

)

result = process_gemini_response(
    success_response
)

response = build_user_facing_response(
    result
)

assert response["status"] == "success"

assert response["can_generate_plan"] is True

assert len(response["assumptions"]) == 1

print("\nTest 1: Successful request - PASS")


# ============================================================
# TEST 2: MISSING PLOT DIMENSIONS
# ============================================================

clarification_response = create_parser_response(

    status="clarification_required",

    questions=[
        "What are the width and length of your plot?",
        "Are the dimensions in feet or metres?",
    ],

)

result = process_gemini_response(
    clarification_response
)

response = build_user_facing_response(
    result
)

assert response["can_generate_plan"] is False

assert result["prepared_inputs"] is None

assert len(response["questions"]) == 2

print("Test 2: Missing plot dimensions - PASS")

print(json.dumps(response, indent=4))


# ============================================================
# TEST 3: MISSING FACING DIRECTION
# ============================================================

clarification_response = create_parser_response(

    status="clarification_required",

    questions=[
        "Which direction does your house face?"
    ],

)

result = process_gemini_response(
    clarification_response
)

response = build_user_facing_response(
    result
)

assert response["can_generate_plan"] is False

assert len(response["questions"]) == 1

print("\nTest 3: Missing facing direction - PASS")


# ============================================================
# TEST 4: UNSUPPORTED MULTI-STOREY BUILDING
# ============================================================

unsupported_response = create_parser_response(

    status="unsupported",

    unsupported_requirements=[
        "Multi-storey buildings are not supported."
    ],

)

result = process_gemini_response(
    unsupported_response
)

response = build_user_facing_response(
    result
)

assert response["status"] == "unsupported"

assert response["can_generate_plan"] is False

assert result["prepared_inputs"] is None

print("Test 4: Multi-storey request - PASS")


# ============================================================
# TEST 5: UNSUPPORTED BALCONY
# ============================================================

unsupported_response = create_parser_response(

    status="unsupported",

    unsupported_requirements=[
        "Ground-floor balconies are not supported."
    ],

)

result = process_gemini_response(
    unsupported_response
)

response = build_user_facing_response(
    result
)

assert response["can_generate_plan"] is False

assert len(
    response["unsupported_requirements"]
) == 1

print("Test 5: Unsupported balcony - PASS")


# ============================================================
# TEST 6: CONFLICTING BEDROOM REQUIREMENTS
# ============================================================

clarification_response = create_parser_response(

    status="clarification_required",

    questions=[
        "Do you require two bedrooms or four bedrooms?"
    ],

)

result = process_gemini_response(
    clarification_response
)

response = build_user_facing_response(
    result
)

assert response["can_generate_plan"] is False

assert response["status"] == (
    "clarification_required"
)

print("Test 6: Conflicting bedroom requirements - PASS")


# ============================================================
# TEST 7: ERROR RESPONSE
# ============================================================

error_response = create_parser_response(

    status="error",

    error="Unable to process the request.",

)

result = process_gemini_response(
    error_response
)

response = build_user_facing_response(
    result
)

assert response["status"] == "error"

assert response["can_generate_plan"] is False

assert response["error"] is not None

assert result["prepared_inputs"] is None

print("Test 7: Error response handling - PASS")


print("\nAll offline Milestone 6 tests passed!")
