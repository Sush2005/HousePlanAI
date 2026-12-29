
import math

from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    load_room_geometry_priors,
    load_room_physical_priors,
    validate_room_geometry_priors,
    validate_room_physical_priors,
    prepare_solver_plot,
    get_room_dimension_prior,
)


print("\n===== ROOM DIMENSION PRIOR TESTS =====")


# Test 1: Load existing dataset priors

geometry_priors = load_room_geometry_priors()

assert len(geometry_priors) == 8

assert "Balcony" in geometry_priors

print("Test 1: Dataset prior loading - PASS")


# Test 2: Load physical priors

physical_priors = load_room_physical_priors()

assert len(physical_priors) == 10

assert "Garden" in physical_priors

assert "Balcony" not in physical_priors

print("Test 2: Physical prior loading - PASS")


# Prepare plot

plot = prepare_solver_plot({
    "width": 40,
    "length": 60,
    "unit": "ft",
})


def get_prior(room_type, size=None):

    return get_room_dimension_prior(
        {
            "id": "test_room",
            "type": room_type,
            "size": size,
        },
        plot,
        geometry_priors,
        physical_priors,
    )


# Test 3: Master bedroom prior

master = get_prior(
    "MasterRoom",
    "medium",
)

assert math.isclose(
    master["raw_width_ft"],
    7.5,
)

assert master["preferred_width_ft"] == 10

assert master["preferred_width"] == 120

assert master["preferred_length"] == 163

print("Test 3: Master bedroom prior - PASS")


# Test 4: Size preferences

small = get_prior("LivingRoom", "small")

medium = get_prior("LivingRoom", "medium")

large = get_prior("LivingRoom", "large")

assert (
    small["preferred_width"]
    <= medium["preferred_width"]
    <= large["preferred_width"]
)

assert (
    small["preferred_length"]
    <= medium["preferred_length"]
    <= large["preferred_length"]
)

print("Test 4: Size preferences - PASS")


# Test 5: Default room size

default = get_prior("Kitchen")

explicit = get_prior("Kitchen", "medium")

assert default["size"] == "medium"

assert default == explicit

print("Test 5: Default room size - PASS")


# Test 6: Kitchen physical adjustment

kitchen = get_prior("Kitchen")

assert math.isclose(
    kitchen["raw_width_ft"],
    5.312,
)

assert kitchen["preferred_width_ft"] == 7

assert kitchen["preferred_length_ft"] == 8

print("Test 6: Kitchen physical adjustment - PASS")


# Test 7: Garden prior

garden = get_prior("Garden", "medium")

assert garden["source"] == "physical_priors"

assert garden["sample_count"] is None

assert garden["preferred_width_ft"] == 15

assert garden["preferred_length_ft"] == 17.5

print("Test 7: Garden prior - PASS")


# Test 8: Parking prior

parking = get_prior("Parking", "small")

assert parking["preferred_width_ft"] == 9

assert parking["preferred_length_ft"] == 16

assert parking["preferred_area_sqft"] == 144

print("Test 8: Parking prior - PASS")


# Test 9: Pooja room prior

pooja = get_prior("PoojaRoom", "small")

assert pooja["preferred_width_ft"] == 3

assert pooja["preferred_length_ft"] == 4

print("Test 9: Pooja room prior - PASS")


# Test 10: Low dataset sample warning

dining = get_prior("DiningRoom")

storage = get_prior("Storage")

assert dining["sample_count"] == 62

assert storage["sample_count"] == 147

assert len(dining["warnings"]) > 0

assert len(storage["warnings"]) > 0

assert len(master["warnings"]) == 0

print("Test 10: Low sample warnings - PASS")


# Test 11: Invalid percentile ordering

invalid = deepcopy(geometry_priors)

invalid["MasterRoom"]["w_p25"] = 0.9

try:

    validate_room_geometry_priors(invalid)

except ValueError:

    pass

else:

    raise AssertionError(
        "Invalid percentile ordering accepted."
    )

print("Test 11: Invalid percentile ordering - PASS")


# Test 12: Invalid physical guidelines

invalid = deepcopy(physical_priors)

invalid["Kitchen"]["min_width_ft"] = 30

try:

    validate_room_physical_priors(invalid)

except ValueError:

    pass

else:

    raise AssertionError(
        "Invalid physical guidelines accepted."
    )

print("Test 12: Invalid physical guidelines - PASS")


# Test 13: Restricted balcony

try:

    get_prior("Balcony")

except ValueError:

    pass

else:

    raise AssertionError(
        "Balcony accepted by ground-floor solver."
    )

print("Test 13: Restricted balcony - PASS")


# Test 14: Plot-aware target limits

small_plot = prepare_solver_plot({
    "width": 8,
    "length": 10,
    "unit": "ft",
})

limited = get_room_dimension_prior(
    {
        "id": "living_1",
        "type": "LivingRoom",
        "size": "large",
    },
    small_plot,
    geometry_priors,
    physical_priors,
)

assert limited["preferred_width"] <= 96

assert limited["preferred_length"] <= 120

print("Test 14: Plot-aware target limits - PASS")


# Test 15: All supported room types

for room_type in physical_priors:

    prior = get_prior(room_type)

    assert prior["preferred_width"] > 0

    assert prior["preferred_length"] > 0

    assert prior["preferred_area"] == (
        prior["preferred_width"]
        * prior["preferred_length"]
    )

print("Test 15: All supported room types - PASS")


# Display generated preferences

print("\n===== GENERATED ROOM PREFERENCES =====")

for room_type in physical_priors:

    prior = get_prior(room_type)

    width = prior["preferred_width"] / 12

    length = prior["preferred_length"] / 12

    print(
        f"{room_type}: "
        f"{width:.2f} x {length:.2f} ft | "
        f"{prior['preferred_area_sqft']:.2f} sqft"
    )

    for warning in prior["warnings"]:

        print("  Warning:", warning)


print("\nAll room dimension prior tests passed!")
