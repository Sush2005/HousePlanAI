
from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    create_cp_sat_solver,
    add_all_plot_boundary_constraints,
    add_all_practical_dimension_constraints,
    add_global_non_overlap_constraint,
    initialize_spatial_zone_information,
    calculate_building_footprint_bounds,
    calculate_building_geometry_domains,
    create_building_footprint_variables,
    get_building_footprint_summary,
    extract_solved_building_footprint,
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


def make_context(
    case_name="Standard 2BHK",
    initialize_zones=True,
    create_footprint=True,
):

    context = build_geometry_model(
        get_case(case_name)
    )

    add_all_plot_boundary_constraints(context)

    add_all_practical_dimension_constraints(context)

    add_global_non_overlap_constraint(context)

    if initialize_zones:

        initialize_spatial_zone_information(
            context
        )

    if create_footprint:

        create_building_footprint_variables(
            context
        )

    return context


def expect_value_error(function):

    try:

        function()

    except ValueError:

        return

    raise AssertionError(
        "Expected ValueError was not raised."
    )


def solve(context):

    solver = create_cp_sat_solver()

    status = solver.solve(
        context["model"]
    )

    return solver, solver.status_name(status)


def fix_building(
    context,
    x,
    y,
    width,
    length,
):

    model = context["model"]

    variables = context["building_variables"]

    model.add(variables["x"] == x)

    model.add(variables["y"] == y)

    model.add(variables["width"] == width)

    model.add(variables["length"] == length)


print(
    "\n===== BUILDING FOOTPRINT "
    "VARIABLE TESTS ====="
)


# Test 1: Missing spatial zones

context = make_context(
    initialize_zones=False,
    create_footprint=False,
)

expect_value_error(
    lambda: create_building_footprint_variables(
        context
    )
)

print("Test 1: Missing zone initialization - PASS")


# Test 2: Standard building bounds

context = make_context(
    create_footprint=False
)

bounds = calculate_building_footprint_bounds(
    context
)

assert bounds["min_width"] == 120

assert bounds["min_length"] == 144

assert bounds["max_width"] == 360

assert bounds["max_length"] == 480

assert bounds["min_area"] == 468 * 144

assert bounds["max_area"] == 1200 * 144

print("Test 2: Standard building bounds - PASS")


# Test 3: Outdoor area reservation

context = make_context(
    "Multiple gardens",
    create_footprint=False,
)

bounds = calculate_building_footprint_bounds(
    context
)

assert bounds["min_area"] == 405 * 144

assert bounds["max_area"] == 1700 * 144

print("Test 3: Outdoor area reservation - PASS")


# Test 4: Building geometry domains

domains = calculate_building_geometry_domains(
    context,
    bounds,
)

assert len(domains) == 9

assert domains["x_end"][1] == 420

assert domains["y_end"][1] == 600

assert domains["area"] == [
    405 * 144,
    1700 * 144,
]

print("Test 4: Building geometry domains - PASS")


# Test 5: Variable creation

create_building_footprint_variables(context)

summary = get_building_footprint_summary(
    context
)

assert summary["geometry_variables"] == 9

assert summary["interval_variables"] == 2

assert summary["registered_constraints"] == 7

print("Test 5: Building variable creation - PASS")


# Test 6: Duplicate creation rejection

expect_value_error(
    lambda: create_building_footprint_variables(
        context
    )
)

print("Test 6: Duplicate creation rejection - PASS")


# Test 7: Separate interval lists

assert len(context["x_intervals"]) == 8

assert len(context["y_intervals"]) == 8

assert "x_interval" in context[
    "building_variables"
]

assert "y_interval" in context[
    "building_variables"
]

print("Test 7: Separate building intervals - PASS")


# Test 8: Dynamic building solution

context = make_context()

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

result = extract_solved_building_footprint(
    context,
    solver,
)

assert result["area_sqft"] >= 468

assert result["area_sqft"] <= 1200

print("Test 8: Dynamic footprint solving - PASS")


# Test 9: Building geometry equations

assert result["x_end"] == (
    result["x"] + result["width"]
)

assert result["y_end"] == (
    result["y"] + result["length"]
)

assert result["center_x2"] == (
    2 * result["x"] + result["width"]
)

