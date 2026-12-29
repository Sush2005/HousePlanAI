
import math

from utils.spatial_constraint_solver_v1 import (
    SOLVER_VERSION,
    SOLVER_UNIT,
    INCHES_PER_FOOT,
    feet_to_solver_units,
    solver_units_to_feet,
    sqft_to_solver_area,
    solver_area_to_sqft,
    prepare_solver_plot,
)


print("\n===== SOLVER FOUNDATION TESTS =====")


# ==========================================
# Test 1: Solver configuration
# ==========================================

assert SOLVER_VERSION == "1.0"

assert SOLVER_UNIT == "inch"

assert INCHES_PER_FOOT == 12

print("Test 1: Solver configuration - PASS")


# ==========================================
# Test 2: Whole-foot conversion
# ==========================================

assert feet_to_solver_units(1) == 12

assert feet_to_solver_units(12) == 144

assert feet_to_solver_units(40) == 480

print("Test 2: Whole-foot conversion - PASS")


# ==========================================
# Test 3: Decimal-foot conversion
# ==========================================

assert feet_to_solver_units(12.5) == 150

assert feet_to_solver_units(14.25) == 171

assert feet_to_solver_units(0.5) == 6

print("Test 3: Decimal-foot conversion - PASS")


# ==========================================
# Test 4: Rounding modes
# ==========================================

assert feet_to_solver_units(
    10.1, "floor"
) == 121

assert feet_to_solver_units(
    10.1, "nearest"
) == 121

assert feet_to_solver_units(
    10.1, "ceil"
) == 122

print("Test 4: Rounding modes - PASS")


# ==========================================
# Test 5: Reverse conversion
# ==========================================

assert solver_units_to_feet(150) == 12.5

assert solver_units_to_feet(171) == 14.25

assert solver_units_to_feet(480) == 40

print("Test 5: Reverse conversion - PASS")


# ==========================================
# Test 6: Area conversion
# ==========================================

assert sqft_to_solver_area(1) == 144

assert sqft_to_solver_area(120) == 17280

assert sqft_to_solver_area(168) == 24192

assert solver_area_to_sqft(24192) == 168

print("Test 6: Area conversion - PASS")


# ==========================================
# Test 7: Area rounding
# ==========================================

assert sqft_to_solver_area(
    10.01, "ceil"
) == 1442

assert sqft_to_solver_area(
    10.01, "floor"
) == 1441

print("Test 7: Area rounding - PASS")


# ==========================================
# Test 8: Plot preparation
# ==========================================

plot = {
    "width": 40,
    "length": 60,
    "unit": "ft",
    "facing": "east",
}

solver_plot = prepare_solver_plot(plot)

assert solver_plot["width"] == 480

assert solver_plot["length"] == 720

assert solver_plot["area"] == 345600

assert solver_plot["area_sqft"] == 2400

assert solver_plot["facing"] == "east"

print("Test 8: Plot preparation - PASS")


# ==========================================
# Test 9: Decimal plot boundaries
# ==========================================

decimal_plot = prepare_solver_plot({
    "width": 30.1,
    "length": 40.1,
    "unit": "ft",
})

assert decimal_plot["width"] == 361

assert decimal_plot["length"] == 481

assert (
    solver_units_to_feet(decimal_plot["width"])
    <= 30.1
)

assert (
    solver_units_to_feet(decimal_plot["length"])
    <= 40.1
)

print("Test 9: Decimal plot boundaries - PASS")


# ==========================================
# Test 10: Invalid measurements
# ==========================================

invalid_values = [
    -5,
    True,
    "12",
    None,
    float("inf"),
    float("nan"),
]

for value in invalid_values:

    try:

        feet_to_solver_units(value)

    except ValueError:

        pass

    else:

        raise AssertionError(
            f"Invalid measurement accepted: {value}"
        )

print("Test 10: Invalid measurements - PASS")


# ==========================================
# Test 11: Invalid rounding mode
# ==========================================

try:

    feet_to_solver_units(
        12,
        rounding="invalid",
    )

except ValueError:

    pass

else:

    raise AssertionError(
        "Invalid rounding mode accepted."
    )

print("Test 11: Invalid rounding mode - PASS")


# ==========================================
# Test 12: Invalid plot specifications
# ==========================================

invalid_plots = [
    {
        "width": 30,
        "length": 40,
        "unit": "m",
    },
    {
        "width": 0,
        "length": 40,
        "unit": "ft",
    },
    {
        "width": -30,
        "length": 40,
        "unit": "ft",
    },
]

for plot in invalid_plots:

    try:

        prepare_solver_plot(plot)

    except ValueError:

        pass

    else:

        raise AssertionError(
            f"Invalid plot accepted: {plot}"
        )

print("Test 12: Invalid plot specifications - PASS")


print("\nAll solver foundation tests passed!")
