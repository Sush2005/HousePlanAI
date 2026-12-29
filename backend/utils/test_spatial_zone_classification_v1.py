
from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    classify_room_spatial_zone,
    prepare_spatial_zone_groups,
    calculate_spatial_zone_area_summary,
    initialize_spatial_zone_information,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


def get_case(case_name):

    for name, raw_spec, validator in VALID_CASES:

        if name == case_name:

            return deepcopy(raw_spec)

    raise ValueError(
        f"Unknown case: {case_name}"
    )


def make_context(case_name="Standard 2BHK"):

    return build_geometry_model(
        get_case(case_name)
    )


def expect_value_error(function):

    try:

        function()

    except ValueError:

        return

    raise AssertionError(
        "Expected ValueError was not raised."
    )


print(
    "\n===== SPATIAL ZONE "
    "CLASSIFICATION TESTS ====="
)


# Test 1: Learned indoor room

context = make_context()

room = context["room_lookup"]["living_1"]

result = classify_room_spatial_zone(room)

assert result["zone"] == "indoor"

assert result["is_learned_room"]

assert not result["is_outdoor"]

print("Test 1: Learned indoor classification - PASS")


# Test 2: Architectural indoor room

context = make_context("Large 4BHK")

room = context["room_lookup"]["pooja_1"]

result = classify_room_spatial_zone(room)

assert result["zone"] == "indoor"

assert result["is_architectural_space"]

assert not result["is_learned_room"]

print("Test 2: Architectural indoor classification - PASS")


# Test 3: Garden classification

room = context["room_lookup"]["garden_1"]

result = classify_room_spatial_zone(room)

assert result["zone"] == "outdoor"

assert result["is_outdoor"]

print("Test 3: Garden classification - PASS")


# Test 4: Parking classification

room = context["room_lookup"]["parking_1"]

result = classify_room_spatial_zone(room)

assert result["zone"] == "outdoor"

print("Test 4: Parking classification - PASS")


# Test 5: Unsupported room type

room = deepcopy(
    context["room_lookup"]["living_1"]
)

room["type"] = "UnknownRoom"

expect_value_error(
    lambda: classify_room_spatial_zone(room)
)

print("Test 5: Unsupported type rejection - PASS")


# Test 6: Inconsistent classification

room = deepcopy(
    context["room_lookup"]["garden_1"]
)

room["is_outdoor_space"] = False

expect_value_error(
    lambda: classify_room_spatial_zone(room)
)

print("Test 6: Inconsistent classification - PASS")


# Test 7: House without outdoor spaces

context = make_context()

groups = prepare_spatial_zone_groups(
    context
)

assert groups["total_indoor_rooms"] == 6

assert groups["total_outdoor_rooms"] == 0

assert not groups["has_outdoor_spaces"]

print("Test 7: Indoor-only house - PASS")


# Test 8: Multiple outdoor spaces

context = make_context("Multiple gardens")

groups = prepare_spatial_zone_groups(
    context
)

assert groups["total_indoor_rooms"] == 6

assert groups["total_outdoor_rooms"] == 2

assert set(groups["outdoor_room_ids"]) == {
    "garden_1",
    "garden_2",
}

print("Test 8: Multiple outdoor spaces - PASS")


# Test 9: Large house classification

context = make_context("Large 4BHK")

groups = prepare_spatial_zone_groups(
    context
)

assert groups["total_rooms"] == 15

assert groups["total_indoor_rooms"] == 13

assert groups["total_outdoor_rooms"] == 2

assert "pooja_1" in groups["indoor_room_ids"]

print("Test 9: Large house classification - PASS")


# Test 10: Indoor-only minimum area

context = make_context()

groups = prepare_spatial_zone_groups(
    context
)

area = calculate_spatial_zone_area_summary(
    context,
    groups,
)

assert area["success"]

assert area["minimum_indoor_area_sqft"] == 468

