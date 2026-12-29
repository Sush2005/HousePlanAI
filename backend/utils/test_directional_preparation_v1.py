
from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    build_fundamental_geometry_model,
    classify_directional_relationship,
    validate_directional_prerequisites,
    validate_directional_relationship,
    prepare_directional_relationships,
    initialize_directional_information,
    get_directional_relationship_summary,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


# ==========================================
# Test helpers
# ==========================================

def get_case(case_name):

    for name, spec, validator in VALID_CASES:

        if name == case_name:

            return deepcopy(spec)

    raise ValueError(
        f"Unknown case: {case_name}"
    )


def make_context(
    case_name="Standard 2BHK",
):

    return build_fundamental_geometry_model(
        get_case(case_name)
    )


def expect_value_error(function, *args):

    try:

        function(*args)

    except ValueError:

        return

    raise AssertionError(
        "Expected ValueError was not raised."
    )


def make_relationship(
    relationship_type,
    source="kitchen_1",
    target="living_1",
    priority="hard",
    weight=None,
):

    return {
        "type": relationship_type,
        "source": source,
        "target": target,
        "priority": priority,
        "weight": weight,
    }


# ==========================================
# Main tests
# ==========================================

def main():

    print(
        "\n===== DIRECTIONAL PREPARATION "
        "TESTS ====="
    )

    # Test 1: Horizontal classification

    for relationship_type in (
        "left_of",
        "right_of",
    ):

        assert classify_directional_relationship(
            relationship_type
        ) == "horizontal"

    print(
        "Test 1: Horizontal classification - PASS"
    )


    # Test 2: Vertical classification

    for relationship_type in (
        "behind",
        "in_front_of",
    ):

        assert classify_directional_relationship(
            relationship_type
        ) == "vertical"

    print(
        "Test 2: Vertical classification - PASS"
    )


    # Test 3: Location classification

    assert classify_directional_relationship(
        "located_in"
    ) == "regional"

    assert classify_directional_relationship(
        "central"
    ) == "central"

    print(
        "Test 3: Location classification - PASS"
    )


    # Test 4: Non-directional relationships

    for relationship_type in (
        "near",
        "far_from",
        "between",
        "ordered_sequence",
        "connected",
        "access",
        "adjacent_to",
    ):

        assert classify_directional_relationship(
            relationship_type
        ) is None

    print(
        "Test 4: Non-directional classification "
        "- PASS"
    )


    # Test 5: Fundamental prerequisites

    context = make_context()

    assert validate_directional_prerequisites(
        context
    )

    print(
        "Test 5: Fundamental prerequisites - PASS"
    )


    # Test 6: Incomplete model rejection

    incomplete = build_geometry_model(
        get_case("Standard 2BHK")
    )

    expect_value_error(
        validate_directional_prerequisites,
        incomplete,
    )

    print(
        "Test 6: Incomplete model rejection - PASS"
    )


    # Test 7: Empty relationships

    context = make_context()

    initialize_directional_information(context)

    summary = get_directional_relationship_summary(
        context
    )

    assert summary["total_directional"] == 0

    assert summary["total_deferred"] == 0

    assert summary["total_relationships"] == 0

    print(
        "Test 7: Empty relationships - PASS"
    )


    # Test 8: Hard directional preparation

    context = make_context(
        "Mixed hard and soft constraints"
    )

    information = (
        initialize_directional_information(context)
    )

    assert len(
        information["hard"]["horizontal"]
    ) == 1

    relationship = information[
        "hard"
    ]["horizontal"][0]

    assert relationship["type"] == "left_of"

    assert relationship["source"] == "kitchen_1"

    assert relationship["target"] == "living_1"

    print(
        "Test 8: Hard directional preparation - PASS"
    )


    # Test 9: Deferred soft relationships

    deferred = information["deferred"]["soft"]

    assert len(deferred) == 2

    assert {
        relationship["type"]
        for relationship in deferred
    } == {"near", "far_from"}

    assert deferred[0]["distance"] == 60

    assert deferred[0]["weight"] == 8

    print(
        "Test 9: Deferred soft relationships - PASS"
    )


    # Test 10: Geographic normalization preservation

    context = make_context(
        "Geographic placement"
    )

    information = (
        initialize_directional_information(context)
    )

    regional = information["hard"]["regional"]

    assert len(regional) == 1

    assert regional[0]["source"] == "kitchen_1"

    assert regional[0]["location"] == "front_right"

    print(
        "Test 10: Geographic preservation - PASS"
    )


    # Test 11: Ordered sequence preservation

    context = make_context("Ordered sequence")

    information = (
        initialize_directional_information(context)
    )

    deferred = information["deferred"]["hard"]

    assert len(deferred) == 1

    assert deferred[0]["type"] == (
        "ordered_sequence"
    )

    assert deferred[0]["rooms"] == [
        "bathroom_1",
        "pooja_1",
        "kitchen_1",
        "dining_1",
    ]

    print(
        "Test 11: Ordered sequence preservation "
        "- PASS"
    )


    # Test 12: Between relationship preservation

    context = make_context("Between relationship")

    information = (
        initialize_directional_information(context)
    )

    deferred = information["deferred"]["hard"]

    assert len(deferred) == 1

    assert deferred[0]["type"] == "between"

    assert deferred[0]["axis"] == "horizontal"

    print(
        "Test 12: Between preservation - PASS"
    )


    # Test 13: Unknown source rejection

    context = make_context()

    relationship = make_relationship(
        "left_of",
        source="unknown_room",
    )

    expect_value_error(
        validate_directional_relationship,
        context,
        relationship,
        "hard",
    )

    print(
        "Test 13: Unknown source rejection - PASS"
    )


    # Test 14: Unknown target rejection

    relationship = make_relationship(
        "right_of",
        target="unknown_room",
    )

    expect_value_error(
        validate_directional_relationship,
        context,
        relationship,
        "hard",
    )

    print(
        "Test 14: Unknown target rejection - PASS"
    )


    # Test 15: Self-relationship rejection

    relationship = make_relationship(
        "behind",
        source="living_1",
        target="living_1",
    )

    expect_value_error(
        validate_directional_relationship,
        context,
        relationship,
        "hard",
    )

    print(
        "Test 15: Self-relationship rejection - PASS"
    )


    # Test 16: Invalid location rejection

    relationship = {
        "type": "located_in",
        "source": "living_1",
        "location": "unknown_location",
        "priority": "hard",
        "weight": None,
    }

    expect_value_error(
        validate_directional_relationship,
        context,
        relationship,
        "hard",
    )

    print(
        "Test 16: Invalid location rejection - PASS"
    )


    # Test 17: Soft directional preparation

    raw_spec = get_case("Standard 2BHK")

    raw_spec["relationships"] = [

        make_relationship(
            "right_of",
            source="master_1",
            priority="soft",
            weight=7,
        ),
    ]

    context = build_fundamental_geometry_model(
        raw_spec
    )

    information = (
        initialize_directional_information(context)
    )

    assert len(
        information["soft"]["horizontal"]
    ) == 1

    assert information[
        "soft"
    ]["horizontal"][0]["weight"] == 7

    assert not information["hard"]["horizontal"]

    print(
        "Test 17: Soft directional preparation - PASS"
    )


    # Test 18: Invalid soft weight

    relationship = make_relationship(
        "left_of",
        priority="soft",
        weight=11,
    )

    expect_value_error(
        validate_directional_relationship,
        context,
        relationship,
        "soft",
    )

    print(
        "Test 18: Invalid soft weight - PASS"
    )


    # Test 19: Priority mismatch

    relationship = make_relationship(
        "left_of",
        priority="hard",
    )

    expect_value_error(
        validate_directional_relationship,
        context,
        relationship,
        "soft",
    )

    print(
        "Test 19: Priority mismatch rejection - PASS"
    )


    # Test 20: Duplicate initialization

    expect_value_error(
        initialize_directional_information,
        context,
    )

    print(
        "Test 20: Duplicate initialization - PASS"
    )


    # Test 21: Original relationships preserved

    context = make_context(
        "Mixed hard and soft constraints"
    )

    original = deepcopy(
        context["prepared_inputs"]["relationships"]
    )

    information = (
        prepare_directional_relationships(context)
    )

    assert context[
        "prepared_inputs"
    ]["relationships"] == original

    information[
        "hard"
    ]["horizontal"][0]["source"] = "modified"

    assert context[
        "prepared_inputs"
    ]["relationships"] == original

    print(
        "Test 21: Input preservation - PASS"
    )


    # Test 22: No mathematical model changes

    context = make_context(
        "Mixed hard and soft constraints"
    )

    before_variables = len(
        context["model"].proto.variables
    )

    before_constraints = len(
        context["model"].proto.constraints
    )

    initialize_directional_information(context)

    assert len(
        context["model"].proto.variables
    ) == before_variables

    assert len(
        context["model"].proto.constraints
    ) == before_constraints

    print(
        "Test 22: Mathematical model preservation "
        "- PASS"
    )


    # Test 23: Directional summary

    summary = get_directional_relationship_summary(
        context
    )

    assert summary["total_hard_directional"] == 1

    assert summary["total_soft_directional"] == 0

    assert summary["total_deferred"] == 2

    assert summary["total_relationships"] == 3

    assert summary["has_hard_directional"]

    print(
        "Test 23: Directional summary - PASS"
    )


    # Test 24: JSON serialization

    json.dumps(summary)

    json.dumps(
        context["directional_information"]
    )

    print(
        "Test 24: JSON serialization - PASS"
    )


    # Test 25: Diverse configurations

    print(
        "\n--- Diverse directional preparation ---"
    )

    total_rooms = 0

    total_directional = 0

    total_deferred = 0

    total_relationships = 0

    for name, raw_spec, validator in VALID_CASES:

        context = build_fundamental_geometry_model(
            deepcopy(raw_spec)
        )

        initialize_directional_information(context)

        result = (
            get_directional_relationship_summary(
                context
            )
        )

        original = context[
            "prepared_inputs"
        ]["relationships"]

        expected_total = (
            len(original["hard"])
            + len(original["soft"])
        )

        assert result[
            "total_relationships"
        ] == expected_total

        total_rooms += len(context["room_ids"])

        total_directional += result[
            "total_directional"
        ]

        total_deferred += result["total_deferred"]

        total_relationships += expected_total

        print(
            f"  {name} | "
            f"Directional: "
            f"{result['total_directional']} | "
            f"Deferred: "
            f"{result['total_deferred']} - PASS"
        )

    assert (
        total_directional + total_deferred
        == total_relationships
    )

    print(
        "Test 25: Diverse configurations - PASS"
    )


    # Final summary

    print(
        "\n===== DIRECTIONAL PREPARATION SUMMARY ====="
    )

    print(json.dumps(summary, indent=4))

    print("\n===== DIVERSE SUMMARY =====")

    print("Configurations:", len(VALID_CASES))

    print("Total rooms:", total_rooms)

    print(
        "Directional relationships:",
        total_directional,
    )

    print(
        "Deferred relationships:",
        total_deferred,
    )

    print(
        "Total relationships:",
        total_relationships,
    )

    print(
        "All relationships preserved:",
        total_directional + total_deferred
        == total_relationships,
    )

    print(
        "\nAll directional preparation tests passed!"
    )


if __name__ == "__main__":

    main()
