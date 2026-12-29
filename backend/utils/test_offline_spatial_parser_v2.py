
import json

from utils.offline_house_parser_v2 import (
    extract_spatial_requirements,
)


PROMPT = (
    "Design a single-storey north-facing 2BHK "
    "house on a 40 by 50 feet plot. "
    "Include a living room measuring exactly "
    "15 by 16 feet in the northern region, "
    "a master bedroom measuring exactly "
    "12 by 14 feet in the southwest region, "
    "and a common bedroom measuring exactly "
    "11 by 12 feet in the northwest region. "
    "Provide an attached bathroom measuring "
    "5 by 8 feet for the master bedroom "
    "and a common bathroom measuring "
    "5 by 7 feet. "
    "Place a kitchen measuring exactly "
    "10 by 10 feet in the southeast region. "
    "Include a dining room measuring "
    "approximately 10 by 12 feet "
    "near the kitchen. "
    "The common bathroom must be accessible "
    "without passing through either bedroom. "
    "The attached bathroom must be accessible "
    "exclusively from the master bedroom. "
    "The main entrance should be on the "
    "northern side of the building and open "
    "directly into the living room. "
    "Preserve bedroom privacy and minimize "
    "unused indoor space. "
    "Do not include parking, garden or balcony."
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
    print("OFFLINE SPATIAL PARSER V2")
    print("=" * 65)

    result = extract_spatial_requirements(
        PROMPT
    )

    spec = result["specification"]

    rooms = {
        room["id"]: room
        for room in spec["rooms"]
    }

    relationships = spec["relationships"]

    locations = {
        rel["source"]: rel["location"]
        for rel in relationships
        if rel["type"] == "located_in"
    }

    check(
        "Seven rooms preserved",
        len(rooms),
        7,
    )

    check(
        "Living room north",
        locations.get("living_1"),
        "north",
    )

    check(
        "Master bedroom southwest",
        locations.get("master_1"),
        "southwest",
    )

    check(
        "Common bedroom northwest",
        locations.get("bedroom_1"),
        "northwest",
    )

    check(
        "Kitchen southeast",
        locations.get("kitchen_1"),
        "southeast",
    )

    check(
        "Four regional relationships",
        len(locations),
        4,
    )

    near_relationships = [
        rel
        for rel in relationships
        if rel["type"] == "near"
    ]

    check(
        "Dining near kitchen",
        near_relationships,
        [{
            "type": "near",
            "source": "dining_1",
            "target": "kitchen_1",
            "priority": "soft",
            "weight": 5,
        }],
    )

    check(
        "Attached bathroom owner",
        rooms["bathroom_1"].get("attached_to"),
        "master_1",
    )

    check(
        "Common bathroom remains separate",
        rooms["bathroom_2"].get("attached_to"),
        None,
    )

    check(
        "Total spatial relationships",
        len(relationships),
        5,
    )

    check(
        "No clarification required",
        result["questions"],
        [],
    )

    preferences = result[
        "architectural_preferences"
    ]

    check(
        "North-facing entrance",
        preferences["main_entrance"]["direction"],
        "north",
    )

    check(
        "Entrance into living room",
        preferences["main_entrance"]["opens_into"],
        "LivingRoom",
    )

    check(
        "Bedroom privacy",
        preferences["preserve_bedroom_privacy"],
        True,
    )

    check(
        "Public bathroom accessibility",
        preferences["common_bathroom_public_access"],
        True,
    )

    check(
        "Exclusive attached bathroom access",
        preferences[
            "attached_bathroom_exclusive_access"
        ],
        True,
    )

    check(
        "Minimize unused space",
        preferences["minimize_unused_space"],
        True,
    )

    # -----------------------------------------------------
    # Additional relationship tests
    # -----------------------------------------------------

    examples = [
        (
            "Garden left of parking",
            "Include a garden to the left of parking.",
            "left_of",
        ),
        (
            "Kitchen behind living",
            "Include a kitchen behind the living room.",
            "behind",
        ),
        (
            "Dining adjacent to kitchen",
            "Include a dining room adjacent to kitchen.",
            "adjacent_to",
        ),
        (
            "Bedroom far from kitchen",
            "Include a bedroom far from kitchen.",
            "far_from",
        ),
        (
            "Dining connected to living",
            "Include a dining room connected to "
            "the living room.",
            "connected",
        ),
    ]

    for name, description, relation_type in examples:

        prompt = (
            "Design a house on a 40 by 50 feet plot. "
            "Include a living room, a bedroom, "
            "a kitchen, a dining room, "
            "a garden and parking. "
            + description
        )

        # These tests isolate relationship extraction
        # from repeated room declaration handling.

        from utils.offline_house_parser_v2 import (
            extract_core_requirements,
            extract_binary_relationships,
        )

        core = extract_core_requirements(
            "Design a house on a 40 by 50 feet plot. "
            "Include a living room, a bedroom, "
            "a kitchen, a dining room, "
            "a garden and parking."
        )

        core["normalized_prompt"] = (
            description.lower()
        )

        extracted, questions = (
            extract_binary_relationships(core)
        )

        check(
            name,
            any(
                rel["type"] == relation_type
                for rel in extracted
            ),
            True,
        )

    check(
        "Generation remains disabled",
        result["ready_for_generation"],
        False,
    )

    print("\n" + "=" * 65)
    print("EXTRACTED ARCHITECTURAL SPECIFICATION")
    print("=" * 65)

    print(json.dumps(spec, indent=4))

    print("\nARCHITECTURAL PREFERENCES")
    print(json.dumps(preferences, indent=4))

    print("\n" + "=" * 65)
    print("FINAL TEST SUMMARY")
    print("=" * 65)

    print("Passed:", passed)
    print("Failed:", failed)
    print("Total:", passed + failed)

    if failed:
        raise AssertionError(
            f"{failed} spatial parser tests failed."
        )


if __name__ == "__main__":
    run_tests()
