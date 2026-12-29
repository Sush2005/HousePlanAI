
import json

from utils.gemini_house_parser_v2 import (
    process_gemini_response,
    parse_house_prompt_v2,
)

print("\n===== STAGE 3: MILESTONE 5 TESTS =====")


# ============================================================
# TEST 1: SUCCESSFUL RESPONSE PROCESSING
# ============================================================

sample_response = {

    "parser_version": "2.0",

    "status": "success",

    "specification": {

        "plot": {
            "width": 40,
            "length": 60,
            "unit": "ft",
            "facing": "east",
        },

        "building": {
            "total_floors": 1,
            "floor_level": 0,
        },

        "house_type": "2BHK",

        "rooms": [

            {
                "id": "living_1",
                "type": "LivingRoom",
            },

            {
                "id": "master_1",
                "type": "MasterRoom",
                "dimensions": {
                    "width": 12,
                    "length": 14,
                    "unit": "ft",
                    "mode": "exact",
                    "priority": "hard",
                },
            },

            {
                "id": "bedroom_1",
                "type": "CommonRoom",
            },

            {
                "id": "kitchen_1",
                "type": "Kitchen",
            },

            {
                "id": "bathroom_1",
                "type": "Bathroom",
                "attached_to": "master_1",
            },

            {
                "id": "dining_1",
                "type": "DiningRoom",
            },

            {
                "id": "parking_1",
                "type": "Parking",
            },

            {
                "id": "garden_1",
                "type": "Garden",
                "area": {
                    "value": 120,
                    "unit": "sqft",
                    "mode": "minimum",
                    "priority": "hard",
                },
            },

        ],

        "relationships": [

            {
                "type": "located_in",
                "source": "kitchen_1",
                "location": "northeast",
                "priority": "hard",
            },

            {
                "type": "near",
                "source": "dining_1",
                "target": "kitchen_1",
                "priority": "soft",
                "weight": 5,
            },

            {
                "type": "located_in",
                "source": "parking_1",
                "location": "front",
                "priority": "hard",
            },

            {
                "type": "located_in",
                "source": "garden_1",
                "location": "front",
                "priority": "hard",
            },

        ],
    },

    "questions": [],
    "unsupported_requirements": [],
    "warnings": [],
    "assumptions": [],
    "error": None,

}


result = process_gemini_response(
    json.dumps(sample_response)
)

assert result["parser_response"]["status"] == "success"

assert result["prepared_inputs"] is not None

print("\nTest 1: Successful response processing - PASS")

print("\n===== PREPARED ARCHITECTURAL INPUTS =====")

print(
    json.dumps(
        result["prepared_inputs"],
        indent=4
    )
)


# ============================================================
# TEST 2: CLARIFICATION RESPONSE
# ============================================================

clarification_response = {

    "parser_version": "2.0",

    "status": "clarification_required",

    "specification": None,

    "questions": [
        "What are the dimensions of your plot?"
    ],

    "unsupported_requirements": [],
    "warnings": [],
    "assumptions": [],
    "error": None,

}

result = process_gemini_response(
    clarification_response
)

assert result["prepared_inputs"] is None

assert (
    result["parser_response"]["status"]
    == "clarification_required"
)

print("\nTest 2: Clarification handling - PASS")


# ============================================================
# TEST 3: UNSUPPORTED RESPONSE
# ============================================================

unsupported_response = {

    "parser_version": "2.0",

    "status": "unsupported",

    "specification": None,

    "questions": [],

    "unsupported_requirements": [
        "Multi-storey buildings are not supported."
    ],

    "warnings": [],
    "assumptions": [],
    "error": None,

}

result = process_gemini_response(
    unsupported_response
)

assert result["prepared_inputs"] is None

assert (
    result["parser_response"]["status"]
    == "unsupported"
)

print("\nTest 3: Unsupported request handling - PASS")


# ============================================================
# TEST 4: CONTRADICTORY REQUIREMENTS
# ============================================================

from copy import deepcopy

invalid_response = deepcopy(sample_response)

invalid_response["specification"]["relationships"] = [

    {
        "type": "left_of",
        "source": "kitchen_1",
        "target": "dining_1",
        "priority": "hard",
    },

    {
        "type": "left_of",
        "source": "dining_1",
        "target": "kitchen_1",
        "priority": "hard",
    },

]

try:

    process_gemini_response(invalid_response)

except ValueError as error:

    print("\nContradiction detected:", error)

    print("Test 4: Contradictory requirements - PASS")

else:

    raise AssertionError(
        "Contradictory requirements were not rejected."
    )


print("\nAll offline Milestone 5 tests passed!")
