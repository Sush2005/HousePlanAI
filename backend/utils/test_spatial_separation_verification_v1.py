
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
    add_outdoor_exclusion_constraints,
    extract_solved_building_footprint,
    calculate_rectangle_containment_violations,
    calculate_building_rectangle_intersection,
    verify_building_footprint_geometry,
    extract_spatial_verification_rectangles,
    verify_spatial_separation_geometry,
    verify_solved_spatial_separation,
    verify_solved_plot_containment,
    verify_solved_mandatory_areas,
    verify_solved_practical_dimensions,
    verify_solved_non_overlap,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


# ==========================================
# Test helpers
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

    add_all_indoor_containment_constraints(context)

    if apply_outdoor:

        add_outdoor_exclusion_constraints(context)

    return context


def solve(context):

    solver = create_cp_sat_solver()

    status = solver.solve(context["model"])

    status_name = solver.status_name(status)

    assert status_name in (
        "OPTIMAL",
        "FEASIBLE",
    ), status_name

    return solver, status_name


def has_violation(report, violation_type):

    return any(
        violation["type"] == violation_type
        for violation in report["violations"]
    )


def rectangle(x, y, width, length):

    return {
        "x": x,
        "y": y,
        "width": width,
        "length": length,
        "area": width * length,
    }


def refresh_building_geometry(building):

    building["x_end"] = (
        building["x"] + building["width"]
    )

    building["y_end"] = (
        building["y"] + building["length"]
    )

    building["center_x2"] = (
        2 * building["x"] + building["width"]
    )

    building["center_y2"] = (
        2 * building["y"] + building["length"]
    )

    building["area"] = (
        building["width"] * building["length"]
    )

    return building


def expect_value_error(function):

    try:

        function()

    except ValueError:

        return

    raise AssertionError(
        "Expected ValueError was not raised."
    )


print(
    "\n===== SPATIAL SEPARATION "
    "VERIFICATION TESTS ====="
)


# Test 1: Valid rectangle containment

outer = rectangle(0, 0, 240, 360)

inner = rectangle(60, 60, 120, 144)

assert not (
    calculate_rectangle_containment_violations(
        inner,
        outer,
    )
)

print("Test 1: Valid containment - PASS")


# Test 2: Exact boundary containment

assert not (
    calculate_rectangle_containment_violations(
        outer,
        outer,
    )
)

print("Test 2: Exact boundary containment - PASS")


# Test 3: Left and rear overflow

inner = rectangle(-1, -2, 120, 144)

violations = (
    calculate_rectangle_containment_violations(
        inner,
        outer,
    )
)

assert len(violations) == 2

assert {
    item["boundary"]
    for item in violations
} == {"left", "rear"}

print("Test 3: Left and rear overflow - PASS")


# Test 4: Right and front overflow

inner = rectangle(121, 217, 120, 144)

violations = (
    calculate_rectangle_containment_violations(
        inner,
        outer,
    )
)

assert len(violations) == 2

assert {
    item["boundary"]
    for item in violations
} == {"right", "front"}

print("Test 4: Right and front overflow - PASS")


# Test 5: Shared building boundary

building = rectangle(0, 0, 240, 360)

garden = rectangle(240, 60, 60, 60)

result = (
    calculate_building_rectangle_intersection(
        garden,
        building,
    )
)

assert not result["has_overlap"]

assert result["overlap_area"] == 0

print("Test 5: Shared building boundary - PASS")


# Test 6: Corner contact

garden = rectangle(240, 360, 60, 60)

result = (
    calculate_building_rectangle_intersection(
        garden,
        building,
    )
)

assert not result["has_overlap"]

print("Test 6: Corner contact - PASS")


# Test 7: One-inch intersection

garden = rectangle(239, 60, 60, 60)

result = (
    calculate_building_rectangle_intersection(
        garden,
        building,
    )
)

assert result["has_overlap"]

assert result["overlap_width"] == 1

assert result["overlap_area"] == 60

print("Test 7: One-inch intersection - PASS")


