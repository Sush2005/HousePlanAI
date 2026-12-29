
import time
import json

from utils.gemini_house_parser_v2 import (
    handle_house_prompt_v2,
)


# ==========================================
# 1. Helper functions
# ==========================================

def get_rooms_by_type(spec, room_type):

    return [
        room
        for room in spec["rooms"]
        if room["type"] == room_type
    ]


def get_bedrooms(spec):

    return [
        room
        for room in spec["rooms"]
        if room["type"] in {
            "MasterRoom",
            "CommonRoom",
        }
    ]


def validate_basic_house(
    spec,
    width,
    length,
    bedroom_count,
):

    assert spec["validation"]["success"] is True

    assert spec["plot"]["width"] == width, (
        "Incorrect plot width"
    )

    assert spec["plot"]["length"] == length, (
        "Incorrect plot length"
    )

    assert len(get_bedrooms(spec)) == bedroom_count, (
        "Incorrect bedroom count"
    )

    assert len(
        get_rooms_by_type(spec, "LivingRoom")
    ) == 1, "Incorrect living room count"

    assert len(
        get_rooms_by_type(spec, "Kitchen")
    ) >= 1, "Missing kitchen"


# ==========================================
# 2. Individual validation functions
# ==========================================

def validate_1bhk(spec):

    validate_basic_house(spec, 20, 30, 1)

    assert len(
        get_rooms_by_type(spec, "Bathroom")
    ) == 1


def validate_2bhk(spec):

    validate_basic_house(spec, 30, 40, 2)

    assert len(
        get_rooms_by_type(spec, "Bathroom")
    ) == 2

    assert len(
        get_rooms_by_type(spec, "DiningRoom")
    ) == 1


def validate_3bhk(spec):

    validate_basic_house(spec, 40, 60, 3)

    assert len(
        get_rooms_by_type(spec, "Parking")
    ) == 1

    assert len(
        get_rooms_by_type(spec, "Garden")
    ) == 1

    assert len(
        get_rooms_by_type(spec, "Bathroom")
    ) == 2


def validate_4bhk(spec):

    validate_basic_house(spec, 60, 80, 4)

    assert len(
        get_rooms_by_type(spec, "Bathroom")
    ) == 3

    assert len(
        get_rooms_by_type(spec, "DiningRoom")
    ) == 1

    assert len(
        get_rooms_by_type(spec, "PoojaRoom")
    ) == 1

    assert len(
        get_rooms_by_type(spec, "Parking")
    ) == 1


def validate_custom_house(spec):

    validate_basic_house(spec, 35, 50, 2)

    assert len(
        get_rooms_by_type(spec, "Garden")
    ) == 2

    assert len(
        get_rooms_by_type(spec, "Storage")
    ) == 1

    assert len(
        get_rooms_by_type(spec, "Bathroom")
    ) == 1


# ==========================================
# 3. Natural language test cases
# ==========================================

BASIC_TEST_CASES = [

    {
        "name": "Compact 1BHK",

        "prompt": """
        I have a small 20 by 30 feet plot.
        I want a simple ground-floor house
        with one bedroom, a living room,
        a kitchen and one bathroom.
        """,

        "expected_status": "success",

        "validator": validate_1bhk,
    },

    {
        "name": "Standard 2BHK",

        "prompt": """
        Can you design a single-storey 2BHK
        house on a 30 x 40 ft plot?
        I need exactly two bathrooms and
        a separate dining room.
        """,

        "expected_status": "success",

        "validator": validate_2bhk,
    },

    {
        "name": "3BHK with outdoor spaces",

        "prompt": """
        We are a family looking to build
        a ground-floor house on a plot
        that is 40 feet wide and 60 feet long.

        We need three bedrooms, two bathrooms,
        a kitchen, a living room, one car
        parking space and a garden.
        """,

        "expected_status": "success",

        "validator": validate_3bhk,
    },

    {
        "name": "Large 4BHK",

        "prompt": """
        Plan a spacious single-storey 4BHK
        residence for a 60 x 80 feet plot.

        Include exactly three bathrooms,
        a separate dining room, a pooja room
        and one parking space.
        """,

        "expected_status": "success",

        "validator": validate_4bhk,
    },

    {
        "name": "Custom residential requirements",

        "prompt": """
        My plot measures 35 feet in width
        and 50 feet in length.

        I want everything on the ground floor:
        two bedrooms, a kitchen, a living room,
        one bathroom, a storage room and
        two separate gardens.
        """,

        "expected_status": "success",

        "validator": validate_custom_house,
    },

]


# ==========================================
# 4. Test execution framework
# ==========================================

def run_test_case(test_case):

    print("\n" + "=" * 60)

    print("Testing:", test_case["name"])

    start_time = time.perf_counter()

    result = handle_house_prompt_v2(
        test_case["prompt"]
    )

    elapsed = time.perf_counter() - start_time

    user_response = result["user_response"]

    actual_status = user_response["status"]

    print("Expected status:", test_case["expected_status"])

    print("Actual status:", actual_status)

    print(f"Response time: {elapsed:.2f} seconds")

    metadata = result.get("reliability") or {}

    print(
        "Selected model:",
        metadata.get("selected_model")
    )

    try:

        assert actual_status == test_case["expected_status"], (
            f"Unexpected parser status: {actual_status}"
        )

        if actual_status == "success":

            prepared = result["prepared_inputs"]

            assert prepared is not None

            spec = prepared["complete_spec"]

            validator = test_case.get("validator")

            if validator is not None:

                validator(spec)

            print("Architectural requirements - PASS")

            print("\nExtracted room types:")

            for room in spec["rooms"]:

                print(
                    f"  {room['id']}: {room['type']}"
                )

        print("\nResult: PASS")

        return True

    except Exception as error:

        print("\nResult: FAIL")

        print("Failure:", type(error).__name__)

        print(str(error))

        print("\nUser response:")

        print(json.dumps(
            user_response,
            indent=4
        ))

        prepared = result.get("prepared_inputs")

        if prepared is not None:

            print("\nExtracted specification:")

            print(json.dumps(
                prepared["complete_spec"],
                indent=4
            ))

        return False


# ==========================================
# 5. Execute test suite
# ==========================================

def run_test_suite(test_cases):

    passed = 0

    failed = 0

    results = []

    start_time = time.perf_counter()

    for index, test_case in enumerate(test_cases):

        success = run_test_case(test_case)

        if success:

            passed += 1

            results.append(
                (test_case["name"], "PASS")
            )

        else:

            failed += 1

            results.append(
                (test_case["name"], "FAIL")
            )

        if index < len(test_cases) - 1:

            time.sleep(30)

    elapsed = time.perf_counter() - start_time

    print("\n" + "=" * 60)

    print("===== NATURAL LANGUAGE TEST SUMMARY =====")

    for name, status in results:

        print(f"{name}: {status}")

    print("\nTotal tests:", len(test_cases))

    print("Passed:", passed)

    print("Failed:", failed)

    print(
        f"Pass rate: {passed / len(test_cases) * 100:.2f}%"
    )

    print(f"Total execution time: {elapsed:.2f} seconds")

    if failed == 0:

        print("\nAll natural language tests passed!")

    else:

        print("\nSome prompts require further investigation.")

    return failed == 0


# ==========================================
# 6. Main entry point
# ==========================================

if __name__ == "__main__":

    print(
        "\n===== BASIC RESIDENTIAL PROMPT TESTS ====="
    )

    success = run_test_suite(BASIC_TEST_CASES[3:])

    if not success:
        raise SystemExit(1)
