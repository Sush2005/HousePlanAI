"""
Location Specification Consistency Tests
========================================

Tests reference-frame compatibility and
inclusive regional boundary validation.
"""

from copy import deepcopy
import json

from utils.architectural_spec_v2 import (
    validate_architectural_spec_v2,
    intersect_location_bounds,
    get_location_reference_frame,
)


# ============================================================
# 1. TEST HELPERS
# ============================================================

def make_spec(relationships=None):

    return {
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

        "house_type": "1BHK",

        "rooms": [
            {
                "id": "living_1",
                "type": "LivingRoom",
            },
            {
                "id": "master_1",
                "type": "MasterRoom",
            },
            {
                "id": "kitchen_1",
                "type": "Kitchen",
            },
            {
                "id": "bathroom_1",
                "type": "Bathroom",
            },
            {
                "id": "garden_1",
                "type": "Garden",
            },
            {
                "id": "parking_1",
                "type": "Parking",
            },
        ],

        "relationships": relationships or [],
    }


def located_in(
    source,
    location,
    priority="hard",
):

    return {
        "type": "located_in",
        "source": source,
        "location": location,
        "priority": priority,
    }


def central(source, priority="hard"):

    return {
        "type": "central",
        "source": source,
        "priority": priority,
    }


def validate(relationships):

    result = validate_architectural_spec_v2(
        make_spec(relationships)
    )

    assert result["validation"]["success"]

    return result["validation"]


def expect_rejection(relationships):

    try:

        validate(relationships)

    except ValueError as error:

        assert (
            "conflicting mandatory location"
            in str(error).lower()
        )

        return

    raise AssertionError(
        "Expected location conflict rejection."
    )


def passed(number, name):

    print(f"Test {number}: {name} - PASS")


# ============================================================
# 2. TEST EXECUTION
# ============================================================

