
import json

from copy import deepcopy

from pydantic import ValidationError

from utils.gemini_response_schema_v2 import (
    get_gemini_response_json_schema,
    validate_gemini_response_structure,
)

from utils.architectural_spec_v2 import (
    prepare_houseplan_inputs_v2,
)


print("\n===== STAGE 3: MILESTONE 3 TESTS =====")


# BASE RESPONSE

base_response = {
    "parser_version": "2.0",
    "status": "success",

    "specification": {
        "plot": {
            "width": 40,
            "length": 60,
            "unit": "ft",
            "facing": "east",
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
                    "mode": "exact",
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
                "id": "garden_1",
                "type": "Garden",
                "area": {
                    "value": 120,
                    "unit": "sqft",
                    "mode": "minimum",
                },
            },
        ],

        "relationships": [
            {
                "type": "located_in",
                "source": "kitchen_1",
                "location": "northeast",
            },
            {
                "type": "near",
                "source": "garden_1",
                "target": "living_1",
                "priority": "soft",
                "weight": 7,
            },
        ],
    },
}


def expect_invalid(name, response):

    try:

        validate_gemini_response_structure(response)

    except ValidationError as e:

        print(f"\n{name} correctly rejected:")

        print(e.errors()[0]["msg"])

    else:

        raise AssertionError(
            f"{name} was incorrectly accepted."
        )


# TEST 1: JSON schema generation

schema = get_gemini_response_json_schema()

assert isinstance(schema, dict)

assert "properties" in schema

assert "status" in schema["properties"]

assert "specification" in schema["properties"]

print("\nJSON schema generated successfully.")


# TEST 2: Valid dictionary response

result = validate_gemini_response_structure(
    base_response
)

assert result["status"] == "success"

assert len(
    result["specification"]["rooms"]
) == 6

print("Valid dictionary response accepted.")


# TEST 3: Valid JSON string

json_response = json.dumps(base_response)

result = validate_gemini_response_structure(
    json_response
)

assert result["status"] == "success"

print("Valid JSON string accepted.")


# TEST 4: Invalid plot dimension type

response = deepcopy(base_response)

response["specification"]["plot"]["width"] = "40 feet"

expect_invalid(
    "Invalid plot dimension type",
    response,
)


# TEST 5: Negative plot dimension

response = deepcopy(base_response)

response["specification"]["plot"]["width"] = -40

expect_invalid(
    "Negative plot dimension",
    response,
)


# TEST 6: Unsupported room type

response = deepcopy(base_response)

response["specification"]["rooms"][0]["type"] = (
    "SwimmingPool"
)

expect_invalid(
    "Unsupported room type",
    response,
)


# TEST 7: Restricted Balcony

response = deepcopy(base_response)

response["specification"]["rooms"].append({
    "id": "balcony_1",
    "type": "Balcony",
})

expect_invalid(
    "Restricted Balcony",
    response,
)


# TEST 8: Missing relationship target

response = deepcopy(base_response)

response["specification"]["relationships"] = [
    {
        "type": "left_of",
        "source": "kitchen_1",
    }
]

expect_invalid(
    "Missing relationship target",
    response,
)


# TEST 9: Invalid sequence direction

response = deepcopy(base_response)

response["specification"]["relationships"] = [
    {
        "type": "ordered_sequence",
        "rooms": [
            "kitchen_1",
            "living_1",
        ],
        "direction": "diagonal",
    }
]

expect_invalid(
    "Invalid sequence direction",
    response,
)


# TEST 10: Invalid preference weight

response = deepcopy(base_response)

response["specification"][
    "relationships"
][1]["weight"] = 15

expect_invalid(
    "Invalid preference weight",
    response,
)


# TEST 11: Unexpected geometry field

response = deepcopy(base_response)

response["specification"]["rooms"][0]["x"] = 0.5

expect_invalid(
    "Unexpected geometry field",
    response,
)


# TEST 12: Success without specification

expect_invalid(
    "Success without specification",
    {
        "status": "success",
    },
)


# TEST 13: Valid clarification response

result = validate_gemini_response_structure({
    "status": "clarification_required",
    "questions": [
        "What are your plot dimensions?"
    ],
})

assert result["specification"] is None

assert len(result["questions"]) == 1

print("\nClarification response accepted.")


# TEST 14: Valid unsupported response

result = validate_gemini_response_structure({
    "status": "unsupported",
    "unsupported_requirements": [
        "Multi-storey houses are not supported."
    ],
})

assert result["status"] == "unsupported"

print("Unsupported response accepted.")


# TEST 15: Invalid clarification response

expect_invalid(
    "Clarification without questions",
    {
        "status": "clarification_required",
    },
)


# TEST 16: Valid ordered sequence

response = deepcopy(base_response)

response["specification"]["relationships"] = [
    {
        "type": "ordered_sequence",
        "rooms": [
            "bathroom_1",
            "kitchen_1",
            "living_1",
        ],
        "direction": "left_to_right",
        "location": "rear",
        "priority": "hard",
    }
]

result = validate_gemini_response_structure(
    response
)

assert result["specification"][
    "relationships"
][0]["direction"] == "left_to_right"

print("\nValid ordered sequence accepted.")


# TEST 17: Invalid hard constraint weight

response = deepcopy(base_response)

response["specification"]["relationships"] = [
    {
        "type": "left_of",
        "source": "kitchen_1",
        "target": "living_1",
        "priority": "hard",
        "weight": 5,
    }
]

expect_invalid(
    "Hard constraint with weight",
    response,
)


# TEST 18: Architectural V2 integration

structured_response = (
    validate_gemini_response_structure(
        base_response
    )
)

prepared = prepare_houseplan_inputs_v2(
    structured_response["specification"]
)

assert prepared["summary"]["total_rooms"] == 6

assert prepared["summary"]["learned_room_count"] == 5

assert prepared["summary"][
    "architectural_space_count"
] == 1

assert prepared["complete_spec"][
    "validation"
]["success"]

print("\nArchitectural V2 integration passed.")

print("Prepared input summary:")

print(prepared["summary"])


# TEST 19: Missing optional unit compatibility

response = deepcopy(base_response)

response["specification"]["plot"]["unit"] = "m"

response["specification"]["plot"]["width"] = 10

response["specification"]["plot"]["length"] = 15

response["specification"]["rooms"][1]["dimensions"] = {
    "width": 3,
    "length": 4,
}

structured = validate_gemini_response_structure(
    response
)

prepared = prepare_houseplan_inputs_v2(
    structured["specification"]
)

master = next(
    room
    for room in prepared["complete_spec"]["rooms"]
    if room["id"] == "master_1"
)

assert abs(
    master["dimensions"]["width"] - 9.84252
) < 0.001

print("\nDefault measurement unit compatibility passed.")


# TEST 20: Architectural contradictions

response = deepcopy(base_response)

response["specification"]["relationships"] = [
    {
        "type": "left_of",
        "source": "kitchen_1",
        "target": "living_1",
    },
    {
        "type": "right_of",
        "source": "kitchen_1",
        "target": "living_1",
    },
]

structured = validate_gemini_response_structure(
    response
)

print("\nContradictory specification passed structural validation.")

try:

    prepare_houseplan_inputs_v2(
        structured["specification"]
    )

except ValueError as e:

    assert "Conflicting horizontal" in str(e)

    print("Architectural validator correctly rejected it.")

else:

    raise AssertionError(
        "Contradictory specification was accepted."
    )


print("\nAll Stage 3 Milestone 3 tests passed!")
