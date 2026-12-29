
import time

from google.genai.errors import APIError

from utils.gemini_house_parser_v2 import (
    request_gemini_response,
    process_gemini_response,
)


MODELS = [
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite",
]


PROMPT = """
Generate a single-storey 2BHK east-facing house
on a 40 x 60 feet plot.

The master bedroom must be exactly 12 x 14 feet.

Provide an attached bathroom for the master bedroom.

Place the kitchen in the northeast.

Provide a front garden of at least 120 square feet.
"""


print("\n===== GEMINI MODEL COMPATIBILITY TEST =====")

results = {}


for model in MODELS:

    print("\n" + "=" * 60)
    print("Testing model:", model)

    try:

        response = request_gemini_response(
            PROMPT,
            model_override=model,
        )

        result = process_gemini_response(
            response.text
        )

        assert result["parser_response"]["status"] == "success"

        prepared = result["prepared_inputs"]

        assert prepared is not None

        spec = prepared["complete_spec"]

        assert spec["validation"]["success"] is True

        print("Structured JSON validation - PASS")


        # Validate plot dimensions and facing

        assert spec["plot"]["width"] == 40
        assert spec["plot"]["length"] == 60
        assert spec["plot"]["facing"] == "east"

        print("Plot validation - PASS")


        # Validate bedroom count

        bedrooms = [
            room for room in spec["rooms"]
            if room["type"] in {
                "MasterRoom",
                "CommonRoom",
            }
        ]

        assert len(bedrooms) == 2

        print("Bedroom count - PASS")


        # Validate master bedroom dimensions

        master = next(
            room for room in bedrooms
            if room["type"] == "MasterRoom"
        )

        assert master["dimensions"]["width"] == 12
        assert master["dimensions"]["length"] == 14
        assert master["dimensions"]["mode"] == "exact"
        assert master["dimensions"]["priority"] == "hard"

        print("Master bedroom dimensions - PASS")


        # Validate attached bathroom

        assert any(
            room["type"] == "Bathroom"
            and room.get("attached_to") == master["id"]
            for room in spec["rooms"]
        )

        print("Attached bathroom - PASS")


        # Validate kitchen location

        kitchen = next(
            room for room in spec["rooms"]
            if room["type"] == "Kitchen"
        )

        assert any(
            relation["type"] == "located_in"
            and relation["source"] == kitchen["id"]
            and relation["location"] == "front_right"
            and relation["priority"] == "hard"
            for relation in spec["relationships"]
        )

        print("Kitchen location - PASS")


        # Validate garden

                # Validate garden

        garden = next(
            room for room in spec["rooms"]
            if room["type"] == "Garden"
        )

        assert garden["area"]["value"] == 120
        assert garden["area"]["unit"] == "sqft"
        assert garden["area"]["mode"] == "minimum"
        assert garden["area"]["priority"] == "hard"

        assert any(
            relation["type"] == "located_in"
            and relation["source"] == garden["id"]
            and relation["location"] == "front"
            and relation["priority"] == "hard"
            for relation in spec["relationships"]
        )

        print("Garden requirements - PASS")

        results[model] = "PASS"


    except APIError as error:

        results[model] = f"API FAILURE ({error.code})"

        print("API failure:", error.code)


    except Exception as error:

        results[model] = "VALIDATION FAILURE"

        print("Validation failure:", type(error).__name__)
        print(str(error))


    if model != MODELS[-1]:

        time.sleep(3)


print("\n===== MODEL COMPATIBILITY SUMMARY =====")


for model, status in results.items():

    print(f"{model}: {status}")


if all(status == "PASS" for status in results.values()):

    print("\nAll configured models passed!")

else:

    print("\nSome models require further verification.")
