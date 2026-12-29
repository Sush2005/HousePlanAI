
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    create_cp_sat_solver,
    add_all_plot_boundary_constraints,
    add_all_practical_dimension_constraints,
    add_global_non_overlap_constraint,
    collect_spatial_feasibility_bounds,
    check_minimum_spatial_area,
    check_room_pair_feasibility,
    check_all_room_pair_feasibility,
    check_preliminary_spatial_feasibility,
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


def make_room_bounds(
    room_id,
    width,
    length,
):

    return {
        "room_id": room_id,
        "min_width": width,
        "min_length": length,
        "min_area": width * length,
    }


print("\n===== SPATIAL FEASIBILITY TESTS =====")


# Test 1: Effective room bounds collection

context = make_context()

collected = collect_spatial_feasibility_bounds(
    context
)

assert not collected["violations"]

assert len(
    collected["effective_bounds"]
) == 6

print("Test 1: Effective bounds collection - PASS")


# Test 2: Minimum required area

bounds = collected["effective_bounds"]

report = check_minimum_spatial_area(
    context,
    bounds,
)

assert report["required_minimum_area_sqft"] == 468

assert report["plot_area_sqft"] == 1200

assert report["success"]

print("Test 2: Minimum required area - PASS")


# Test 3: Remaining plot area

assert report["remaining_area_sqft"] == 732

assert report["minimum_utilization_percent"] == 39

print("Test 3: Remaining area calculation - PASS")


# Test 4: Insufficient combined area

# Synthetic input for isolated area testing.

small_plot_context = {
    "plot": {
        "width": 240,
        "length": 240,
    }
}

report = check_minimum_spatial_area(
    small_plot_context,
    bounds,
)

assert not report["success"]

assert report["deficit_area"] / 144 == 68

print("Test 4: Insufficient area detection - PASS")


# Test 5: Exact area equality

synthetic_bounds = {
    "room_1": make_room_bounds(
        "room_1",
        240,
        240,
    )
}

report = check_minimum_spatial_area(
    small_plot_context,
    synthetic_bounds,
)

assert report["success"]

assert report["remaining_area"] == 0

print("Test 5: Exact area equality - PASS")


# Test 6: Horizontal separation possible

plot = {
    "width": 240,
    "length": 240,
}

a = make_room_bounds("a", 120, 180)

b = make_room_bounds("b", 120, 180)

report = check_room_pair_feasibility(
    a,
    b,
    plot,
)

assert report["success"]

assert report["horizontal_possible"]

assert not report["vertical_possible"]

print("Test 6: Horizontal pair feasibility - PASS")


# Test 7: Vertical separation possible

a = make_room_bounds("a", 180, 120)

b = make_room_bounds("b", 180, 120)

report = check_room_pair_feasibility(
    a,
    b,
    plot,
)

assert report["success"]

assert report["vertical_possible"]

assert not report["horizontal_possible"]

print("Test 7: Vertical pair feasibility - PASS")


# Test 8: Impossible room pair

a = make_room_bounds("a", 144, 144)

b = make_room_bounds("b", 144, 144)

report = check_room_pair_feasibility(
    a,
    b,
    plot,
)

assert not report["success"]

assert not report["horizontal_possible"]

assert not report["vertical_possible"]

print("Test 8: Impossible room pair - PASS")


# Test 9: Area passes but packing fails

synthetic_bounds = {
    "a": a,
    "b": b,
}

area_report = check_minimum_spatial_area(
    small_plot_context,
    synthetic_bounds,
)

pair_report = check_all_room_pair_feasibility(
    small_plot_context,
    synthetic_bounds,
)

assert area_report["success"]

assert area_report[
    "required_minimum_area_sqft"
] == 288

assert not pair_report["success"]

assert pair_report["violation_count"] == 1

print("Test 9: Area versus packing feasibility - PASS")


# Test 10: Complete room-pair coverage

context = make_context()

report = check_preliminary_spatial_feasibility(
    context
)

assert report["pair_summary"]["checked_pairs"] == 15