def main():

    print(
        "\n===== LOCATION CONSISTENCY TESTS ====="
    )

    # Test 1: Empty requirements

    result = validate([])

    assert result["allowed_locations"] == {}
    assert result["building_central_rooms"] == []

    passed(1, "Empty location requirements")

    # Test 2: Indoor reference frame

    assert get_location_reference_frame(
        {"type": "LivingRoom"},
        {"type": "central"},
    ) == "building"

    passed(2, "Indoor reference frame")

    # Test 3: Outdoor reference frame

    assert get_location_reference_frame(
        {"type": "Garden"},
        {"type": "central"},
    ) == "plot"

    passed(3, "Outdoor reference frame")

    # Test 4: Indoor central only

    result = validate([
        central("living_1"),
    ])

    assert result["building_central_rooms"] == [
        "living_1"
    ]

    assert "living_1" not in (
        result["allowed_locations"]
    )

    passed(4, "Indoor central preservation")

    # Test 5: Outdoor central only

    result = validate([
        central("garden_1"),
    ])

    assert result["allowed_locations"][
        "garden_1"
    ] == ["center"]

    passed(5, "Outdoor central preservation")

    # Test 6: Indoor central and plot left

    result = validate([
        central("living_1"),
        located_in("living_1", "left"),
    ])

    assert "living_1" in (
        result["building_central_rooms"]
    )

    assert len(
        result["allowed_locations"]["living_1"]
    ) == 3

    passed(6, "Indoor central and plot left")

    # Test 7: Indoor central and rear right

    result = validate([
        central("living_1"),
        located_in("living_1", "rear_right"),
    ])

    assert result["allowed_locations"][
        "living_1"
    ] == ["rear_right"]

    passed(7, "Indoor central and rear right")

    # Test 8: Indoor central and plot center

    result = validate([
        central("living_1"),
        located_in("living_1", "center"),
    ])

    assert result["allowed_locations"][
        "living_1"
    ] == ["center"]

    passed(8, "Independent central requirements")

    # Test 9: Left and right contradiction

    expect_rejection([
        located_in("kitchen_1", "left"),
        located_in("kitchen_1", "right"),
    ])

    passed(9, "Left-right contradiction")

    # Test 10: Front and rear contradiction

    expect_rejection([
        located_in("kitchen_1", "front"),
        located_in("kitchen_1", "rear"),
    ])

    passed(10, "Front-rear contradiction")

    # Test 11: Compatible nested regions

    result = validate([
        located_in("kitchen_1", "rear"),
        located_in("kitchen_1", "rear_right"),
    ])

    assert result["allowed_locations"][
        "kitchen_1"
    ] == ["rear_right"]

    passed(11, "Compatible nested regions")

    # Test 12: Left-center shared boundary

    result = validate([
        located_in("kitchen_1", "left"),
        located_in("kitchen_1", "center"),
    ])

    bounds = result[
        "allowed_plot_region_bounds"
    ]["kitchen_1"]

    assert bounds["min_x"] == 1
    assert bounds["max_x"] == 1

    passed(12, "Left-center shared boundary")

    # Test 13: Right-center shared boundary

    result = validate([
        located_in("kitchen_1", "right"),
        located_in("kitchen_1", "center"),
    ])

    bounds = result[
        "allowed_plot_region_bounds"
    ]["kitchen_1"]

    assert bounds["min_x"] == 2
    assert bounds["max_x"] == 2

    passed(13, "Right-center shared boundary")

    # Test 14: Rear-center shared boundary

    result = validate([
        located_in("kitchen_1", "rear"),
        located_in("kitchen_1", "center"),
    ])

    bounds = result[
        "allowed_plot_region_bounds"
    ]["kitchen_1"]

    assert bounds["min_y"] == 1
    assert bounds["max_y"] == 1

    passed(14, "Rear-center shared boundary")

    # Test 15: Front-center shared boundary

    result = validate([
        located_in("kitchen_1", "front"),
        located_in("kitchen_1", "center"),
    ])

    bounds = result[
        "allowed_plot_region_bounds"
    ]["kitchen_1"]

    assert bounds["min_y"] == 2
    assert bounds["max_y"] == 2

    passed(15, "Front-center shared boundary")

    # Test 16: Corner-only intersection

    result = validate([
        located_in("kitchen_1", "rear_left"),
        located_in("kitchen_1", "center"),
    ])

    bounds = result[
        "allowed_plot_region_bounds"
    ]["kitchen_1"]

    assert bounds["min_x"] == bounds["max_x"] == 1
    assert bounds["min_y"] == bounds["max_y"] == 1

    passed(16, "Corner-only intersection")

    # Test 17: Outdoor central and left

    result = validate([
        central("garden_1"),
        located_in("garden_1", "left"),
    ])

    bounds = result[
        "allowed_plot_region_bounds"
    ]["garden_1"]

    assert bounds["min_x"] == bounds["max_x"] == 1

    passed(17, "Outdoor central boundary")

    # Test 18: Outdoor central contradiction

    expect_rejection([
        central("garden_1"),
        located_in("garden_1", "left"),
        located_in("garden_1", "right"),
    ])

    passed(18, "Outdoor central contradiction")

    # Test 19: Soft conflicting preference

    result = validate([
        located_in("kitchen_1", "left"),
        located_in(
            "kitchen_1",
            "right",
            priority="soft",
        ),
    ])

    assert result["hard_relationship_count"] == 1
    assert result["soft_relationship_count"] == 1

    passed(19, "Soft preference flexibility")

    # Test 20: Soft central preference

    result = validate([
        central("living_1", priority="soft"),
    ])

    assert result["building_central_rooms"] == []
    assert result["allowed_locations"] == {}

    passed(20, "Soft central preference")

    # Test 21: Geographic normalization

    result = validate([
        located_in("kitchen_1", "northeast"),
    ])

    assert result["allowed_locations"][
        "kitchen_1"
    ] == ["front_right"]

    passed(21, "Geographic normalization")

    # Test 22: Ordered sequence location

    result = validate([
        {
            "type": "ordered_sequence",
            "rooms": [
                "bathroom_1",
                "kitchen_1",
            ],
            "direction": "left_to_right",
            "location": "rear",
            "priority": "hard",
        }
    ])

    assert len(
        result["allowed_locations"]["kitchen_1"]
    ) == 3

    assert len(
        result["allowed_locations"]["bathroom_1"]
    ) == 3

    passed(22, "Ordered sequence location")

    # Test 23: Ordered sequence contradiction

    expect_rejection([
        {
            "type": "ordered_sequence",
            "rooms": [
                "bathroom_1",
                "kitchen_1",
            ],
            "direction": "left_to_right",
            "location": "rear",
            "priority": "hard",
        },
        located_in("kitchen_1", "front"),
    ])

    passed(23, "Ordered sequence contradiction")

    # Test 24: Relationship order independence

    relationships = [
        central("living_1"),
        located_in("living_1", "left"),
        located_in("living_1", "center"),
    ]

    first = validate(relationships)

    second = validate(relationships[::-1])

    assert first == second

    passed(24, "Relationship order independence")

    # Test 25: Input preservation

    spec = make_spec(relationships)

    original = deepcopy(spec)

    validate_architectural_spec_v2(spec)

    assert spec == original

    passed(25, "Input preservation")

    # Test 26: JSON serialization

    json.dumps(first)

    passed(26, "JSON serialization")

    # Test 27: Exact interval intersection

    assert intersect_location_bounds(
        (0, 1, 0, 3),
        (1, 2, 1, 2),
    ) == (1, 1, 1, 2)

    passed(27, "Inclusive interval intersection")

    # Test 28: Disjoint interval rejection

    assert intersect_location_bounds(
        (0, 1, 0, 3),
        (2, 3, 0, 3),
    ) is None

    passed(28, "Disjoint interval rejection")

    print(
        "\n===== LOCATION VALIDATION SUMMARY ====="
    )

    print(json.dumps({
        "allowed_locations":
            first["allowed_locations"],

        "allowed_plot_region_bounds":
            first["allowed_plot_region_bounds"],

        "building_central_rooms":
            first["building_central_rooms"],
    }, indent=4))

    print("\nTests passed: 28")

    print(
        "\nAll location consistency tests passed!"
    )


if __name__ == "__main__":

    main()