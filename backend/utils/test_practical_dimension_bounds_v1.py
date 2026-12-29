
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    prepare_physical_dimension_limits,
    has_explicit_hard_dimension,
    calculate_effective_practical_bounds,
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


def get_room(context, room_id):

    return context["room_lookup"][room_id]


print("\n===== PRACTICAL DIMENSION BOUNDS TESTS =====")


# Test 1: Physical guideline conversion

context = build_geometry_model(
    get_case("Compact 1BHK")
)

living = get_room(context, "living_1")

limits = prepare_physical_dimension_limits(
    living
)

assert limits["min_width"] == 120
assert limits["max_width"] == 288
assert limits["min_length"] == 144
assert limits["max_length"] == 336

print("Test 1: Physical guideline conversion - PASS")


# Test 2: Default living room bounds

effective = calculate_effective_practical_bounds(
    living
)

assert effective["min_width"] == 120
assert effective["max_width"] == 240
assert effective["min_length"] == 144
assert effective["max_length"] == 336

print("Test 2: Default living room bounds - PASS")


# Test 3: Default master bedroom bounds

master = get_room(context, "master_1")

effective = calculate_effective_practical_bounds(
    master
)

assert effective["min_width"] == 120
assert effective["min_length"] == 132
assert effective["overridden_axes"] == []

print("Test 3: Default master bedroom bounds - PASS")


# Test 4: No explicit dimension requirement

assert not has_explicit_hard_dimension(
    living,
    "width",
)

assert not has_explicit_hard_dimension(
    living,
    "length",
)

print("Test 4: Default dimension detection - PASS")


# Test 5: Explicit hard dimensions

override_context = build_geometry_model(
    get_case("Explicit user override")
)

master = get_room(
    override_context,
    "master_1",
)

assert has_explicit_hard_dimension(
    master,
    "width",
)

assert has_explicit_hard_dimension(
    master,
    "length",
)

print("Test 5: Hard dimension detection - PASS")


# Test 6: Explicit override preservation

effective = calculate_effective_practical_bounds(
    master
)

assert effective["min_width"] == 96
assert effective["max_width"] == 96
assert effective["min_length"] == 120
assert effective["max_length"] == 120

assert effective["min_area"] == 11520
assert effective["max_area"] == 11520

print("Test 6: Explicit override preservation - PASS")


# Test 7: Override warnings

assert set(effective["overridden_axes"]) == {
    "width",
    "length",
}

assert len(effective["warnings"]) == 2

print("Test 7: Override warning generation - PASS")


# Test 8: Multiple garden support

garden_context = build_geometry_model(
    get_case("Multiple gardens")
)

for room_id in ["garden_1", "garden_2"]:

    garden = get_room(
        garden_context,
        room_id,
    )

    effective = (
        calculate_effective_practical_bounds(
            garden
        )
    )

    assert effective["min_width"] == 60
    assert effective["min_length"] == 60
    assert effective["max_width"] == 300
    assert effective["max_length"] == 360

print("Test 8: Multiple garden support - PASS")


# Test 9: Minimum practical area

effective = calculate_effective_practical_bounds(
    living
)

assert effective["min_area"] == 17280

print("Test 9: Minimum practical area - PASS")


# Test 10: Mandatory area conflict

invalid_room = deepcopy(living)

invalid_room["bounds"]["max_area"] = (
    50 * 144
)

try:

    calculate_effective_practical_bounds(
        invalid_room
    )

except ValueError as error:

    assert "area" in str(error).lower()

else:

    raise AssertionError(
        "Mandatory area conflict was not rejected."
    )

print("Test 10: Mandatory area conflict - PASS")


# Test 11: Narrow plot conflict

invalid_room = deepcopy(living)

invalid_room["bounds"]["max_width"] = 96

try:

    calculate_effective_practical_bounds(
        invalid_room
    )

except ValueError as error:

    assert "width" in str(error).lower()

else:

    raise AssertionError(
        "Narrow plot conflict was not rejected."
    )

print("Test 11: Narrow plot conflict - PASS")


# Test 12: Original bounds preservation

original = deepcopy(living)

calculate_effective_practical_bounds(living)

assert living == original

print("Test 12: Original bounds preservation - PASS")


# Test 13: Missing physical guidelines

invalid_room = deepcopy(living)

del invalid_room["bounds"]["physical_guidelines"]

try:

    calculate_effective_practical_bounds(
        invalid_room
    )

except ValueError:

    pass

else:

    raise AssertionError(
        "Missing guidelines were not rejected."
    )

print("Test 13: Missing guidelines rejection - PASS")


# Test 14: Soft dimension is not a hard override

soft_room = deepcopy(living)

soft_room["original_requirements"]["dimensions"] = {
    "width": 8.0,
    "mode": "preferred",
    "priority": "soft",
    "unit": "ft",
}

assert not has_explicit_hard_dimension(
    soft_room,
    "width",
)

effective = calculate_effective_practical_bounds(
    soft_room
)

assert effective["min_width"] == 120

print("Test 14: Soft dimension handling - PASS")


# Final summary

print("\n===== EFFECTIVE DIMENSION SUMMARY =====")

for room_id in context["room_ids"]:

    room = get_room(context, room_id)

    effective = (
        calculate_effective_practical_bounds(
            room
        )
    )

    print(
        f"{room_id} | "
        f"Width: "
        f"{effective['min_width'] / 12:.2f}"
        f"-{effective['max_width'] / 12:.2f} ft | "
        f"Length: "
        f"{effective['min_length'] / 12:.2f}"
        f"-{effective['max_length'] / 12:.2f} ft"
    )


print("\nAll practical dimension bounds tests passed!")