assert result["center_y2"] == (
    2 * result["y"] + result["length"]
)

assert result["area"] == (
    result["width"] * result["length"]
)

print("Test 9: Building geometry equations - PASS")


# Test 10: Valid fixed building footprint

context = make_context()

fix_building(
    context,
    0, 0,
    240, 360,
)

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

result = extract_solved_building_footprint(
    context,
    solver,
)

assert result["width_ft"] == 20

assert result["length_ft"] == 30

assert result["area_sqft"] == 600

print("Test 10: Fixed footprint solving - PASS")


# Test 11: Insufficient building area

context = make_context()

fix_building(
    context,
    0, 0,
    120, 144,
)

solver, status = solve(context)

assert status == "INFEASIBLE"

print("Test 11: Insufficient footprint area - PASS")


# Test 12: Horizontal plot overflow

context = make_context()

fix_building(
    context,
    180, 0,
    240, 360,
)

solver, status = solve(context)

assert status == "INFEASIBLE"

print("Test 12: Horizontal overflow rejection - PASS")


# Test 13: Vertical plot overflow

context = make_context()

fix_building(
    context,
    0, 180,
    240, 360,
)

solver, status = solve(context)

assert status == "INFEASIBLE"

print("Test 13: Vertical overflow rejection - PASS")


# Test 14: Entire plot footprint with gardens

context = make_context("Multiple gardens")

fix_building(
    context,
    0, 0,
    420, 600,
)

solver, status = solve(context)

assert status == "INFEASIBLE"

print("Test 14: Outdoor area protection - PASS")


# Test 15: Exact plot footprint without outdoors

context = make_context()

fix_building(
    context,
    0, 0,
    360, 480,
)

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

print("Test 15: Indoor-only full footprint - PASS")


# Test 16: JSON serialization

result = extract_solved_building_footprint(
    context,
    solver,
)

summary = get_building_footprint_summary(
    context
)

json.dumps(result)

json.dumps(summary)

print("Test 16: JSON serialization - PASS")


# Test 17: Diverse footprint variables

print("\n--- Diverse footprint configurations ---")

for name, raw_spec, validator in VALID_CASES:

    diverse_context = make_context(name)

    diverse_solver, diverse_status = solve(
        diverse_context
    )

    assert diverse_status in (
        "OPTIMAL",
        "FEASIBLE",
    ), (name, diverse_status)

    footprint = extract_solved_building_footprint(
        diverse_context,
        diverse_solver,
    )

    bounds = diverse_context["building_bounds"]

    assert (
        bounds["min_area"]
        <= footprint["area"]
        <= bounds["max_area"]
    )

    assert footprint["x_end"] <= (
        diverse_context["plot"]["width"]
    )

    assert footprint["y_end"] <= (
        diverse_context["plot"]["length"]
    )

    print(
        f"  {name} | "
        f"Area: {footprint['area_sqft']:.2f} sqft | "
        f"{diverse_status} - PASS"
    )

print("Test 17: Diverse footprint solving - PASS")


# Final summary

context = make_context("Multiple gardens")

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

summary = get_building_footprint_summary(
    context
)

footprint = extract_solved_building_footprint(
    context,
    solver,
)

print("\n===== BUILDING FOOTPRINT SUMMARY =====")

print("Solver status:", status)

print(
    "Geometry variables:",
    summary["geometry_variables"],
)

print(
    "Interval variables:",
    summary["interval_variables"],
)

print(
    "Registered constraints:",
    summary["registered_constraints"],
)

print(
    "Minimum footprint area:",
    summary["minimum_area_sqft"],
    "sqft",
)

print(
    "Maximum footprint area:",
    summary["maximum_area_sqft"],
    "sqft",
)

print("\n===== SOLVED BUILDING FOOTPRINT =====")

print(
    "Position:",
    f"({footprint['x_ft']:.2f}, "
    f"{footprint['y_ft']:.2f}) ft",
)

print(
    "Dimensions:",
    f"{footprint['width_ft']:.2f} x "
    f"{footprint['length_ft']:.2f} ft",
)

print(
    "Footprint area:",
    f"{footprint['area_sqft']:.2f} sqft",
)

print(
    "\nAll building footprint variable tests passed!"
)
