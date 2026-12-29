
from copy import deepcopy

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    create_cp_sat_solver,
    add_all_plot_boundary_constraints,
    validate_mandatory_area_domains,
    get_mandatory_area_summary,
    verify_solved_mandatory_areas,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


print("\n===== MANDATORY AREA CONSTRAINT TESTS =====")


# ==========================================
# Sample architectural specification
# ==========================================

raw_spec = {
    "plot": {
        "width": 40,
        "length": 60,
        "unit": "ft",
    },

    "house_type": "1BHK",

    "rooms": [
        {
            "id": "living_1",
            "type": "LivingRoom",
            "area": {
                "value": 200,
                "unit": "sqft",
                "mode": "preferred",
                "priority": "soft",
                "weight": 7,
            },
        },
        {
            "id": "master_1",
            "type": "MasterRoom",
            "area": {
                "value": 168,
                "unit": "sqft",
                "mode": "exact",
            },
        },
        {
            "id": "kitchen_1",
            "type": "Kitchen",
        },
        {
            "id": "bathroom_1",
            "type": "Bathroom",
            "area": {
                "value": 60,
                "unit": "sqft",
                "mode": "maximum",
            },
        },
        {
            "id": "garden_1",
            "type": "Garden",
            "area": {
                "value": 120,
                "unit": "sqft",
                "mode": "minimum",
            },
        },
        {
            "id": "parking_1",
            "type": "Parking",
        },
    ],

    "relationships": [],
}


def make_context(spec=None):

    if spec is None:

        spec = raw_spec

    context = build_geometry_model(
        spec,
        config={
            "timeout_seconds": 10,
            "num_search_workers": 1,
        },
    )

    add_all_plot_boundary_constraints(context)

    return context


def solve_context(context):

    solver = create_cp_sat_solver(
        context["config"]
    )

    status = solver.solve(
        context["model"]
    )

    return solver, status


def assert_feasible(status):

    assert status in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE,
    )


def expect_value_error(function):

    try:

        function()

    except ValueError:

        return

    raise AssertionError(
        "Expected ValueError was not raised."
    )


# ==========================================
# Test 1: Mandatory area domain validation
# ==========================================

context = make_context()

assert validate_mandatory_area_domains(context)

print("Test 1: Area domain validation - PASS")


# ==========================================
# Test 2: Exact area domain
# ==========================================

master = context["room_variables"]["master_1"]

assert list(master["area"].proto.domain) == [
    24192,
    24192,
]

print("Test 2: Exact area domain - PASS")


# ==========================================
# Test 3: Minimum area domain
# ==========================================

garden = context["room_variables"]["garden_1"]

assert list(garden["area"].proto.domain)[0] == 17280

print("Test 3: Minimum area domain - PASS")


# ==========================================
# Test 4: Maximum area domain
# ==========================================

bathroom = context["room_variables"]["bathroom_1"]

assert list(bathroom["area"].proto.domain)[-1] == 8640

print("Test 4: Maximum area domain - PASS")


# ==========================================
# Test 5: Soft area remains flexible
# ==========================================

living = context["room_variables"]["living_1"]

domain = list(living["area"].proto.domain)

assert domain[0] < 200 * 144 < domain[-1]

print("Test 5: Soft area flexibility - PASS")


# ==========================================
# Test 6: Mandatory area summary
# ==========================================

summary = get_mandatory_area_summary(context)

assert summary["total_rooms"] == 6

assert summary["explicit_hard_area_requirements"] == 3

assert summary["area_domains_valid"]

print("Test 6: Mandatory area summary - PASS")


# ==========================================
# Test 7: Exact area solving
# ==========================================

context = make_context()

master = context["room_variables"]["master_1"]

solver, status = solve_context(context)

assert_feasible(status)

assert solver.value(master["area"]) == 24192

print("Test 7: Exact area solving - PASS")


# ==========================================
# Test 8: Exact area violation rejection
# ==========================================

context = make_context()

master = context["room_variables"]["master_1"]

context["model"].add(
    master["area"] == 24191
)

solver, status = solve_context(context)

assert status == cp_model.INFEASIBLE

print("Test 8: Exact area violation - PASS")


# ==========================================
# Test 9: Minimum area violation rejection
# ==========================================

context = make_context()

garden = context["room_variables"]["garden_1"]

context["model"].add(
    garden["area"] == 17279
)

solver, status = solve_context(context)

assert status == cp_model.INFEASIBLE

print("Test 9: Minimum area violation - PASS")


# ==========================================
# Test 10: Maximum area violation rejection
# ==========================================

context = make_context()

bathroom = context["room_variables"]["bathroom_1"]

context["model"].add(
    bathroom["area"] == 8641
)

solver, status = solve_context(context)

assert status == cp_model.INFEASIBLE

print("Test 10: Maximum area violation - PASS")


# ==========================================
# Test 11: Valid dynamic garden dimensions
# ==========================================

context = make_context()

garden = context["room_variables"]["garden_1"]

model = context["model"]

# 10 ft x 12 ft = 120 sqft.

model.add(garden["width"] == 120)

model.add(garden["length"] == 144)

solver, status = solve_context(context)

assert_feasible(status)

assert solver.value(garden["area"]) == 17280