assert area["minimum_outdoor_area_sqft"] == 0

print("Test 10: Indoor minimum area - PASS")


# Test 11: Multiple garden minimum areas

context = make_context("Multiple gardens")

groups = prepare_spatial_zone_groups(
    context
)

area = calculate_spatial_zone_area_summary(
    context,
    groups,
)

assert area["success"]

assert area["minimum_indoor_area_sqft"] == 405

assert area["minimum_outdoor_area_sqft"] == 50

assert area["total_minimum_area_sqft"] == 455

print("Test 11: Outdoor minimum area - PASS")


# Test 12: Maximum building footprint

assert area[
    "maximum_building_footprint_area_sqft"
] == 1700

print("Test 12: Maximum footprint area - PASS")


# Test 13: Explicit dimension override

context = make_context(
    "Explicit user override"
)

groups = prepare_spatial_zone_groups(
    context
)

area = calculate_spatial_zone_area_summary(
    context,
    groups,
)

assert area["minimum_indoor_area_sqft"] == 276

print("Test 13: Explicit override preservation - PASS")


# Test 14: Spatial zone initialization

context = make_context("Multiple gardens")

initialize_spatial_zone_information(
    context
)

assert "spatial_zones" in context

assert context["spatial_zones"][
    "total_outdoor_rooms"
] == 2

print("Test 14: Zone initialization - PASS")


# Test 15: Duplicate initialization

expect_value_error(
    lambda: initialize_spatial_zone_information(
        context
    )
)

print("Test 15: Duplicate initialization - PASS")


# Test 16: Model preservation

context = make_context()

before = len(
    context["model"].proto.constraints
)

initialize_spatial_zone_information(
    context
)

after = len(
    context["model"].proto.constraints
)

assert before == after

print("Test 16: Model preservation - PASS")


# Test 17: JSON serialization

json.dumps(context["spatial_zones"])

print("Test 17: JSON serialization - PASS")


# Test 18: Diverse zone classification

print("\n--- Diverse zone classification ---")

total_indoor = 0

total_outdoor = 0

for name, raw_spec, validator in VALID_CASES:

    diverse_context = build_geometry_model(
        deepcopy(raw_spec)
    )

    initialize_spatial_zone_information(
        diverse_context
    )

    zones = diverse_context["spatial_zones"]

    assert (
        zones["total_indoor_rooms"]
        + zones["total_outdoor_rooms"]
        == zones["total_rooms"]
    )

    assert zones["area_summary"]["success"]

    total_indoor += zones["total_indoor_rooms"]

    total_outdoor += zones["total_outdoor_rooms"]

    print(
        f"  {name} | "
        f"Indoor: {zones['total_indoor_rooms']} | "
        f"Outdoor: {zones['total_outdoor_rooms']} "
        f"- PASS"
    )

assert total_indoor + total_outdoor == 75

print("Test 18: Diverse classification - PASS")


# Final summary

context = make_context("Multiple gardens")

initialize_spatial_zone_information(
    context
)

zones = context["spatial_zones"]

area = zones["area_summary"]

print("\n===== SPATIAL ZONE SUMMARY =====")

print("Total rooms:", zones["total_rooms"])

print("Indoor rooms:", zones["indoor_room_ids"])

print("Outdoor rooms:", zones["outdoor_room_ids"])

print(
    "Minimum indoor area:",
    area["minimum_indoor_area_sqft"],
    "sqft",
)

print(
    "Minimum outdoor area:",
    area["minimum_outdoor_area_sqft"],
    "sqft",
)

print(
    "Maximum building footprint:",
    area["maximum_building_footprint_area_sqft"],
    "sqft",
)

print("\n===== DIVERSE CLASSIFICATION SUMMARY =====")

print("Total indoor spaces:", total_indoor)

print("Total outdoor spaces:", total_outdoor)

print("Total classified spaces:", total_indoor + total_outdoor)

print("\nAll spatial zone classification tests passed!")
