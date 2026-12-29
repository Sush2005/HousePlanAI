
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    create_cp_sat_solver,
    add_all_plot_boundary_constraints,
    add_all_practical_dimension_constraints,
    add_global_non_overlap_constraint,
    calculate_rectangle_intersection,
    extract_solved_room_rectangles,
    verify_solved_non_overlap,
    verify_solved_practical_dimensions,
    verify_solved_mandatory_areas,
    verify_solved_plot_containment,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


def rectangle(x, y, width, length):

    return {
        "x": x,
        "y": y,
        "width": width,
        "length": length,
    }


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

    assert solver.status_name(status) in (
        "OPTIMAL",
        "FEASIBLE",
    )

    return solver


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


print("\n===== NON-OVERLAP VERIFICATION TESTS =====")


# Test 1: Separate rectangles

a = rectangle(0, 0, 120, 120)

b = rectangle(180, 0, 120, 120)

result = calculate_rectangle_intersection(a, b)

assert not result["has_overlap"]

assert result["overlap_area"] == 0

print("Test 1: Separate rectangles - PASS")


# Test 2: Partial overlap

a = rectangle(0, 0, 120, 120)

b = rectangle(60, 60, 120, 120)

result = calculate_rectangle_intersection(a, b)

assert result["has_overlap"]

assert result["overlap_width"] == 60

assert result["overlap_length"] == 60

assert result["overlap_area"] == 3600

print("Test 2: Partial overlap calculation - PASS")


# Test 3: Shared boundary

b = rectangle(120, 0, 120, 120)

result = calculate_rectangle_intersection(a, b)

assert not result["has_overlap"]

assert result["overlap_area"] == 0

print("Test 3: Shared boundary allowed - PASS")


# Test 4: Corner contact

b = rectangle(120, 120, 120, 120)

result = calculate_rectangle_intersection(a, b)

assert not result["has_overlap"]

print("Test 4: Corner contact allowed - PASS")


# Test 5: Complete containment

b = rectangle(24, 24, 48, 48)

result = calculate_rectangle_intersection(a, b)

assert result["has_overlap"]

assert result["overlap_area"] == 2304

print("Test 5: Complete containment detection - PASS")


# Test 6: Identical rectangles

result = calculate_rectangle_intersection(a, a)

assert result["has_overlap"]

assert result["overlap_area"] == 14400

print("Test 6: Identical rectangle detection - PASS")


# Test 7: One-inch overlap

b = rectangle(119, 0, 120, 120)

result = calculate_rectangle_intersection(a, b)

assert result["overlap_width"] == 1

assert result["overlap_area"] == 120

print("Test 7: One-inch overlap detection - PASS")


# Test 8: Intersection symmetry

first = calculate_rectangle_intersection(a, b)

second = calculate_rectangle_intersection(b, a)

assert first == second

print("Test 8: Intersection symmetry - PASS")


# Test 9: Solved rectangle extraction

context = make_context()

solver = solve(context)

rectangles = extract_solved_room_rectangles(
    context,
    solver,
)

assert len(rectangles) == 6

for room in rectangles:

    assert room["x_end"] == (
        room["x"] + room["width"]
    )

    assert room["y_end"] == (
        room["y"] + room["length"]
    )

    assert room["area"] == (
        room["width"] * room["length"]
    )

print("Test 9: Solved rectangle extraction - PASS")


# Test 10: Valid non-overlapping layout

report = verify_solved_non_overlap(
    context,
    solver,
)

assert report["success"]

assert report["geometry_non_overlapping"]

assert report["violation_count"] == 0

print("Test 10: Valid layout verification - PASS")


# Test 11: Complete pair coverage

assert report["checked_rooms"] == 6

assert report["checked_pairs"] == 15

print("Test 11: Complete pair coverage - PASS")


# Test 12: Independent overlap detection

context = make_context(
    apply_non_overlap=False
)

fix_room(
    context,
    "living_1",
    0, 0, 120, 144,
)

fix_room(
    context,
    "master_1",
    60, 60, 120, 132,
)

solver = solve(context)

report = verify_solved_non_overlap(
    context,
    solver,
)

assert not report["success"]

assert not report["geometry_non_overlapping"]

assert any(
    {
        violation["room_a"],
        violation["room_b"],
    } == {
        "living_1",
        "master_1",
    }
    for violation in report["violations"]
)

print("Test 12: Independent overlap detection - PASS")


# Test 13: Overlap area accuracy

violation = next(
    item
    for item in report["violations"]
    if {
        item["room_a"],
        item["room_b"],
    } == {
        "living_1",
        "master_1",
    }
)

assert violation["overlap_width"] == 60

assert violation["overlap_length"] == 84

assert violation["overlap_area"] == 5040

assert violation["overlap_area_sqft"] == 35

print("Test 13: Overlap area accuracy - PASS")


# Test 14: Missing constraint detection

assert not report["constraint_applied"]

print("Test 14: Missing constraint detection - PASS")


# Test 15: Multiple garden verification

context = make_context(
    "Multiple gardens"
)

solver = solve(context)

report = verify_solved_non_overlap(
    context,
    solver,
)

assert report["success"]

assert report["checked_rooms"] == 8

assert report["checked_pairs"] == 28

print("Test 15: Multiple garden verification - PASS")


# Test 16: Large house verification

context = make_context(
    "Large 4BHK"
)

solver = solve(context)

report = verify_solved_non_overlap(
    context,
    solver,
)

assert report["success"]

assert report["checked_rooms"] == 15

assert report["checked_pairs"] == 105

print("Test 16: Large house verification - PASS")


# Test 17: Combined geometric verification

context = make_context()

solver = solve(context)

overlap_report = verify_solved_non_overlap(
    context,
    solver,
)

dimension_report = (
    verify_solved_practical_dimensions(
        context,
        solver,
    )
)

area_report = verify_solved_mandatory_areas(
    context,
    solver,
)

boundary_report = verify_solved_plot_containment(
    context,
    solver,
)

assert overlap_report["success"]

assert dimension_report["success"]

assert area_report["success"]

assert boundary_report["success"]

print("Test 17: Combined verification - PASS")


# Final summary

print("\n===== NON-OVERLAP VERIFICATION SUMMARY =====")

print(
    "Success:",
    overlap_report["success"],
)

print(
    "Checked rooms:",
    overlap_report["checked_rooms"],
)

print(
    "Checked room pairs:",
    overlap_report["checked_pairs"],
)

print(
    "Overlap violations:",
    overlap_report["violation_count"],
)

print(
    "Total pairwise overlap area:",
    overlap_report[
        "total_pairwise_overlap_area_sqft"
    ],
    "sqft",
)

print(
    "Global constraint applied:",
    overlap_report["constraint_applied"],
)


print("\n===== COMBINED GEOMETRIC VERIFICATION =====")

print("Plot containment:", boundary_report["success"])

print("Mandatory areas:", area_report["success"])

print(
    "Practical dimensions:",
    dimension_report["success"],
)

print("Global non-overlap:", overlap_report["success"])


print("\nAll non-overlap verification tests passed!")
