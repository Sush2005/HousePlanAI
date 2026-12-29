
from utils.architectural_spec_v2 import (
    normalize_room_spec,
)

from utils.spatial_constraint_solver_v1 import (
    load_room_geometry_priors,
    load_room_physical_priors,
    prepare_solver_plot,
    prepare_room_dimension_bounds,
    exact_feet_to_solver_units,
    exact_sqft_to_solver_area,
)


print("\n===== ROOM DIMENSION BOUND TESTS =====")


geometry_priors = load_room_geometry_priors()

physical_priors = load_room_physical_priors()

plot = prepare_solver_plot({
    "width": 40,
    "length": 60,
    "unit": "ft",
})


def get_bounds(
    room_type,
    dimensions=None,
    area=None,
    size="medium",
):

    raw_room = {
        "id": "test_room",
        "type": room_type,
        "size": size,
    }

    if dimensions is not None:

        raw_room["dimensions"] = dimensions

    if area is not None:

        raw_room["area"] = area

    room = normalize_room_spec(raw_room)

    return prepare_room_dimension_bounds(
        room,
        plot,
        geometry_priors,
        physical_priors,
    )


def expect_value_error(function):

    try:

        function()

    except ValueError:

        return

    raise AssertionError(
        "Expected ValueError was not raised."
    )


# Test 1: Default dimension preferences

default = get_bounds("MasterRoom")

assert default["preferred_width"] == 120

assert default["preferred_length"] == 163

assert default["max_width"] == 480

assert default["max_length"] == 720

print("Test 1: Default preferences - PASS")


# Test 2: Exact room dimensions

master = get_bounds(
    "MasterRoom",
    dimensions={
        "width": 12,
        "length": 14,
        "unit": "ft",
        "mode": "exact",
    },
)

assert master["min_width"] == 144

assert master["max_width"] == 144

assert master["min_length"] == 168

assert master["max_length"] == 168

assert master["min_area"] == 24192

assert master["max_area"] == 24192

print("Test 2: Exact dimensions - PASS")


# Test 3: Minimum width

kitchen = get_bounds(
    "Kitchen",
    dimensions={
        "width": 9,
        "unit": "ft",
        "mode": "minimum",
    },
)

assert kitchen["min_width"] == 108

assert kitchen["preferred_width"] >= 108

print("Test 3: Minimum width - PASS")


# Test 4: Maximum dimensions

bathroom = get_bounds(
    "Bathroom",
    dimensions={
        "width": 6,
        "length": 8,
        "unit": "ft",
        "mode": "maximum",
    },
)

assert bathroom["max_width"] == 72

assert bathroom["max_length"] == 96

assert bathroom["max_area"] == 6912

print("Test 4: Maximum dimensions - PASS")


# Test 5: Preferred width

living = get_bounds(
    "LivingRoom",
    dimensions={
        "width": 18,
        "unit": "ft",
        "mode": "preferred",
        "weight": 8,
    },
)

assert living["preferred_width"] == 216

assert living["min_width"] < 216

assert living["max_width"] > 216

assert living["soft_constraints"][0] == {
    "quantity": "width",
    "mode": "preferred",
    "target": 216,
    "weight": 8,
}

print("Test 5: Preferred dimensions - PASS")


# Test 6: Minimum garden area

garden = get_bounds(
    "Garden",
    area={
        "value": 120,
        "unit": "sqft",
        "mode": "minimum",
    },
)

assert garden["min_area"] == 17280

print("Test 6: Minimum garden area - PASS")


# Test 7: Maximum bathroom area

bathroom = get_bounds(
    "Bathroom",
    area={
        "value": 60,
        "unit": "sqft",
        "mode": "maximum",
    },
)

assert bathroom["max_area"] == 8640

print("Test 7: Maximum bathroom area - PASS")


# Test 8: Exact room area

storage = get_bounds(
    "Storage",
    area={
        "value": 40,
        "unit": "sqft",
        "mode": "exact",
    },
)

assert storage["min_area"] == 5760

assert storage["max_area"] == 5760

print("Test 8: Exact room area - PASS")


# Test 9: Preferred area

garden = get_bounds(
    "Garden",
    area={
        "value": 150,
        "unit": "sqft",
        "mode": "preferred",
        "weight": 7,
    },
)

assert garden["soft_constraints"][0] == {
    "quantity": "area",
    "mode": "preferred",
    "target": 21600,
    "weight": 7,
}

print("Test 9: Preferred area - PASS")


# Test 10: Decimal minimum rounding

kitchen = get_bounds(
    "Kitchen",
    dimensions={
        "width": 10.1,
        "unit": "ft",
        "mode": "minimum",
    },
)

assert kitchen["min_width"] == 122

print("Test 10: Minimum rounding - PASS")


# Test 11: Decimal maximum rounding

kitchen = get_bounds(
    "Kitchen",
    dimensions={
        "width": 10.1,
        "unit": "ft",
        "mode": "maximum",
    },
)

assert kitchen["max_width"] == 121

print("Test 11: Maximum rounding - PASS")


# Test 12: Representable exact dimensions

assert exact_feet_to_solver_units(12.5) == 150

assert exact_feet_to_solver_units(14.25) == 171

assert exact_sqft_to_solver_area(120.5) == 17352

print("Test 12: Exact decimal conversion - PASS")


# Test 13: Non-representable exact dimension

expect_value_error(
    lambda: exact_feet_to_solver_units(10.1)
)

print("Test 13: Exact resolution validation - PASS")


# Test 14: Room larger than plot

expect_value_error(
    lambda: get_bounds(
        "MasterRoom",
        dimensions={
            "width": 50,
            "unit": "ft",
            "mode": "exact",
        },
    )
)

print("Test 14: Plot dimension conflict - PASS")


# Test 15: Conflicting dimensions and area

expect_value_error(
    lambda: get_bounds(
        "MasterRoom",
        dimensions={
            "width": 12,
            "length": 14,
            "unit": "ft",
            "mode": "exact",
        },
        area={
            "value": 200,
            "unit": "sqft",
            "mode": "minimum",
        },
    )
)

print("Test 15: Dimension-area conflict - PASS")


# Test 16: Area-based dimension tightening

room = get_bounds(
    "Garden",
    dimensions={
        "width": 10,
        "unit": "ft",
        "mode": "maximum",
    },
    area={
        "value": 120,
        "unit": "sqft",
        "mode": "minimum",
    },
)

assert room["max_width"] == 120

assert room["min_length"] >= 144

print("Test 16: Area-based tightening - PASS")


# Test 17: User overrides physical preferences

room = get_bounds(
    "MasterRoom",
    dimensions={
        "width": 8,
        "length": 10,
        "unit": "ft",
        "mode": "exact",
    },
)

assert room["min_width"] == 96

assert room["max_width"] == 96

assert room["preferred_width"] == 96

print("Test 17: Explicit user override - PASS")


# Test 18: Soft minimum dimension

room = get_bounds(
    "Kitchen",
    dimensions={
        "width": 12,
        "unit": "ft",
        "mode": "minimum",
        "priority": "soft",
        "weight": 6,
    },
)

assert room["min_width"] < 144

assert room["soft_constraints"][0] == {
    "quantity": "width",
    "mode": "minimum",
    "target": 144,
    "weight": 6,
}

print("Test 18: Soft minimum dimension - PASS")


print("\nAll room dimension bound tests passed!")
