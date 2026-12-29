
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
    add_all_indoor_containment_constraints,
    extract_solved_building_footprint,
    validate_outdoor_exclusion_prerequisites,
    prepare_outdoor_exclusion_intervals,
    add_outdoor_exclusion_constraints,
    get_outdoor_exclusion_summary,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


# ==========================================
# 1. Test helpers
# ==========================================

def get_case(case_name):

    for name, raw_spec, validator in VALID_CASES:

        if name == case_name:

            return deepcopy(raw_spec)

    raise ValueError(
        f"Unknown case: {case_name}"
    )


def make_context(
    case_name="Multiple gardens",
    apply_indoor=True,
    apply_outdoor=True,
):

    context = build_geometry_model(
        get_case(case_name)
    )

    add_all_plot_boundary_constraints(context)

    add_all_practical_dimension_constraints(context)

    add_global_non_overlap_constraint(context)

    initialize_spatial_zone_information(context)

    create_building_footprint_variables(context)

    if apply_indoor:

        add_all_indoor_containment_constraints(
            context
        )

    if apply_outdoor:

        add_outdoor_exclusion_constraints(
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

    model = context["model"]

    variables = context["building_variables"]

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

    model = context["model"]

    variables = context["room_variables"][room_id]

    model.add(variables["x"] == x)
    model.add(variables["y"] == y)
    model.add(variables["width"] == width)
    model.add(variables["length"] == length)


def check_solved_outdoor_spaces(
    context,
    solver,
):

    building = extract_solved_building_footprint(
        context,
        solver,
    )

    total_outdoor_area = 0

    results = []

    for room_id in context["spatial_zones"][
        "outdoor_room_ids"
    ]:

        variables = context["room_variables"][room_id]

        x = solver.value(variables["x"])

        y = solver.value(variables["y"])

        width = solver.value(variables["width"])

        length = solver.value(variables["length"])

        x_end = x + width

        y_end = y + length

        # At least one separation condition
        # must be satisfied.

        separated = (
            x_end <= building["x"]
            or x >= building["x_end"]
            or y_end <= building["y"]
            or y >= building["y_end"]
        )

        assert separated, (
            f"{room_id}: Intersects building footprint."
        )

        total_outdoor_area += width * length

        results.append({
            "room_id": room_id,
            "x_ft": x / 12,
            "y_ft": y / 12,
            "width_ft": width / 12,
            "length_ft": length / 12,
            "area_sqft": width * length / 144,
        })

    plot_area = (
        context["plot"]["width"]
        * context["plot"]["length"]
    )

    assert (
        building["area"] + total_outdoor_area
        <= plot_area
    )

    return results


print("\n===== OUTDOOR EXCLUSION TESTS =====")


# Test 1: Missing indoor containment

context = make_context(
    apply_indoor=False,
    apply_outdoor=False,
)

expect_value_error(
    lambda: validate_outdoor_exclusion_prerequisites(
        context
    )
)

print("Test 1: Missing indoor containment - PASS")


# Test 2: Valid prerequisites

context = make_context(
    apply_outdoor=False
)

assert validate_outdoor_exclusion_prerequisites(
    context
)

print("Test 2: Valid prerequisites - PASS")


# Test 3: Outdoor interval grouping

groups = prepare_outdoor_exclusion_intervals(
    context
)

assert groups["total_spaces"] == 3

assert len(groups["x_intervals"]) == 3

assert len(groups["y_intervals"]) == 3

assert set(groups["outdoor_room_ids"]) == {
    "garden_1",
    "garden_2",
}

print("Test 3: Outdoor interval grouping - PASS")


# Test 4: Constraint creation

before = len(
    context["model"].proto.constraints
)

add_outdoor_exclusion_constraints(context)

after = len(
    context["model"].proto.constraints
)

assert after - before == 2

print("Test 4: Outdoor constraint creation - PASS")


# Test 5: Complete coverage

summary = get_outdoor_exclusion_summary(
    context
)

assert summary["total_outdoor_rooms"] == 2

assert summary["covered_outdoor_rooms"] == 2

assert summary["global_exclusion_constraints"] == 1

assert summary["area_capacity_constraints"] == 1

assert summary["all_outdoor_rooms_covered"]

print("Test 5: Complete outdoor coverage - PASS")


# Test 6: Duplicate application

expect_value_error(
    lambda: add_outdoor_exclusion_constraints(
        context
    )
)

print("Test 6: Duplicate application rejection - PASS")


# Test 7: Existing room intervals preserved

assert len(context["x_intervals"]) == 8

assert len(context["y_intervals"]) == 8

print("Test 7: Global room interval preservation - PASS")


# Test 8: Indoor-only configuration

context = make_context("Standard 2BHK")

summary = get_outdoor_exclusion_summary(
    context
)

assert summary["initialized"]

assert summary["total_outdoor_rooms"] == 0

assert summary["total_constraints"] == 0

assert summary["all_outdoor_rooms_covered"]

assert not summary["exclusion_required"]

print("Test 8: Indoor-only configuration - PASS")


# Test 9: Garden inside footprint before exclusion

context = make_context(
    apply_outdoor=False
)

fix_building(
    context,
    60, 60, 300, 420,
)

fix_room(
    context,
    "garden_1",
    60, 60, 60, 60,
)

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

print("Test 9: Garden inside before exclusion - PASS")


# Test 10: Same configuration after exclusion

add_outdoor_exclusion_constraints(context)

assert_infeasible(context)

print("Test 10: Internal garden rejection - PASS")


# Test 11: Partial building intersection

context = make_context()

fix_building(
    context,
    60, 60, 300, 420,
)

fix_room(
    context,
    "garden_1",
    30, 60, 60, 60,
)

assert_infeasible(context)

print("Test 11: Partial intersection rejection - PASS")


# Test 12: One-inch building intersection

context = make_context()

fix_building(
    context,
    60, 60, 300, 420,
)

fix_room(
    context,
    "garden_1",
    1, 60, 60, 60,
)

assert_infeasible(context)

print("Test 12: One-inch intersection rejection - PASS")


# Tests 13-16: All four valid exterior positions

exterior_positions = [
    ("Left", 0, 60),
    ("Right", 360, 60),
    ("Rear", 60, 0),
    ("Front", 60, 480),
]

for index, position in enumerate(
    exterior_positions,
    start=13,
):

    name, x, y = position

    context = make_context()

    fix_building(
        context,
        60, 60, 300, 420,
    )

    fix_room(
        context,
        "garden_1",
        x, y, 60, 60,
    )

    solver, status = solve(context)

    assert status in (
        "OPTIMAL",
        "FEASIBLE",
    ), (name, status)

    check_solved_outdoor_spaces(
        context,
        solver,
    )

    print(
        f"Test {index}: "
        f"{name} exterior placement - PASS"
    )


# Test 17: Exact corner contact

context = make_context()

fix_building(
    context,
    60, 60, 300, 420,
)

fix_room(
    context,
    "garden_1",
    0, 0, 60, 60,
)

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

check_solved_outdoor_spaces(context, solver)

print("Test 17: Exact corner contact - PASS")


# Test 18: Parking coverage

context = make_context("Large 4BHK")

summary = get_outdoor_exclusion_summary(
    context
)

assert "parking_1" in summary[
    "covered_room_ids"
]

assert summary["all_outdoor_rooms_covered"]

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

check_solved_outdoor_spaces(context, solver)

print("Test 18: Parking exclusion - PASS")


# Test 19: JSON serialization

json.dumps(summary)

print("Test 19: JSON serialization - PASS")


# Test 20: Diverse outdoor exclusion testing

print("\n--- Diverse outdoor exclusion ---")

total_verified_outdoor_rooms = 0

for name, raw_spec, validator in VALID_CASES:

    diverse_context = make_context(name)

    diverse_solver, diverse_status = solve(
        diverse_context
    )

    assert diverse_status in (
        "OPTIMAL",
        "FEASIBLE",
    ), (name, diverse_status)

    outdoor_results = check_solved_outdoor_spaces(
        diverse_context,
        diverse_solver,
    )

    diverse_summary = get_outdoor_exclusion_summary(
        diverse_context
    )

    assert diverse_summary[
        "all_outdoor_rooms_covered"
    ]

    total_verified_outdoor_rooms += len(
        outdoor_results
    )

    print(
        f"  {name} | "
        f"Outdoor rooms: {len(outdoor_results)} | "
        f"{diverse_status} - PASS"
    )

assert total_verified_outdoor_rooms == 5

print("Test 20: Diverse outdoor exclusion - PASS")


# ==========================================
# Final summary
# ==========================================

context = make_context("Multiple gardens")

solver, status = solve(context)

assert status in ("OPTIMAL", "FEASIBLE")

summary = get_outdoor_exclusion_summary(
    context
)

building = extract_solved_building_footprint(
    context,
    solver,
)

outdoor_results = check_solved_outdoor_spaces(
    context,
    solver,
)

print("\n===== OUTDOOR EXCLUSION SUMMARY =====")

print("Solver status:", status)

print(
    "Total outdoor rooms:",
    summary["total_outdoor_rooms"],
)

print(
    "Covered outdoor rooms:",
    summary["covered_outdoor_rooms"],
)

print(
    "Global exclusion constraints:",
    summary["global_exclusion_constraints"],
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
    "All outdoor rooms covered:",
    summary["all_outdoor_rooms_covered"],
)

print(
    "Total diverse outdoor rooms verified:",
    total_verified_outdoor_rooms,
)

print("\n===== SOLVED BUILDING FOOTPRINT =====")

print(
    "Position:",
    f"({building['x_ft']:.2f}, "
    f"{building['y_ft']:.2f}) ft",
)

print(
    "Dimensions:",
    f"{building['width_ft']:.2f} x "
    f"{building['length_ft']:.2f} ft",
)

print(
    "Building footprint area:",
    f"{building['area_sqft']:.2f} sqft",
)

print("\n===== SOLVED OUTDOOR SPACES =====")

for room in outdoor_results:

    print(
        f"{room['room_id']} | "
        f"Position: "
        f"({room['x_ft']:.2f}, "
        f"{room['y_ft']:.2f}) ft | "
        f"Size: "
        f"{room['width_ft']:.2f} x "
        f"{room['length_ft']:.2f} ft | "
        f"Area: {room['area_sqft']:.2f} sqft"
    )

print("\nAll outdoor exclusion tests passed!")
