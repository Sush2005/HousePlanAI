
import json
import time

from google.genai.errors import APIError

from utils.gemini_house_parser_v2 import (
    handle_house_prompt_v2,
)


# ============================================================
# 1. TEST CASES
# ============================================================

TEST_CASES = [

    {
        "name": "Valid 2BHK request",

        "prompt": (
            "Generate a single-storey 2BHK house "
            "on a 40 x 60 feet plot with a "
            "common bathroom, garden and car parking."
        ),

        "expected_status": "success",
    },

    {
        "name": "Missing plot dimensions",

        "prompt": (
            "Generate a 3BHK house with a "
            "garden and car parking."
        ),

        "expected_status": "clarification_required",
    },

    {
        "name": "Missing measurement unit",

        "prompt": (
            "Generate a 2BHK house on a "
            "40 x 60 plot."
        ),

        "expected_status": "clarification_required",
    },

    {
        "name": "Missing facing direction",

        "prompt": (
            "Generate a 2BHK house on a "
            "40 x 60 feet plot. "
            "Place the kitchen in the northeast."
        ),

        "expected_status": "clarification_required",
    },

    {
        "name": "Multi-storey building",

        "prompt": (
            "Generate a three-storey residential "
            "house on a 40 x 60 feet plot."
        ),

        "expected_status": "unsupported",
    },

    {
        "name": "Ground-floor balcony",

        "prompt": (
            "Generate a single-storey ground-floor "
            "2BHK house on a 40 x 60 feet plot "
            "with a balcony attached to the master bedroom."
        ),

        "expected_status": "unsupported",
    },

    {
        "name": "Conflicting bedroom count",

        "prompt": (
            "Generate a 2BHK house on a "
            "40 x 60 feet plot, but it must "
            "contain exactly four bedrooms."
        ),

        "expected_status": "clarification_required",
    },

    {
        "name": "Unsupported swimming pool",

        "prompt": (
            "Generate a single-storey 2BHK house "
            "on a 40 x 60 feet plot with "
            "a swimming pool at the rear."
        ),

        "expected_status": "unsupported",
    },

]


# ============================================================
# 2. EXECUTE LIVE TESTS
# ============================================================

passed = 0
failed = 0
api_failures = 0

print("\n===== MILESTONE 6: LIVE CLASSIFICATION TESTS =====")

for index, test in enumerate(TEST_CASES, start=1):

    print("\n" + "=" * 60)

    print(f"Test {index}: {test['name']}")

    print("\nPrompt:", test["prompt"])

    print(
        "Expected status:",
        test["expected_status"]
    )

    try:

        result = handle_house_prompt_v2(
            test["prompt"]
        )

        response = result["user_response"]

        actual_status = response["status"]

        expected_status = test["expected_status"]

        expected_can_generate = (
            expected_status == "success"
        )

        print("\nActual status:", actual_status)

        print("\nUser-facing response:")

        print(json.dumps(response, indent=4))

        status_correct = (
            actual_status == expected_status
        )

        generation_flag_correct = (
            response["can_generate_plan"]
            == expected_can_generate
        )

        prepared_inputs_correct = (
            (result["prepared_inputs"] is not None)
            == expected_can_generate
        )

        details_correct = True

        if actual_status == "clarification_required":

            details_correct = bool(
                response["questions"]
            )

        elif actual_status == "unsupported":

            details_correct = bool(
                response["unsupported_requirements"]
            )

        if (
            status_correct
            and generation_flag_correct
            and prepared_inputs_correct
            and details_correct
        ):

            passed += 1

            print("\nResult: PASS")

        else:

            failed += 1

            print("\nResult: FAIL")

    except APIError as error:

        api_failures += 1

        print("\nResult: API FAILURE")

        print("API error code:", error.code)

    except ValueError as error:

        failed += 1

        print("\nResult: VALIDATION FAILURE")

        print("Error:", str(error))

    if index < len(TEST_CASES):

        time.sleep(3)


# ============================================================
# 3. FINAL SUMMARY
# ============================================================

total = len(TEST_CASES)

evaluated = passed + failed

print("\n" + "=" * 60)

print("===== LIVE CLASSIFICATION SUMMARY =====")

print("Total test cases:", total)

print("Passed:", passed)

print("Failed:", failed)

print("API failures:", api_failures)

if evaluated > 0:

    accuracy = (passed / evaluated) * 100

    print(
        f"Evaluated test pass rate: {accuracy:.2f}%"
    )

print(
    f"Overall completion: {passed}/{total}"
)

if passed == total:

    print(
        "\nAll live Milestone 6 tests passed!"
    )

else:

    print(
        "\nSome test cases require further investigation."
    )
