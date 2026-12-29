
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    create_cp_sat_solver,
    add_all_plot_boundary_constraints,
    add_all_practical_dimension_constraints,
    validate_global_non_overlap_prerequisites,
    add_global_non_overlap_constraint,
    get_global_non_overlap_summary,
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
    apply_non_overlap=True,
):

    context = build_geometry_model(
        get_case(case_name)
    )

    add_all_plot_boundary_constraints(context)

    add_all_practical_dimension_constraints(context)

    if apply_non_overlap:

        add_global_non_overlap_constraint(context)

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


def fix_room_geometry(
    context,
    room_id,
    x,
    y,
    width,
    length,
):

    model = context["model"]

    variables = context["room_variables"][room_id]

    model.add(variables["x"] == x)
    model.add(variables["y"] == y)
    model.add(variables["width"] == width)
    model.add(variables["length"] == length)


print("\n===== GLOBAL NON-OVERLAP TESTS =====")


# Test 1: Prerequisites

context = make_context(
    apply_non_overlap=False
)

assert validate_global_non_overlap_prerequisites(
    context
)

print("Test 1: Non-overlap prerequisites - PASS")


# Test 2: Global constraint creation

before = len(
    context["model"].proto.constraints
)

add_global_non_overlap_constraint(context)

after = len(
    context["model"].proto.constraints
)

assert after - before == 1

print("Test 2: Global constraint creation - PASS")


# Test 3: Complete room coverage

summary = get_global_non_overlap_summary(
    context
)

assert summary["total_rooms"] == 6
assert summary["covered_rooms"] == 6
assert summary["covered_pairs"] == 15
assert summary["all_rooms_covered"]
assert summary["global_constraints"] == 1

print("Test 3: Complete room coverage - PASS")


# Test 4: Duplicate constraint rejection

expect_value_error(
    lambda: add_global_non_overlap_constraint(
        context
    )
)

print("Test 4: Duplicate rejection - PASS")


# Test 5: Incomplete interval rejection

context = make_context(
    apply_non_overlap=False
)

context["x_intervals"].pop()

expect_value_error(
    lambda: add_global_non_overlap_constraint(
        context
    )
)

print("Test 5: Incomplete intervals - PASS")


# Test 6: Overlap allowed without constraint

context = make_context(
    apply_non_overlap=False
)

fix_room_geometry(
    context,
    "living_1",
    0, 0, 120, 144,
)

fix_room_geometry(
    context,
    "master_1",
    60, 60, 120, 132,
)

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

print("Test 6: Overlap before enforcement - PASS")


# Test 7: Overlap rejected with constraint

add_global_non_overlap_constraint(context)

solver, status = solve(context)

assert status == "INFEASIBLE"

print("Test 7: Overlap rejection - PASS")


# Test 8: Identical position rejection

context = make_context()

fix_room_geometry(
    context,
    "living_1",
    0, 0, 120, 144,
)

fix_room_geometry(
    context,
    "master_1",
    0, 0, 120, 132,
)

solver, status = solve(context)

assert status == "INFEASIBLE"

print("Test 8: Identical position rejection - PASS")


# Test 9: Shared boundary allowed

context = make_context()

fix_room_geometry(
    context,
    "living_1",
    0, 0, 120, 144,
)

fix_room_geometry(
    context,
    "master_1",
    120, 0, 120, 132,
)

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

print("Test 9: Shared boundary allowed - PASS")


# Test 10: Corner contact allowed

context = make_context()

fix_room_geometry(
    context,
    "living_1",
    0, 0, 120, 144,
)

fix_room_geometry(
    context,
    "master_1",
    120, 144, 120, 132,
)

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

print("Test 10: Corner contact allowed - PASS")


# Test 11: One-inch overlap rejected

context = make_context()

fix_room_geometry(
    context,
    "living_1",
    0, 0, 120, 144,
)

fix_room_geometry(
    context,
    "master_1",
    119, 0, 120, 132,
)

solver, status = solve(context)

assert status == "INFEASIBLE"

print("Test 11: One-inch overlap rejection - PASS")


# Test 12: Outdoor space coverage

context = make_context(
    "Multiple gardens"
)

summary = get_global_non_overlap_summary(
    context
)

assert summary["covered_rooms"] == 8
assert summary["covered_pairs"] == 28

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

print("Test 12: Outdoor space coverage - PASS")


# Test 13: Large house scalability

context = make_context(
    "Large 4BHK"
)

summary = get_global_non_overlap_summary(
    context
)

assert summary["covered_rooms"] == 15
assert summary["covered_pairs"] == 105

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

print("Test 13: Large house scalability - PASS")


# Test 14: Dynamic non-overlapping solution

context = make_context()

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

print("Test 14: Dynamic layout solving - PASS")


# Final summary

summary = get_global_non_overlap_summary(
    context
)

print("\n===== GLOBAL NON-OVERLAP SUMMARY =====")

print("Solver status:", status)

for key, value in summary.items():

    print(f"{key}: {value}")


print("\n===== SOLVED ROOM POSITIONS =====")

for room_id in context["room_ids"]:

    variables = context["room_variables"][room_id]

    x = solver.value(variables["x"]) / 12

    y = solver.value(variables["y"]) / 12

    width = solver.value(
        variables["width"]
    ) / 12

    length = solver.value(
        variables["length"]
    ) / 12

    print(
        f"{room_id} | "
        f"Position: ({x:.2f}, {y:.2f}) ft | "
        f"Dimensions: "
        f"{width:.2f} x {length:.2f} ft"
    )


print("\nAll global non-overlap tests passed!")
