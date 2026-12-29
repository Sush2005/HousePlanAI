
import json
from pathlib import Path

from utils.offline_house_parser_v2 import (
    handle_offline_house_prompt_v2,
)

from utils.test_offline_spatial_parser_v2 import (
    PROMPT,
)


def run_tests():

    passed = 0
    failed = 0

    def check(name, actual, expected):

        nonlocal passed, failed

        if actual == expected:

            passed += 1
            print(f"[PASS] {name}")

        else:

            failed += 1
            print(f"[FAIL] {name}")
            print("  Expected:", expected)
            print("  Actual:", actual)

    print("=" * 65)
    print("OFFLINE PARSER VALIDATION V2")
    print("=" * 65)

    # -----------------------------------------------------
    # 1. Detailed 2BHK prompt
    # -----------------------------------------------------

    result = handle_offline_house_prompt_v2(
        PROMPT
    )

    response = result["parser_response"]

    check(
        "Detailed 2BHK success",
        response["status"],
        "success",
    )

    check(
        "Prepared inputs available",
        result["prepared_inputs"] is not None,
        True,
    )

    check(
        "User-facing generation flag",
        result["user_response"]["can_generate_plan"],
        True,
    )

    check(
        "No external API calls",
        result["reliability"]["api_calls"],
        0,
    )

    spec = response.get("specification") or {}

    check(
        "Seven rooms preserved",
        len(spec.get("rooms", [])),
        7,
    )

    check(
        "Five relationships preserved",
        len(spec.get("relationships", [])),
        5,
    )

    room_lookup = {
        room["id"]: room
        for room in spec.get("rooms", [])
    }

    check(
        "Attached bathroom owner",
        room_lookup.get(
            "bathroom_1", {}
        ).get("attached_to"),
        "master_1",
    )

    # -----------------------------------------------------
    # 2. Basic BHK inference
    # -----------------------------------------------------

    for number, expected_rooms in [
        (1, 4),
        (2, 5),
        (3, 6),
    ]:

        output = handle_offline_house_prompt_v2(
            f"Design a {number}BHK house "
            "on a 40 by 50 feet plot."
        )

        parser = output["parser_response"]

        check(
            f"{number}BHK inference status",
            parser["status"],
            "success",
        )

        inferred_spec = (
            parser.get("specification") or {}
        )

        check(
            f"{number}BHK inferred room count",
            len(inferred_spec.get("rooms", [])),
            expected_rooms,
        )

        check(
            f"{number}BHK assumptions disclosed",
            bool(parser.get("assumptions")),
            True,
        )

    # -----------------------------------------------------
    # 3. Clarification tests
    # -----------------------------------------------------

    clarification_cases = [

        (
            "Missing plot",
            "Design a 2BHK house."
        ),

        (
            "Missing measurement unit",
            "Design a 2BHK on a 40 by 50 plot."
        ),

        (
            "Conflicting BHK bedroom count",
            "Design a 2BHK on a 40 by 50 feet "
            "plot with three bedrooms."
        ),

        (
            "Missing facing direction",
            "Design a 1BHK on a 40 by 50 feet "
            "plot. Include a living room, a bedroom, "
            "a bathroom and a kitchen in the north."
        ),

        (
            "Compound location",
            "Design a 1BHK on a north-facing "
            "40 by 50 feet plot. Include a living "
            "room, a bedroom, a bathroom and a "
            "kitchen in the north and south."
        ),

        (
            "Advanced relationship",
            "Design a 2BHK on a 40 by 50 feet plot. "
            "Place the kitchen between the dining "
            "room and pooja room."
        ),

        (
            "Conflicting facing directions",
            "Design a north-facing and south-facing "
            "2BHK on a 40 by 50 feet plot."
        ),
    ]

    for name, prompt in clarification_cases:

        output = handle_offline_house_prompt_v2(
            prompt
        )

        check(
            name,
            output["parser_response"]["status"],
            "clarification_required",
        )

        check(
            name + " blocks generation",
            output["user_response"][
                "can_generate_plan"
            ],
            False,
        )

    # -----------------------------------------------------
    # 4. Unsupported requirements
    # -----------------------------------------------------

    unsupported_cases = [

        (
            "Multiple floors",
            "Design a two-storey 2BHK house "
            "on a 40 by 50 feet plot."
        ),

        (
            "Balcony request",
            "Design a 2BHK on a 40 by 50 feet "
            "plot with a balcony."
        ),

        (
            "4BHK deferred",
            "Design a 4BHK on a 60 by 70 feet plot."
        ),

        (
            "Corridor deferred",
            "Design a 2BHK on a 40 by 50 feet "
            "plot with a corridor."
        ),

        (
            "Duplex unsupported",
            "Design a duplex house "
            "on a 40 by 50 feet plot."
        ),
    ]

    for name, prompt in unsupported_cases:

        output = handle_offline_house_prompt_v2(
            prompt
        )

        check(
            name,
            output["parser_response"]["status"],
            "unsupported",
        )

        check(
            name + " blocks generation",
            output["user_response"][
                "can_generate_plan"
            ],
            False,
        )

    # -----------------------------------------------------
    # 5. Plural room extraction
    # -----------------------------------------------------

    output = handle_offline_house_prompt_v2(
        "Design a 3BHK on a 50 by 60 feet plot. "
        "Include a living room, a master bedroom, "
        "two common bedrooms, a kitchen "
        "and two bathrooms."
    )

    check(
        "Plural room specification",
        output["parser_response"]["status"],
        "success",
    )

    plural_spec = (
        output["parser_response"].get(
            "specification"
        ) or {}
    )

    plural_rooms = plural_spec.get("rooms", [])

    check(
        "Two common bedrooms",
        sum(
            room["type"] == "CommonRoom"
            for room in plural_rooms
        ),
        2,
    )

    check(
        "Two bathrooms",
        sum(
            room["type"] == "Bathroom"
            for room in plural_rooms
        ),
        2,
    )

    # -----------------------------------------------------
    # 6. Negative requirement
    # -----------------------------------------------------

    output = handle_offline_house_prompt_v2(
        "Design a 2BHK on a 40 by 50 feet plot. "
        "Do not include parking, garden, balcony "
        "or additional floors."
    )

    check(
        "Negative requirements accepted",
        output["parser_response"]["status"],
        "success",
    )

    # -----------------------------------------------------
    # 7. Export detailed offline specification
    # -----------------------------------------------------

    if response["status"] == "success":

        backend = Path(__file__).resolve().parents[1]

        output_path = (
            backend
            / "generated"
            / "offline_directional_2bhk_v2.json"
        )

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        output_path.write_text(
            json.dumps(
                response["specification"],
                indent=4,
            ),
            encoding="utf-8",
        )

        print("\nOffline specification saved:")
        print(output_path)

    else:

        print("\nDetailed parser response:")
        print(json.dumps(response, indent=4))

    print("\n" + "=" * 65)
    print("FINAL TEST SUMMARY")
    print("=" * 65)

    print("Passed:", passed)
    print("Failed:", failed)
    print("Total:", passed + failed)

    if failed:

        raise AssertionError(
            f"{failed} offline validation tests failed."
        )


if __name__ == "__main__":
    run_tests()