# Test 8: Fully enclosed outdoor space

garden = rectangle(60, 60, 60, 60)

result = (
    calculate_building_rectangle_intersection(
        garden,
        building,
    )
)

assert result["has_overlap"]

assert result["overlap_area_sqft"] == 25

print("Test 8: Internal outdoor space - PASS")


# Prepare actual solved geometry.

context = make_context()

solver, status = solve(context)

building = extract_solved_building_footprint(
    context,
    solver,
)

rectangles = (
    extract_spatial_verification_rectangles(
        context,
        solver,
    )
)


# Test 9: Valid solved building

report = verify_building_footprint_geometry(
    context,
    building,
)

assert report["success"]

print("Test 9: Valid solved building - PASS")


# Test 10: Corrupted building geometry

invalid_building = deepcopy(building)

invalid_building["x_end"] += 1

report = verify_building_footprint_geometry(
    context,
    invalid_building,
)

assert not report["success"]

assert has_violation(
    report,
    "building_geometry_mismatch",
)

print("Test 10: Building geometry mismatch - PASS")


# Test 11: Building plot overflow

invalid_building = deepcopy(building)

invalid_building["x"] = context["plot"]["width"]

refresh_building_geometry(invalid_building)

report = verify_building_footprint_geometry(
    context,
    invalid_building,
)

assert not report["success"]

assert has_violation(
    report,
    "building_plot_overflow",
)

print("Test 11: Building plot overflow - PASS")


# Test 12: Complete solved separation

report = verify_solved_spatial_separation(
    context,
    solver,
)

assert report["success"]

assert report["geometry_valid"]

assert report["checked_indoor_rooms"] == 6

assert report["checked_outdoor_rooms"] == 2

assert report["checked_rooms"] == 8

assert report["violation_count"] == 0

print("Test 12: Complete solved separation - PASS")


# Test 13: Corrupted indoor position

invalid_rectangles = deepcopy(rectangles)

invalid_rectangles["living_1"]["x"] = (
    building["x"] - 1
)

report = verify_spatial_separation_geometry(
    context,
    building,
    invalid_rectangles,
)

assert not report["success"]

assert has_violation(
    report,
    "indoor_containment_violation",
)

print("Test 13: Indoor overflow detection - PASS")


# Test 14: Corrupted outdoor position

invalid_rectangles = deepcopy(rectangles)

invalid_rectangles["garden_1"]["x"] = (
    building["x"]
)

invalid_rectangles["garden_1"]["y"] = (
    building["y"]
)

report = verify_spatial_separation_geometry(
    context,
    building,
    invalid_rectangles,
)

assert not report["success"]

assert has_violation(
    report,
    "outdoor_building_overlap",
)

assert (
    report["total_outdoor_overlap_area_sqft"]
    > 0
)

print("Test 14: Outdoor overlap detection - PASS")


# Test 15: Indoor area capacity violation

invalid_rectangles = deepcopy(rectangles)

invalid_rectangles["living_1"]["width"] = (
    building["width"] + 1
)

invalid_rectangles["living_1"]["length"] = (
    building["length"]
)

invalid_rectangles["living_1"]["area"] = (
    invalid_rectangles["living_1"]["width"]
    * invalid_rectangles["living_1"]["length"]
)

report = verify_spatial_separation_geometry(
    context,
    building,
    invalid_rectangles,
)

assert has_violation(
    report,
    "indoor_area_capacity_violation",
)

print("Test 15: Indoor capacity detection - PASS")


# Test 16: Outdoor area capacity violation

invalid_rectangles = deepcopy(rectangles)

invalid_rectangles["garden_1"]["width"] = (
    context["plot"]["width"]
)

invalid_rectangles["garden_1"]["length"] = (
    context["plot"]["length"]
)

invalid_rectangles["garden_1"]["area"] = (
    context["plot"]["width"]
    * context["plot"]["length"]
)

report = verify_spatial_separation_geometry(
    context,
    building,
    invalid_rectangles,
)

