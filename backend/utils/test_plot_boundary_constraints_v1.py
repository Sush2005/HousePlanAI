
from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    initialize_spatial_solver,
    create_cp_sat_solver,
    validate_boundary_constraint_prerequisites,
    add_room_boundary_constraints,
    add_all_plot_boundary_constraints,
    get_boundary_constraint_summary,
    verify_solved_plot_containment,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


print("\n===== PLOT BOUNDARY CONSTRAINT TESTS =====")


# ==========================================
# 1. Sample architectural specification
# ==========================================

raw_spec = {
    "plot": {
        "width": 30,
        "length": 40,
        "unit": "ft",
    },

    "house_type": "1BHK",

    "rooms": [
        {
            "id": "living_1",
            "type": "LivingRoom",
        },
        {
            "id": "master_1",
            "type": "MasterRoom",
            "dimensions": {
                "width": 12,
                "length": 14,
                "unit": "ft",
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
        },
        {
            "id": "garden_1",
            "type": "Garden",
        },
        {
            "id": "parking_1",
            "type": "Parking",
        },
    ],

    "relationships": [],
}


def expect_value_error(function):

    try:
        function()

    except ValueError:
        return

    raise AssertionError(
        "Expected ValueError was not raised."
    )


def make_context(spec=None, enforce=True):

    if spec is None:
        spec = raw_spec

    context = build_geometry_model(
        spec,
        config={
            "timeout_seconds": 10,
            "num_search_workers": 1,
        },
    )

    if enforce:

        add_all_plot_boundary_constraints(
            context
        )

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


# ==========================================
# Test 1: Boundary prerequisites
# ==========================================

context = make_context(enforce=False)

assert validate_boundary_constraint_prerequisites(
    context
)

print("Test 1: Boundary prerequisites - PASS")


# ==========================================
# Test 2: Individual room containment
# ==========================================

add_room_boundary_constraints(
    context,
    "master_1",
)

summary = get_boundary_constraint_summary(
    context
)

assert summary["covered_rooms"] == 1

assert summary[
    "total_boundary_constraints"
] == 2

print("Test 2: Individual containment - PASS")


# ==========================================
# Test 3: Duplicate room constraint rejection
# ==========================================

expect_value_error(
    lambda: add_room_boundary_constraints(
        context,
        "master_1",
    )
)

print("Test 3: Duplicate constraint rejection - PASS")


# ==========================================
# Test 4: Unknown room rejection
# ==========================================

expect_value_error(
    lambda: add_room_boundary_constraints(
        context,
        "unknown_room",
    )
)

print("Test 4: Unknown room rejection - PASS")


# ==========================================
# Test 5: Incomplete geometry rejection
# ==========================================

empty_context = initialize_spatial_solver(
    raw_spec
)

expect_value_error(
    lambda: add_all_plot_boundary_constraints(
        empty_context
    )
)

print("Test 5: Incomplete geometry rejection - PASS")


# ==========================================
# Test 6: All room boundary constraints
# ==========================================

context = make_context()

summary = get_boundary_constraint_summary(
    context
)

assert summary["total_rooms"] == 6

assert summary["covered_rooms"] == 6

assert summary["horizontal_constraints"] == 6

assert summary["vertical_constraints"] == 6

assert summary[
    "total_boundary_constraints"
] == 12

assert summary["all_rooms_covered"]

print("Test 6: All room containment - PASS")


# ==========================================
# Test 7: Mathematical model constraint count
# ==========================================

# 7 geometry/interval constraints per room.
# 2 additional boundary constraints per room.

assert len(
    context["model"].proto.constraints
) == 54

assert len(
    context["model"].proto.variables
) == 54

assert not context["model"].validate()

print("Test 7: Model constraint count - PASS")


# ==========================================
# Test 8: Repeated initialization rejection
# ==========================================

expect_value_error(
    lambda: add_all_plot_boundary_constraints(
        context
    )
)

print("Test 8: Repeated initialization - PASS")


# ==========================================
# Test 9: Valid room placement
# ==========================================

context = make_context()

master = context["room_variables"]["master_1"]

model = context["model"]

model.add(master["x"] == 120)

model.add(master["y"] == 180)

solver, status = solve_context(context)

assert_feasible(status)

assert solver.value(master["x_end"]) == 264

assert solver.value(master["y_end"]) == 348

print("Test 9: Valid room placement - PASS")


# ==========================================
# Test 10: Right boundary overflow
# ==========================================

context = make_context()

living = context["room_variables"]["living_1"]

model = context["model"]

model.add(living["x"] == 1)

model.add(
    living["width"]
    == context["plot"]["width"]
)

solver, status = solve_context(context)

assert status == cp_model.INFEASIBLE

print("Test 10: Right overflow rejection - PASS")


# ==========================================
# Test 11: Front boundary overflow
# ==========================================

context = make_context()

living = context["room_variables"]["living_1"]

model = context["model"]

model.add(living["y"] == 1)

model.add(
    living["length"]
    == context["plot"]["length"]
)

solver, status = solve_context(context)

assert status == cp_model.INFEASIBLE

print("Test 11: Front overflow rejection - PASS")


# ==========================================
# Test 12: Exact plot boundary contact
# ==========================================

context = make_context()

master = context["room_variables"]["master_1"]

model = context["model"]

# Plot: 360 x 480 inches.
# Master: 144 x 168 inches.

model.add(master["x"] == 216)

model.add(master["y"] == 312)

solver, status = solve_context(context)

assert_feasible(status)

assert solver.value(master["x_end"]) == 360

assert solver.value(master["y_end"]) == 480

print("Test 12: Exact boundary contact - PASS")


# ==========================================
# Test 13: Negative position rejection
# ==========================================

context = make_context()

living = context["room_variables"]["living_1"]

context["model"].add(
    living["x"] == -1
)

solver, status = solve_context(context)

assert status == cp_model.INFEASIBLE

print("Test 13: Negative position rejection - PASS")


# ==========================================
# Test 14: Outdoor space containment
# ==========================================

for room_id in (
    "garden_1",
    "parking_1",
):

    context = make_context()

    room = context["room_variables"][room_id]

    model = context["model"]

    model.add(room["x"] == 1)

    model.add(
        room["width"]
        == context["plot"]["width"]
    )

    solver, status = solve_context(context)

    assert status == cp_model.INFEASIBLE

print("Test 14: Outdoor containment - PASS")


# ==========================================
# Test 15: Independent containment verification
# ==========================================

context = make_context()

solver, status = solve_context(context)

assert_feasible(status)

verification = verify_solved_plot_containment(
    context,
    solver,
)

assert verification["success"]

assert verification["checked_rooms"] == 6

assert verification["violation_count"] == 0

print("Test 15: Independent verification - PASS")


# ==========================================
# Test 16: Independent overflow detection
# ==========================================

# Intentionally solve a model without
# boundary constraints.

context = make_context(enforce=False)

living = context["room_variables"]["living_1"]

model = context["model"]

model.add(living["x"] == 1)

model.add(living["y"] == 1)

model.add(
    living["width"]
    == context["plot"]["width"]
)

model.add(
    living["length"]
    == context["plot"]["length"]
)

solver, status = solve_context(context)

assert_feasible(status)

verification = verify_solved_plot_containment(
    context,
    solver,
)

assert not verification["success"]

living_violations = [
    violation
    for violation in verification["violations"]
    if violation["room_id"] == "living_1"
]

assert len(living_violations) == 2

assert {
    violation["boundary"]
    for violation in living_violations
} == {"right", "front"}

assert all(
    violation["overflow"] == 1
    for violation in living_violations
)

print("Test 16: Independent overflow detection - PASS")


# ==========================================
# Test 17: Diverse house configurations
# ==========================================

print("\n--- Diverse containment checks ---")

for name, specification, validator in VALID_CASES:

    context = make_context(specification)

    validator(
        context["prepared_inputs"]
    )

    solver, status = solve_context(context)

    assert_feasible(status)

    verification = (
        verify_solved_plot_containment(
            context,
            solver,
        )
    )

    assert verification["success"]

    summary = get_boundary_constraint_summary(
        context
    )

    assert summary["all_rooms_covered"]

    assert summary[
        "total_boundary_constraints"
    ] == 2 * len(specification["rooms"])

    print(
        f"  {name}: "
        f"{verification['checked_rooms']} rooms "
        f"contained - PASS"
    )

print("\nTest 17: Diverse configurations - PASS")


# ==========================================
# Display final summary
# ==========================================

context = make_context()

solver, status = solve_context(context)

assert_feasible(status)

summary = get_boundary_constraint_summary(
    context
)

verification = verify_solved_plot_containment(
    context,
    solver,
)

print("\n===== BOUNDARY CONSTRAINT SUMMARY =====")

for key, value in summary.items():

    print(f"{key}: {value}")

print("\n===== CONTAINMENT VERIFICATION =====")

for key, value in verification.items():

    print(f"{key}: {value}")

print(
    "\nAll plot boundary constraint tests passed!"
)
