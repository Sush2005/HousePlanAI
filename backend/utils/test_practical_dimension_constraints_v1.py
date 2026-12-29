
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    create_cp_sat_solver,
    add_all_plot_boundary_constraints,
    add_room_practical_dimension_constraints,
    add_all_practical_dimension_constraints,
    get_practical_dimension_summary,
    validate_practical_dimension_prerequisites,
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
    apply_constraints=True,
):

    context = build_geometry_model(
        get_case(case_name)
    )

    add_all_plot_boundary_constraints(
        context
    )

    if apply_constraints:

        add_all_practical_dimension_constraints(
            context
        )

    return context


def solve(context):

    solver = create_cp_sat_solver()

    status = solver.solve(
        context["model"]
    )

    return solver, solver.status_name(status)


def expect_value_error(function):

    try:

        function()

    except ValueError:

        return

    raise AssertionError(
        "Expected ValueError was not raised."
    )


print(
    "\n===== PRACTICAL DIMENSION "
    "CONSTRAINT TESTS ====="
)


# Test 1: Constraint prerequisites

context = make_context(
    apply_constraints=False
)

bounds = (
    validate_practical_dimension_prerequisites(
        context
    )
)

assert len(bounds) == len(
    context["room_ids"]
)

print("Test 1: Constraint prerequisites - PASS")


# Test 2: Individual room constraints

before = len(
    context["constraint_registry"]
)

add_room_practical_dimension_constraints(
    context,
    "living_1",
)

after = len(
    context["constraint_registry"]
)

assert after - before == 4

print("Test 2: Individual room constraints - PASS")


# Test 3: Duplicate individual constraints

expect_value_error(
    lambda: add_room_practical_dimension_constraints(
        context,
        "living_1",
    )
)

print("Test 3: Duplicate rejection - PASS")


# Test 4: Unknown room rejection

expect_value_error(
    lambda: add_room_practical_dimension_constraints(
        context,
        "unknown_room",
    )
)

print("Test 4: Unknown room rejection - PASS")


# Test 5: All room constraints

context = make_context()

summary = get_practical_dimension_summary(
    context
)

assert summary["all_rooms_covered"]

assert summary["total_practical_constraints"] == (
    len(context["room_ids"]) * 4
)

print("Test 5: All room constraints - PASS")


# Test 6: Repeated initialization

expect_value_error(
    lambda: add_all_practical_dimension_constraints(
        context
    )
)

print("Test 6: Repeated initialization - PASS")


# Test 7: Actual practical dimension solving

solver, status = solve(context)

assert status in (
    "OPTIMAL",
    "FEASIBLE",
)

for room_id in context["room_ids"]:

    variables = context["room_variables"][room_id]

    bounds = context[
        "practical_dimension_bounds"
    ][room_id]

    width = solver.value(
        variables["width"]
    )

    length = solver.value(
        variables["length"]
    )

    assert (
        bounds["min_width"]
        <= width
        <= bounds["max_width"]
    )

    assert (
        bounds["min_length"]
        <= length
        <= bounds["max_length"]
    )

print("Test 7: Practical dimension solving - PASS")


# Test 8: Minimum width violation

context = make_context()

living = context["room_variables"]["living_1"]

context["model"].add(
    living["width"] == 1
)

solver, status = solve(context)

assert status == "INFEASIBLE"

print("Test 8: Minimum width violation - PASS")


# Test 9: Minimum length violation

context = make_context()

living = context["room_variables"]["living_1"]

context["model"].add(
    living["length"] == 1
)

solver, status = solve(context)

assert status == "INFEASIBLE"

print("Test 9: Minimum length violation - PASS")


# Test 10: Maximum width violation

context = make_context()

master = context["room_variables"]["master_1"]

context["model"].add(
    master["width"] == 241
)

solver, status = solve(context)

assert status == "INFEASIBLE"

print("Test 10: Maximum width violation - PASS")


# Test 11: Maximum length violation

context = make_context()

master = context["room_variables"]["master_1"]

context["model"].add(
    master["length"] == 265
)

solver, status = solve(context)

assert status == "INFEASIBLE"

print("Test 11: Maximum length violation - PASS")


# Test 12: Explicit user override

context = make_context(
    "Explicit user override"
)

solver, status = solve(context)

assert status in (
    "OPTIMAL",
    "FEASIBLE",
)

master = context["room_variables"]["master_1"]

assert solver.value(master["width"]) == 96

assert solver.value(master["length"]) == 120

print("Test 12: Explicit user override - PASS")


# Test 13: Override summary

summary = get_practical_dimension_summary(
    context
)

assert "master_1" in summary["overridden_rooms"]

assert summary["total_overridden_rooms"] == 1

print("Test 13: Override summary - PASS")


# Test 14: Multiple gardens

context = make_context(
    "Multiple gardens"
)

solver, status = solve(context)

assert status in (
    "OPTIMAL",
    "FEASIBLE",
)

for room_id in ("garden_1", "garden_2"):

    garden = context["room_variables"][room_id]

    assert solver.value(garden["width"]) >= 60

    assert solver.value(garden["length"]) >= 60

print("Test 14: Multiple garden constraints - PASS")


# Test 15: Exact area compatibility

context = make_context()

master = context["room_variables"]["master_1"]

context["model"].add(
    master["area"] == 168 * 144
)

solver, status = solve(context)

assert status in (
    "OPTIMAL",
    "FEASIBLE",
)

assert solver.value(master["area"]) == 24192

assert solver.value(master["width"]) >= 120

assert solver.value(master["length"]) >= 132

print("Test 15: Exact area compatibility - PASS")


# Test 16: Constraint count

context = make_context(
    apply_constraints=False
)

before = len(
    context["model"].proto.constraints
)

add_all_practical_dimension_constraints(
    context
)

after = len(
    context["model"].proto.constraints
)

assert after - before == (
    len(context["room_ids"]) * 4
)

print("Test 16: Model constraint count - PASS")


# Final solved room summary

context = make_context()

solver, status = solve(context)

assert status in (
    "OPTIMAL",
    "FEASIBLE",
)

summary = get_practical_dimension_summary(
    context
)

print("\n===== PRACTICAL DIMENSION SUMMARY =====")

print("Solver status:", status)

print(
    "Total rooms:",
    summary["total_rooms"],
)

print(
    "Covered rooms:",
    summary["covered_rooms"],
)

print(
    "Practical constraints:",
    summary["total_practical_constraints"],
)

print(
    "All rooms covered:",
    summary["all_rooms_covered"],
)


print("\n===== SOLVED PRACTICAL DIMENSIONS =====")

for room_id in context["room_ids"]:

    variables = context["room_variables"][room_id]

    width = solver.value(
        variables["width"]
    ) / 12

    length = solver.value(
        variables["length"]
    ) / 12

    area = solver.value(
        variables["area"]
    ) / 144

    print(
        f"{room_id} | "
        f"{width:.2f} x {length:.2f} ft | "
        f"{area:.2f} sqft"
    )


print(
    "\nAll practical dimension "
    "constraint tests passed!"
)
