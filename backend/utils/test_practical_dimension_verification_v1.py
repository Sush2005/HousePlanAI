
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    create_cp_sat_solver,
    add_all_plot_boundary_constraints,
    add_all_practical_dimension_constraints,
    verify_solved_practical_dimensions,
    verify_solved_mandatory_areas,
    verify_solved_plot_containment,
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
    apply_practical=True,
):

    context = build_geometry_model(
        get_case(case_name)
    )

    add_all_plot_boundary_constraints(
        context
    )

    if apply_practical:

        add_all_practical_dimension_constraints(
            context
        )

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


def get_result(report, room_id):

    for room in report["rooms"]:

        if room["room_id"] == room_id:

            return room

    raise ValueError(
        f"Unknown result: {room_id}"
    )


print(
    "\n===== PRACTICAL DIMENSION "
    "VERIFICATION TESTS ====="
)


# Test 1: Valid solved dimensions

context = make_context()

solver = solve(context)

report = verify_solved_practical_dimensions(
    context,
    solver,
)

assert report["success"]

assert report["violation_count"] == 0

print("Test 1: Valid dimension verification - PASS")


# Test 2: All rooms verified

assert report["checked_rooms"] == len(
    context["room_ids"]
)

assert len(report["rooms"]) == 6

print("Test 2: Complete room coverage - PASS")


# Test 3: Room result accuracy

living = get_result(
    report,
    "living_1",
)

assert living["width_ft"] >= 10

assert living["length_ft"] >= 12

assert living["area_sqft"] >= 120

assert living["success"]

print("Test 3: Room result accuracy - PASS")


# Test 4: Explicit user override verification

context = make_context(
    "Explicit user override"
)

solver = solve(context)

report = verify_solved_practical_dimensions(
    context,
    solver,
)

master = get_result(
    report,
    "master_1",
)

assert report["success"]

assert master["width_ft"] == 8

assert master["length_ft"] == 10

assert master["area_sqft"] == 80

assert set(master["overridden_axes"]) == {
    "width",
    "length",
}

print("Test 4: Explicit override verification - PASS")


# Test 5: Multiple garden verification

context = make_context(
    "Multiple gardens"
)

solver = solve(context)

report = verify_solved_practical_dimensions(
    context,
    solver,
)

assert report["success"]

for room_id in ("garden_1", "garden_2"):

    garden = get_result(
        report,
        room_id,
    )

    assert garden["width_ft"] >= 5

    assert garden["length_ft"] >= 5

print("Test 5: Multiple garden verification - PASS")


# Test 6: Missing practical constraints

context = make_context(
    apply_practical=False
)

solver = solve(context)

report = verify_solved_practical_dimensions(
    context,
    solver,
)

assert not report["success"]

missing = [
    violation
    for violation in report["violations"]
    if violation["type"]
    == "missing_practical_constraints"
]

assert len(missing) == len(
    context["room_ids"]
)

print("Test 6: Missing constraints detection - PASS")


# Test 7: Minimum width violation detection

context = make_context(
    apply_practical=False
)

living = context["room_variables"]["living_1"]

context["model"].add(
    living["width"] == 12
)

solver = solve(context)

report = verify_solved_practical_dimensions(
    context,
    solver,
)

assert any(
    violation["room_id"] == "living_1"
    and violation["type"]
    == "minimum_width_violation"
    for violation in report["violations"]
)

print("Test 7: Minimum width detection - PASS")


# Test 8: Minimum length violation detection

context = make_context(
    apply_practical=False
)

living = context["room_variables"]["living_1"]

context["model"].add(
    living["length"] == 12
)

solver = solve(context)

report = verify_solved_practical_dimensions(
    context,
    solver,
)

assert any(
    violation["room_id"] == "living_1"
    and violation["type"]
    == "minimum_length_violation"
    for violation in report["violations"]
)

print("Test 8: Minimum length detection - PASS")


# Test 9: Maximum width violation detection

context = make_context(
    apply_practical=False
)

master = context["room_variables"]["master_1"]

context["model"].add(
    master["width"] == 252
)

solver = solve(context)

report = verify_solved_practical_dimensions(
    context,
    solver,
)

assert any(
    violation["room_id"] == "master_1"
    and violation["type"]
    == "maximum_width_violation"
    for violation in report["violations"]
)

print("Test 9: Maximum width detection - PASS")


# Test 10: Maximum length violation detection

context = make_context(
    apply_practical=False
)

master = context["room_variables"]["master_1"]

context["model"].add(
    master["length"] == 276
)

solver = solve(context)

report = verify_solved_practical_dimensions(
    context,
    solver,
)

assert any(
    violation["room_id"] == "master_1"
    and violation["type"]
    == "maximum_length_violation"
    for violation in report["violations"]
)

print("Test 10: Maximum length detection - PASS")


# Test 11: Independent requirement verification

context = make_context()

solver = solve(context)

living = context["room_variables"]["living_1"]

actual_width = solver.value(
    living["width"]
)

room = context["room_lookup"]["living_1"]

guidelines = room["bounds"]["physical_guidelines"]

# Change the expected guideline after solving.
# This simulates a discrepancy in requirements.

guidelines["min_width_ft"] = (
    actual_width + 1
) / 12

guidelines["max_width_ft"] = max(
    guidelines["max_width_ft"],
    guidelines["min_width_ft"],
)

report = verify_solved_practical_dimensions(
    context,
    solver,
)

assert not report["success"]

assert any(
    violation["room_id"] == "living_1"
    and violation["type"]
    == "minimum_width_violation"
    for violation in report["violations"]
)

print("Test 11: Independent requirement check - PASS")


# Test 12: Combined verification

context = make_context()

solver = solve(context)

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

assert dimension_report["success"]

assert area_report["success"]

assert boundary_report["success"]

print("Test 12: Combined verification - PASS")


# Final summary

print("\n===== COMBINED VERIFICATION SUMMARY =====")

print(
    "Practical dimensions:",
    dimension_report["success"],
)

print(
    "Mandatory areas:",
    area_report["success"],
)

print(
    "Plot containment:",
    boundary_report["success"],
)

print(
    "Checked rooms:",
    dimension_report["checked_rooms"],
)

print(
    "Dimension violations:",
    dimension_report["violation_count"],
)


print("\n===== VERIFIED ROOM DIMENSIONS =====")

for room in dimension_report["rooms"]:

    print(
        f"{room['room_id']} | "
        f"{room['width_ft']:.2f} x "
        f"{room['length_ft']:.2f} ft | "
        f"{room['area_sqft']:.2f} sqft | "
        f"Valid: {room['success']}"
    )


print(
    "\nAll practical dimension "
    "verification tests passed!"
)