print("Test 10: Complete pair coverage - PASS")


# Test 11: Preliminary pass status

assert report["success"]

assert report["status"] == "PRELIMINARY_PASS"

assert report["requires_solver_confirmation"]

print("Test 11: Preliminary status handling - PASS")


# Test 12: Explicit user override

context = make_context(
    "Explicit user override"
)

report = check_preliminary_spatial_feasibility(
    context
)

assert report["success"]

assert report["area_summary"][
    "required_minimum_area_sqft"
] == 276

print("Test 12: Explicit override feasibility - PASS")


# Test 13: Multiple garden feasibility

context = make_context(
    "Multiple gardens"
)

report = check_preliminary_spatial_feasibility(
    context
)

assert report["success"]

assert report["total_rooms"] == 8

assert report["pair_summary"]["checked_pairs"] == 28

print("Test 13: Multiple garden feasibility - PASS")


# Test 14: Large house feasibility

context = make_context(
    "Large 4BHK"
)

report = check_preliminary_spatial_feasibility(
    context
)

assert report["success"]

assert report["total_rooms"] == 15

assert report["pair_summary"]["checked_pairs"] == 105

print("Test 14: Large house feasibility - PASS")


# Test 15: Conflicting room dimensions

context = make_context()

room = context["room_lookup"]["living_1"]

# Inject an incompatible guideline for testing.

room["bounds"]["physical_guidelines"][
    "min_width_ft"
] = 35

room["bounds"]["physical_guidelines"][
    "max_width_ft"
] = 40

report = check_preliminary_spatial_feasibility(
    context
)

assert not report["success"]

assert report["status"] == "INFEASIBLE"

assert any(
    violation["type"] == "room_dimension_conflict"
    for violation in report["violations"]
)

assert report["area_summary"] is None

print("Test 15: Room dimension conflict - PASS")


# Test 16: Preliminary check does not modify model

context = make_context()

before = len(
    context["model"].proto.constraints
)

report = check_preliminary_spatial_feasibility(
    context
)

after = len(
    context["model"].proto.constraints
)

assert report["success"]

assert before == after

print("Test 16: Model preservation - PASS")


# Test 17: Preliminary check followed by CP-SAT

context = make_context()

report = check_preliminary_spatial_feasibility(
    context
)

assert report["success"]

add_all_plot_boundary_constraints(context)

add_all_practical_dimension_constraints(context)

add_global_non_overlap_constraint(context)

solver = create_cp_sat_solver()

status = solver.solve(
    context["model"]
)

status_name = solver.status_name(status)

assert status_name in (
    "OPTIMAL",
    "FEASIBLE",
)

print("Test 17: CP-SAT confirmation - PASS")


# Test 18: Diverse preliminary feasibility

print("\n--- Diverse feasibility checks ---")

for name, raw_spec, validator in VALID_CASES:

    diverse_context = build_geometry_model(
        deepcopy(raw_spec)
    )

    diverse_report = (
        check_preliminary_spatial_feasibility(
            diverse_context
        )
    )

    assert diverse_report["success"], (
        name,
        diverse_report["violations"],
    )

    print(
        f"  {name}: "
        f"{diverse_report['status']} - PASS"
    )

print("Test 18: Diverse feasibility checks - PASS")


# Final summary

print("\n===== SPATIAL FEASIBILITY SUMMARY =====")

print("Preliminary status:", report["status"])

print("Total rooms:", report["total_rooms"])

print(
    "Minimum required area:",
    report["area_summary"][
        "required_minimum_area_sqft"
    ],
    "sqft",
)

print(
    "Available plot area:",
    report["area_summary"]["plot_area_sqft"],
    "sqft",
)

print(
    "Remaining area:",
    report["area_summary"]["remaining_area_sqft"],
    "sqft",
)

print(
    "Checked room pairs:",
    report["pair_summary"]["checked_pairs"],
)

print("Violations:", report["violation_count"])

print("CP-SAT confirmation:", status_name)

print("\nAll spatial feasibility tests passed!")