print("Test 11: Valid garden dimensions - PASS")


# ==========================================
# Test 12: Invalid dynamic garden dimensions
# ==========================================

context = make_context()

garden = context["room_variables"]["garden_1"]

model = context["model"]

# 10 ft x 10 ft = 100 sqft.
# User requires at least 120 sqft.

model.add(garden["width"] == 120)

model.add(garden["length"] == 120)

solver, status = solve_context(context)

assert status == cp_model.INFEASIBLE

print("Test 12: Invalid garden dimensions - PASS")


# ==========================================
# Test 13: Valid maximum bathroom area
# ==========================================

context = make_context()

bathroom = context["room_variables"]["bathroom_1"]

model = context["model"]

# 6 ft x 10 ft = 60 sqft.

model.add(bathroom["width"] == 72)

model.add(bathroom["length"] == 120)

solver, status = solve_context(context)

assert_feasible(status)

assert solver.value(bathroom["area"]) == 8640

print("Test 13: Maximum area equality - PASS")


# ==========================================
# Test 14: Soft preference is not mandatory
# ==========================================

context = make_context()

living = context["room_variables"]["living_1"]

model = context["model"]

# 10 ft x 15 ft = 150 sqft.
# Preferred area is 200 sqft.

model.add(living["width"] == 120)

model.add(living["length"] == 180)

solver, status = solve_context(context)

assert_feasible(status)

assert solver.value(living["area"]) == 21600

print("Test 14: Soft preference flexibility - PASS")


# ==========================================
# Test 15: Independent area verification
# ==========================================

context = make_context()

solver, status = solve_context(context)

assert_feasible(status)

verification = verify_solved_mandatory_areas(
    context,
    solver,
)

assert verification["success"]

assert verification["checked_rooms"] == 6

assert verification["violation_count"] == 0

print("Test 15: Independent verification - PASS")


# ==========================================
# Test 16: Conflicting dimensions and area
# ==========================================

invalid_spec = deepcopy(raw_spec)

master = next(
    room
    for room in invalid_spec["rooms"]
    if room["id"] == "master_1"
)

# Dimensions imply 120 sqft,
# but exact area requires 168 sqft.

master["dimensions"] = {
    "width": 10,
    "length": 12,
    "unit": "ft",
    "mode": "exact",
}

expect_value_error(
    lambda: make_context(invalid_spec)
)

print("Test 16: Conflicting requirements - PASS")


# ==========================================
# Test 17: No redundant constraints
# ==========================================

context = make_context()

before = len(context["model"].proto.constraints)

validate_mandatory_area_domains(context)

get_mandatory_area_summary(context)

after = len(context["model"].proto.constraints)

assert before == after

print("Test 17: No redundant constraints - PASS")


# ==========================================
# Test 18: Independent violation detection
# ==========================================

context = make_context()

solver, status = solve_context(context)

assert_feasible(status)

# Simulate inconsistent prepared requirements
# after solving to test the independent verifier.

garden = next(
    room
    for room in context["prepared_inputs"]["rooms"]
    if room["id"] == "garden_1"
)

actual_area = solver.value(
    context["room_variables"]["garden_1"]["area"]
)

garden["bounds"]["min_area"] = actual_area + 1

verification = verify_solved_mandatory_areas(
    context,
    solver,
)

assert not verification["success"]

assert any(
    violation["room_id"] == "garden_1"
    and violation["type"] == "minimum_area_violation"
    for violation in verification["violations"]
)

print("Test 18: Independent violation detection - PASS")


# ==========================================
# Test 19: Diverse house configurations
# ==========================================

print("\n--- Diverse mandatory area checks ---")

for name, specification, validator in VALID_CASES:

    context = make_context(specification)

    validator(context["prepared_inputs"])

    assert validate_mandatory_area_domains(
        context
    )

    solver, status = solve_context(context)

    assert_feasible(status)

    verification = verify_solved_mandatory_areas(
        context,
        solver,
    )

    assert verification["success"]

    print(
        f"  {name}: "
        f"{verification['checked_rooms']} rooms "
        "verified - PASS"
    )

print("\nTest 19: Diverse configurations - PASS")


# ==========================================
# Final summary
# ==========================================

context = make_context()

summary = get_mandatory_area_summary(context)

solver, status = solve_context(context)

assert_feasible(status)

verification = verify_solved_mandatory_areas(
    context,
    solver,
)

print("\n===== MANDATORY AREA SUMMARY =====")

print("Total rooms:", summary["total_rooms"])

print(
    "Explicit hard area requirements:",
    summary["explicit_hard_area_requirements"],
)

print(
    "Area domains valid:",
    summary["area_domains_valid"],
)

print("\n===== SOLVED ROOM AREAS =====")

for room in verification["rooms"]:

    print(
        f"{room['room_id']} | "
        f"{room['width_ft']:.2f} x "
        f"{room['length_ft']:.2f} ft | "
        f"{room['area_sqft']:.2f} sqft"
    )

print("\n===== AREA VERIFICATION =====")

print("Success:", verification["success"])

print("Checked rooms:", verification["checked_rooms"])

print("Violations:", verification["violation_count"])

print("\nAll mandatory area constraint tests passed!")
