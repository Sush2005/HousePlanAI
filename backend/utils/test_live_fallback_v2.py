
import json

from unittest.mock import patch

from google.genai.errors import APIError

from utils.gemini_house_parser_v2 import (
    handle_house_prompt_v2,
    request_gemini_response,
    get_gemini_config,
)


# ==========================================
# 1. Test configuration
# ==========================================

PRIMARY = get_gemini_config()["model"]

FALLBACK = "gemini-3.5-flash"

assert PRIMARY != FALLBACK, (
    "Primary and fallback models must be different."
)


PROMPT = """
Generate a single-storey 2BHK house
on a 40 x 60 feet plot with a kitchen,
living room, common bathroom and a front garden.
"""


# ==========================================
# 2. Preserve the real API request function
# ==========================================

real_request = request_gemini_response


# ==========================================
# 3. Simulate primary model failure
# ==========================================

def simulate_primary_failure(
    prompt,
    model_override=None,
):

    if model_override == PRIMARY:

        print(
            "Simulating unavailable primary model:",
            PRIMARY
        )

        raise APIError(
            404,
            {
                "error": {
                    "code": 404,
                    "message": "Simulated model unavailability",
                    "status": "NOT_FOUND",
                }
            },
        )

    print(
        "Making real API request using:",
        model_override
    )

    return real_request(
        prompt,
        model_override=model_override,
    )


# ==========================================
# 4. Execute the complete parser pipeline
# ==========================================

print("\n===== LIVE FALLBACK TEST =====")


with (
    patch(
        "utils.gemini_house_parser_v2.request_gemini_response",
        side_effect=simulate_primary_failure,
    ),

    patch.dict(
        "os.environ",
        {
            "GEMINI_FALLBACK_MODELS": FALLBACK
        },
    ),
):

    result = handle_house_prompt_v2(PROMPT)


# ==========================================
# 5. Display results
# ==========================================

print("\n===== USER RESPONSE =====")

print(json.dumps(
    result["user_response"],
    indent=4
))


print("\n===== RELIABILITY METADATA =====")

print(json.dumps(
    result["reliability"],
    indent=4
))


# ==========================================
# 6. Validate parser response
# ==========================================

assert result["user_response"]["status"] == "success"

assert result["user_response"]["can_generate_plan"] is True

assert result["prepared_inputs"] is not None

print("\nTest 1: Parser recovery - PASS")


# ==========================================
# 7. Validate automatic fallback
# ==========================================

metadata = result["reliability"]

assert metadata["primary_model"] == PRIMARY

assert metadata["fallback_used"] is True

assert metadata["selected_model"] == FALLBACK

print("Test 2: Automatic model switching - PASS")


# ==========================================
# 8. Validate attempt history
# ==========================================

assert metadata["total_attempts"] in {2, 3}

assert metadata["attempt_history"][0][
    "error"
]["error_code"] == 404

assert metadata["attempt_history"][-1][
    "status"
] == "success"

print("Test 3: Attempt history - PASS")


# ==========================================
# 9. Validate architectural specification
# ==========================================

spec = result["prepared_inputs"]["complete_spec"]

assert spec["validation"]["success"] is True

assert spec["plot"]["width"] == 40

assert spec["plot"]["length"] == 60

print("Test 4: Architectural validation - PASS")


# ==========================================
# 10. Validate room requirements
# ==========================================

bedrooms = [
    room for room in spec["rooms"]
    if room["type"] in {
        "MasterRoom",
        "CommonRoom",
    }
]

assert len(bedrooms) == 2

room_types = {
    room["type"]
    for room in spec["rooms"]
}

assert {
    "LivingRoom",
    "Kitchen",
    "Bathroom",
    "Garden",
}.issubset(room_types)

assert any(
    room["type"] == "Bathroom"
    and room.get("attached_to") is None
    for room in spec["rooms"]
)

garden_ids = {
    room["id"]
    for room in spec["rooms"]
    if room["type"] == "Garden"
}

assert any(
    relation["type"] == "located_in"
    and relation["source"] in garden_ids
    and relation["location"] == "front"
    for relation in spec["relationships"]
)

print("Test 5: Prompt requirement preservation - PASS")


# ==========================================
# 11. Final result
# ==========================================

print("\nAll live fallback tests passed!")