assert has_violation(
    report,
    "outdoor_area_capacity_violation",
)

print("Test 16: Outdoor capacity detection - PASS")


# Test 17: Missing room geometry

invalid_rectangles = deepcopy(rectangles)

invalid_rectangles.pop("garden_1")

expect_value_error(
    lambda: verify_spatial_separation_geometry(
        context,
        building,
        invalid_rectangles,
    )
)

print("Test 17: Missing room geometry - PASS")


# Test 18: Missing constraint coverage

incomplete_context = make_context(
    apply_outdoor=False
)

# Use previously verified valid geometry.
# This isolates missing coverage from geometry.

report = verify_spatial_separation_geometry(
    incomplete_context,
    building,
    rectangles,
)

assert report["geometry_valid"]

assert not report["success"]

assert has_violation(
    report,
    "missing_outdoor_constraint_coverage",
)

print("Test 18: Missing constraint coverage - PASS")


# Test 19: Geometry-only verification

report = verify_spatial_separation_geometry(
    incomplete_context,
    building,
    rectangles,
    require_constraint_coverage=False,
)

assert report["success"]

assert not report["outdoor_constraint_coverage"]

print("Test 19: Geometry-only verification - PASS")


# Test 20: Indoor-only configuration

indoor_context = make_context("Standard 2BHK")

indoor_solver, _ = solve(indoor_context)

report = verify_solved_spatial_separation(
    indoor_context,
    indoor_solver,
)

assert report["success"]

assert report["checked_indoor_rooms"] == 6

assert report["checked_outdoor_rooms"] == 0

assert report["outdoor_constraint_coverage"]

print("Test 20: Indoor-only verification - PASS")


# Test 21: JSON serialization

report = verify_solved_spatial_separation(
    context,
    solver,
)

json.dumps(report)

print("Test 21: JSON serialization - PASS")


# Test 22: Combined geometric verification

boundary_report = verify_solved_plot_containment(
    context,
    solver,
)

area_report = verify_solved_mandatory_areas(
    context,
    solver,
)

dimension_report = verify_solved_practical_dimensions(
    context,
    solver,
)

overlap_report = verify_solved_non_overlap(
    context,
    solver,
)

separation_report = verify_solved_spatial_separation(
    context,
    solver,
)

assert boundary_report["success"]

assert area_report["success"]

assert dimension_report["success"]

assert overlap_report["success"]

assert separation_report["success"]

print("Test 22: Combined geometric verification - PASS")


# ==========================================
# Final summary
# ==========================================

report = separation_report

print("\n===== SPATIAL SEPARATION SUMMARY =====")

print("Solver status:", status)

print("Success:", report["success"])

print("Geometry valid:", report["geometry_valid"])

print("Building valid:", report["building_valid"])

print(
    "Checked indoor rooms:",
    report["checked_indoor_rooms"],
)

print(
    "Checked outdoor rooms:",
    report["checked_outdoor_rooms"],
)

print(
    "Indoor constraint coverage:",
    report["indoor_constraint_coverage"],
)

print(
    "Outdoor constraint coverage:",
    report["outdoor_constraint_coverage"],
)

print("Violations:", report["violation_count"])

print(
    "Outdoor overlap area:",
    report["total_outdoor_overlap_area_sqft"],
    "sqft",
)

print("\n===== AREA SUMMARY =====")

for key in (
    "plot_area_sqft",
    "building_area_sqft",
    "indoor_area_sqft",
    "outdoor_area_sqft",
    "unallocated_building_area_sqft",
    "unallocated_plot_area_sqft",
):

    print(f"{key}: {report[key]:.2f}")

print("\n===== COMBINED GEOMETRIC VERIFICATION =====")

print("Plot containment:", boundary_report["success"])

print("Mandatory areas:", area_report["success"])

print("Practical dimensions:", dimension_report["success"])

print("Global non-overlap:", overlap_report["success"])

print("Spatial separation:", separation_report["success"])

print("\nAll spatial separation verification tests passed!")
