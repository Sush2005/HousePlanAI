
import json

from utils.offline_house_parser_v2 import (
    normalize_prompt,
    extract_dimensions,
    extract_plot,
    extract_facing,
    extract_house_type,
    extract_excluded_room_types,
    extract_core_requirements,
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
            print("  Actual:  ", actual)

    print("=" * 65)
    print("OFFLINE HOUSE PARSER V2 - CORE EXTRACTION")
    print("=" * 65)

    # -----------------------------------------------------
    # Text normalization
    # -----------------------------------------------------

    check(
        "Number words",
        normalize_prompt("Two bedrooms"),
        "2 bedrooms",
    )

    check(
        "Multiplication symbol",
        normalize_prompt("40 × 50 Feet"),
        "40 x 50 feet",
    )

    check(
        "Compound direction",
        normalize_prompt("South-West"),
        "southwest",
    )

    # -----------------------------------------------------
    # Plot dimensions
    # -----------------------------------------------------

    check(
        "Plot dimensions before plot",
        extract_plot("40 by 50 feet plot"),
        {
            "width": 40.0,
            "length": 50.0,
            "unit": "ft",
        },
    )

    check(
        "Plot dimensions after plot",
        extract_plot(
            "plot measuring 30 by 40 feet"
        ),
        {
            "width": 30.0,
            "length": 40.0,
            "unit": "ft",
        },
    )

    check(
        "Metric plot",
        extract_plot("12 x 15 meters plot"),
        {
            "width": 12.0,
            "length": 15.0,
            "unit": "m",
        },
    )

    check(
        "Decimal dimensions",
        extract_dimensions("10.5 by 12.5 feet"),
        {
            "width": 10.5,
            "length": 12.5,
            "unit": "ft",
        },
    )

    check(
        "Missing plot",
        extract_plot("include a living room"),
        None,
    )

    # -----------------------------------------------------
    # Facing direction
    # -----------------------------------------------------

    for direction in [
        "north",
        "south",
        "east",
        "west",
    ]:

        check(
            f"{direction} facing",
            extract_facing(
                f"{direction}-facing house"
            ),
            direction,
        )

    check(
        "Road direction",
        extract_facing(
            "road is located on the northern side"
        ),
        "north",
    )

    # -----------------------------------------------------
    # House type
    # -----------------------------------------------------

    for number in [1, 2, 3]:

        check(
            f"{number}BHK extraction",
            extract_house_type(
                f"design a {number}bhk house"
            ),
            f"{number}BHK",
        )

    # -----------------------------------------------------
    # Exclusions
    # -----------------------------------------------------

    check(
        "Outdoor exclusions",
        extract_excluded_room_types(
            "do not include parking, a garden, "
            "or a balcony."
        ),
        ["Balcony", "Garden", "Parking"],
    )

    check(
        "Privacy is not room exclusion",
        extract_excluded_room_types(
            "accessible without passing through "
            "the bedroom."
        ),
        [],
    )

    # -----------------------------------------------------
    # Full prompt test
    # -----------------------------------------------------

    prompt = (
        "Design a single-storey north-facing "
        "2BHK house on a 40 by 50 feet plot. "
        "Include a living room measuring exactly "
        "15 by 16 feet in the north, "
        "a master bedroom measuring exactly "
        "12 by 14 feet in the southwest, "
        "and a common bedroom measuring exactly "
        "11 by 12 feet in the northwest. "
        "Provide an attached bathroom measuring "
        "5 by 8 feet for the master bedroom "
        "and a common bathroom measuring "
        "5 by 7 feet. "
        "Place a kitchen measuring exactly "
        "10 by 10 feet in the southeast. "
        "Include a dining room measuring "
        "approximately 10 by 12 feet "
        "near the kitchen. "
        "Do not include parking, garden or balcony."
    )

    result = extract_core_requirements(prompt)

    check(
        "Full prompt house type",
        result["house_type"],
        "2BHK",
    )

    check(
        "Full prompt facing",
        result["facing"],
        "north",
    )

    check(
        "Full prompt room count",
        len(result["rooms"]),
        7,
    )

    expected_rooms = [
        ("LivingRoom", 15, 16, "exact"),
        ("MasterRoom", 12, 14, "exact"),
        ("CommonRoom", 11, 12, "exact"),
        ("Bathroom", 5, 8, "exact"),
        ("Bathroom", 5, 7, "exact"),
        ("Kitchen", 10, 10, "exact"),
        ("DiningRoom", 10, 12, "preferred"),
    ]

    actual_rooms = []

    for room in result["rooms"]:

        dimensions = room.get("dimensions", {})

        actual_rooms.append((
            room["type"],
            dimensions.get("width"),
            dimensions.get("length"),
            dimensions.get("mode"),
        ))

    check(
        "Full prompt room dimensions",
        actual_rooms,
        expected_rooms,
    )

    check(
        "No clarification needed for core data",
        result["questions"],
        [],
    )

    check(
        "Incomplete parser cannot generate",
        result["ready_for_generation"],
        False,
    )

    print("\n" + "=" * 65)
    print("EXTRACTED CORE REQUIREMENTS")
    print("=" * 65)

    print(json.dumps(result, indent=4))

    print("\n" + "=" * 65)
    print("FINAL TEST SUMMARY")
    print("=" * 65)

    print("Passed:", passed)
    print("Failed:", failed)
    print("Total:", passed + failed)

    if failed:
        raise AssertionError(
            f"{failed} offline parser tests failed."
        )


if __name__ == "__main__":
    run_tests()
