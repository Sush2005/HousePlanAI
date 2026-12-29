
from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    create_cp_sat_solver,
    add_all_plot_boundary_constraints,
    add_all_practical_dimension_constraints,
    add_global_non_overlap_constraint,
    initialize_spatial_zone_information,
    create_building_footprint_variables,
    extract_solved_building_footprint,
    validate_indoor_containment_prerequisites,
    add_room_indoor_containment_constraints,
    add_indoor_area_capacity_constraint,
    add_all_indoor_containment_constraints,
    get_indoor_containment_summary,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


# ==========================================
# 1. Test helper functions
# ==========================================

def get_case(case_name):

    for name, raw_spec, validator in VALID_CASES:

        if name == case_name:

            return deepcopy(raw_spec)

    raise ValueError(
        f"Unknown case: {case_name}"
    )


def make_context(
    case_name="Standard 2BHK",
    create_footprint=True,
    apply_containment=True,
):

    context = build_geometry_model(
        get_case(case_name)
    )

    add_all_plot_boundary_constraints(context)

    add_all_practical_dimension_constraints(context)

    add_global_non_overlap_constraint(context)

    initialize_spatial_zone_information(context)

    if create_footprint:

        create_building_footprint_variables(context)

    if apply_containment:

        add_all_indoor_containment_constraints(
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

    status = solver.solve(context["model"])

    return solver, solver.status_name(status)


def assert_infeasible(context):

    solver, status = solve(context)

    assert status == "INFEASIBLE", status


def fix_building(
    context,
    x,
    y,
    width,
    length,
):

    variables = context["building_variables"]

    model = context["model"]

    model.add(variables["x"] == x)
    model.add(variables["y"] == y)
    model.add(variables["width"] == width)
    model.add(variables["length"] == length)


def fix_room(
    context,
    room_id,
    x,
    y,
    width,
    length,
):

    variables = context["room_variables"][room_id]

    model = context["model"]

    model.add(variables["x"] == x)
    model.add(variables["y"] == y)
    model.add(variables["width"] == width)
    model.add(variables["length"] == length)


def check_solved_indoor_rooms(context, solver):

    building = extract_solved_building_footprint(
        context,
        solver,
    )

    total_indoor_area = 0

    for room_id in context["spatial_zones"][
        "indoor_room_ids"
    ]:

        room = context["room_variables"][room_id]

        x = solver.value(room["x"])

        y = solver.value(room["y"])

        x_end = solver.value(room["x_end"])

        y_end = solver.value(room["y_end"])

        assert x >= building["x"], room_id

        assert y >= building["y"], room_id

        assert x_end <= building["x_end"], room_id

        assert y_end <= building["y_end"], room_id

        total_indoor_area += solver.value(
            room["area"]
        )

    assert total_indoor_area <= building["area"]

    return total_indoor_area


print("\n===== INDOOR CONTAINMENT TESTS =====")


# Test 1: Missing building footprint

context = make_context(
    create_footprint=False,
    apply_containment=False,
)

expect_value_error(
    lambda: validate_indoor_containment_prerequisites(
        context
    )
)

print("Test 1: Missing footprint rejection - PASS")


# Test 2: Valid prerequisites

context = make_context(
    apply_containment=False
)

assert validate_indoor_containment_prerequisites(
    context
)

print("Test 2: Valid prerequisites - PASS")


# Test 3: Individual room containment

before = len(context["model"].proto.constraints)

add_room_indoor_containment_constraints(
    context,
    "living_1",
)

after = len(context["model"].proto.constraints)

assert after - before == 4

summary = get_indoor_containment_summary(context)

assert summary["covered_indoor_rooms"] == 1

print("Test 3: Individual room containment - PASS")


# Test 4: Duplicate room rejection

expect_value_error(
    lambda: add_room_indoor_containment_constraints(
        context,
        "living_1",
    )
)

print("Test 4: Duplicate room rejection - PASS")


# Test 5: Unknown room rejection

expect_value_error(
    lambda: add_room_indoor_containment_constraints(
        context,
        "unknown_room",
    )
)

print("Test 5: Unknown room rejection - PASS")


# Test 6: Premature area capacity rejection

expect_value_error(
    lambda: add_indoor_area_capacity_constraint(
        context
    )
)

print("Test 6: Incomplete containment rejection - PASS")


# Test 7: Outdoor room rejection

context = make_context(
    "Multiple gardens",
    apply_containment=False,
)

expect_value_error(
    lambda: add_room_indoor_containment_constraints(
        context,
        "garden_1",
    )
)

print("Test 7: Outdoor room rejection - PASS")


# Test 8: Complete containment creation

context = make_context()

summary = get_indoor_containment_summary(context)

assert summary["total_indoor_rooms"] == 6

assert summary["containment_constraints"] == 24

assert summary["area_capacity_constraints"] == 1

assert summary["total_constraints"] == 25

assert summary["all_indoor_rooms_covered"]

print("Test 8: Complete containment creation - PASS")


# Test 9: Duplicate global application

expect_value_error(
    lambda: add_all_indoor_containment_constraints(
        context
    )
)

print("Test 9: Duplicate application rejection - PASS")


# Test 10: Dynamic indoor containment solving

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

check_solved_indoor_rooms(context, solver)

print("Test 10: Dynamic containment solving - PASS")


# Test 11: Left boundary violation

context = make_context()

fix_building(context, 60, 60, 300, 360)

fix_room(
    context,
    "living_1",
    59, 60, 120, 144,
)

assert_infeasible(context)

print("Test 11: Left boundary violation - PASS")


# Test 12: Rear boundary violation

context = make_context()

fix_building(context, 60, 60, 300, 360)

fix_room(
    context,
    "living_1",
    60, 59, 120, 144,
)

assert_infeasible(context)

print("Test 12: Rear boundary violation - PASS")


# Test 13: Right boundary violation

context = make_context()

fix_building(context, 0, 0, 300, 360)

fix_room(
    context,
    "living_1",
    181, 0, 120, 144,
)

assert_infeasible(context)

print("Test 13: Right boundary violation - PASS")


# Test 14: Front boundary violation

context = make_context()

fix_building(context, 0, 0, 300, 360)

fix_room(
    context,
    "living_1",
    0, 217, 120, 144,
)

assert_infeasible(context)

print("Test 14: Front boundary violation - PASS")


# Test 15: Exact boundary contact allowed

context = make_context()

fix_building(context, 0, 0, 360, 480)

fix_room(
    context,
    "living_1",
    0, 0, 120, 144,
)

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

check_solved_indoor_rooms(context, solver)

print("Test 15: Exact boundary contact - PASS")


# Test 16: Architectural indoor room coverage

context = make_context("Large 4BHK")

summary = get_indoor_containment_summary(context)

assert "pooja_1" in summary["room_coverage"]

assert len(
    summary["room_coverage"]["pooja_1"]
) == 4

assert summary["containment_constraints"] == 52

assert summary["all_indoor_rooms_covered"]

print("Test 16: Pooja room containment - PASS")


# Test 17: Outdoor rooms remain unrestricted
# relative to the footprint.

context = make_context("Multiple gardens")

summary = get_indoor_containment_summary(context)

assert summary["total_indoor_rooms"] == 6

assert summary["total_outdoor_rooms"] == 2

assert summary["outdoor_rooms_constrained"] == []

# At this stage, a garden may still be inside
# the footprint if it does not overlap a room.

fix_building(context, 0, 0, 360, 480)

fix_room(
    context,
    "garden_1",
    0, 0, 60, 60,
)

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

print("Test 17: Outdoor containment not applied - PASS")


# Test 18: Actual indoor area capacity

context = make_context()

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

total_area = check_solved_indoor_rooms(
    context,
    solver,
)

building = extract_solved_building_footprint(
    context,
    solver,
)

assert total_area <= building["area"]

print("Test 18: Actual indoor area capacity - PASS")


# Test 19: JSON serialization

summary = get_indoor_containment_summary(context)

json.dumps(summary)

print("Test 19: JSON serialization - PASS")


# Test 20: Diverse containment testing

print("\n--- Diverse indoor containment ---")

total_verified_rooms = 0

for name, raw_spec, validator in VALID_CASES:

    diverse_context = make_context(name)

    diverse_solver, diverse_status = solve(
        diverse_context
    )

    assert diverse_status in (
        "OPTIMAL",
        "FEASIBLE",
    ), (name, diverse_status)

    check_solved_indoor_rooms(
        diverse_context,
        diverse_solver,
    )

    diverse_summary = get_indoor_containment_summary(
        diverse_context
    )

    assert diverse_summary[
        "all_indoor_rooms_covered"
    ]

    total_verified_rooms += diverse_summary[
        "total_indoor_rooms"
    ]

    print(
        f"  {name} | "
        f"Indoor rooms: "
        f"{diverse_summary['total_indoor_rooms']} | "
        f"{diverse_status} - PASS"
    )

assert total_verified_rooms == 70

print("Test 20: Diverse containment testing - PASS")


# ==========================================
# Final summary
# ==========================================

context = make_context("Multiple gardens")

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

summary = get_indoor_containment_summary(context)

building = extract_solved_building_footprint(
    context,
    solver,
)

indoor_area = check_solved_indoor_rooms(
    context,
    solver,
)

print("\n===== INDOOR CONTAINMENT SUMMARY =====")

print("Solver status:", status)

print(
    "Indoor rooms:",
    summary["total_indoor_rooms"],
)

print(
    "Outdoor rooms:",
    summary["total_outdoor_rooms"],
)

print(
    "Containment constraints:",
    summary["containment_constraints"],
)

print(
    "Area capacity constraints:",
    summary["area_capacity_constraints"],
)

print(
    "Total new constraints:",
    summary["total_constraints"],
)

print(
    "All indoor rooms covered:",
    summary["all_indoor_rooms_covered"],
)

print(
    "Total diverse indoor rooms verified:",
    total_verified_rooms,
)

print("\n===== SOLVED BUILDING GEOMETRY =====")

print(
    "Building position:",
    f"({building['x_ft']:.2f}, "
    f"{building['y_ft']:.2f}) ft",
)

print(
    "Building dimensions:",
    f"{building['width_ft']:.2f} x "
    f"{building['length_ft']:.2f} ft",
)

print(
    "Building footprint area:",
    f"{building['area_sqft']:.2f} sqft",
)

print(
    "Actual indoor room area:",
    f"{indoor_area / 144:.2f} sqft",
)

print(
    "Unallocated footprint area:",
    f"{(building['area'] - indoor_area) / 144:.2f} sqft",
)

print("\n===== CONTAINED INDOOR ROOMS =====")

for room_id in context["spatial_zones"][
    "indoor_room_ids"
]:

    room = context["room_variables"][room_id]

    x = solver.value(room["x"]) / 12

    y = solver.value(room["y"]) / 12

    width = solver.value(room["width"]) / 12

    length = solver.value(room["length"]) / 12

    print(
        f"{room_id} | "
        f"Position: ({x:.2f}, {y:.2f}) ft | "
        f"Size: {width:.2f} x {length:.2f} ft"
    )

print("\nAll indoor containment tests passed!")
