
from copy import deepcopy

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (
    initialize_spatial_solver,
    create_cp_sat_solver,
    create_all_room_geometry_variables,
    create_all_room_derived_geometry_variables,
    validate_room_interval_prerequisites,
    create_room_interval_variables,
    create_all_room_interval_variables,
    get_room_interval_summary,
    get_complete_geometry_variable_summary,
)


print("\n===== ROOM INTERVAL VARIABLE TESTS =====")


# ==========================================
# Sample architectural specification
# ==========================================

raw_spec = {
    "plot": {
        "width": 40,
        "length": 60,
        "unit": "ft",
    },

    "house_type": "2BHK",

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
            "id": "common_1",
            "type": "CommonRoom",
        },
        {
            "id": "kitchen_1",
            "type": "Kitchen",
        },
        {
            "id": "bathroom_1",
            "type": "Bathroom",
            "attached_to": "master_1",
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


def make_context(spec=None):

    if spec is None:
        spec = raw_spec

    context = initialize_spatial_solver(spec)

    create_all_room_geometry_variables(
        context
    )

    create_all_room_derived_geometry_variables(
        context
    )

    return context


def make_interval_context(spec=None):

    context = make_context(spec)

    create_all_room_interval_variables(
        context
    )

    return context


def make_solver():

    return create_cp_sat_solver({
        "timeout_seconds": 5,
        "num_search_workers": 1,
    })


# ==========================================
# Test 1: Interval prerequisites
# ==========================================

context = make_context()

assert validate_room_interval_prerequisites(
    context,
    "master_1",
)

print("Test 1: Interval prerequisites - PASS")


# ==========================================
# Test 2: Individual interval creation
# ==========================================

master = create_room_interval_variables(
    context,
    "master_1",
)

assert isinstance(
    master["x_interval"],
    cp_model.IntervalVar,
)

assert isinstance(
    master["y_interval"],
    cp_model.IntervalVar,
)

print("Test 2: Individual interval creation - PASS")


# ==========================================
# Test 3: Interval naming
# ==========================================

assert master["x_interval"].name == (
    "master_1_x_interval"
)

assert master["y_interval"].name == (
    "master_1_y_interval"
)

print("Test 3: Interval naming - PASS")


# ==========================================
# Test 4: Duplicate interval rejection
# ==========================================

expect_value_error(
    lambda: create_room_interval_variables(
        context,
        "master_1",
    )
)

print("Test 4: Duplicate interval rejection - PASS")


# ==========================================
# Test 5: Unknown room rejection
# ==========================================

expect_value_error(
    lambda: create_room_interval_variables(
        context,
        "unknown_room",
    )
)

print("Test 5: Unknown room rejection - PASS")


# ==========================================
# Test 6: Missing geometry rejection
# ==========================================

empty_context = initialize_spatial_solver(
    raw_spec
)

expect_value_error(
    lambda: create_all_room_interval_variables(
        empty_context
    )
)

print("Test 6: Missing geometry rejection - PASS")


# ==========================================
# Test 7: Missing derived variables
# ==========================================

basic_context = initialize_spatial_solver(
    raw_spec
)

create_all_room_geometry_variables(
    basic_context
)

expect_value_error(
    lambda: create_all_room_interval_variables(
        basic_context
    )
)

assert basic_context["x_intervals"] == []

assert basic_context["y_intervals"] == []

print("Test 7: Missing derived variables - PASS")


# ==========================================
# Test 8: Dynamic interval creation
# ==========================================

context = make_interval_context()

variables = context["room_variables"]

assert len(context["x_intervals"]) == 7

assert len(context["y_intervals"]) == 7

print("Test 8: Dynamic interval creation - PASS")


# ==========================================
# Test 9: Interval pairing order
# ==========================================

for index, room_id in enumerate(
    context["room_ids"]
):

    assert (
        context["x_intervals"][index].name
        == f"{room_id}_x_interval"
    )

    assert (
        context["y_intervals"][index].name
        == f"{room_id}_y_interval"
    )

print("Test 9: Interval pairing order - PASS")


# ==========================================
# Test 10: Architectural space intervals
# ==========================================

for room_id in (
    "garden_1",
    "parking_1",
):

    assert "x_interval" in variables[room_id]

    assert "y_interval" in variables[room_id]

print("Test 10: Architectural space intervals - PASS")


# ==========================================
# Test 11: Interval summary
# ==========================================

summary = get_room_interval_summary(
    context
)

assert summary["total_rooms"] == 7

assert summary["initialized_rooms"] == 7

assert summary["x_interval_count"] == 7

assert summary["y_interval_count"] == 7

assert summary["total_intervals"] == 14

print("Test 11: Interval summary - PASS")


# ==========================================
# Test 12: Geometry variable preservation
# ==========================================

geometry_summary = (
    get_complete_geometry_variable_summary(
        context
    )
)

assert geometry_summary[
    "total_geometry_variables"
] == 63

assert geometry_summary[
    "geometry_definition_constraints"
] == 35

assert len(
    context["model"].proto.variables
) == 63

print("Test 12: Geometry variable preservation - PASS")


# ==========================================
# Test 13: Interval constraint registry
# ==========================================

interval_constraints = [
    constraint
    for constraint in context[
        "constraint_registry"
    ]
    if constraint["category"]
    == "interval_definition"
]

assert len(interval_constraints) == 14

assert len(
    context["constraint_registry"]
) == 49

assert len(
    context["model"].proto.constraints
) == 49

print("Test 13: Interval constraint registry - PASS")


# ==========================================
# Test 14: Repeated initialization
# ==========================================

expect_value_error(
    lambda: create_all_room_interval_variables(
        context
    )
)

print("Test 14: Repeated initialization - PASS")


# ==========================================
# Test 15: Actual interval solving
# ==========================================

model = context["model"]

master = variables["master_1"]

model.add(master["x"] == 120)

model.add(master["y"] == 180)

solver = make_solver()

status = solver.solve(model)

assert status in (
    cp_model.OPTIMAL,
    cp_model.FEASIBLE,
)

x_interval = master["x_interval"]

y_interval = master["y_interval"]

assert solver.value(
    x_interval.start_expr()
) == 120

assert solver.value(
    x_interval.size_expr()
) == 144

assert solver.value(
    x_interval.end_expr()
) == 264

assert solver.value(
    y_interval.start_expr()
) == 180

assert solver.value(
    y_interval.size_expr()
) == 168

assert solver.value(
    y_interval.end_expr()
) == 348

print("Test 15: Actual interval solving - PASS")


# ==========================================
# Test 16: Dynamic additional rooms
# ==========================================

larger_spec = deepcopy(raw_spec)

larger_spec["rooms"].extend([
    {
        "id": "garden_2",
        "type": "Garden",
    },
    {
        "id": "pooja_1",
        "type": "PoojaRoom",
    },
])

larger_context = make_interval_context(
    larger_spec
)

larger_summary = get_room_interval_summary(
    larger_context
)

assert larger_summary["total_rooms"] == 9

assert larger_summary["total_intervals"] == 18

print("Test 16: Dynamic additional rooms - PASS")


# ==========================================
# Test 17: Non-overlap compatibility
# ==========================================

# This is an isolated test model.
# We are NOT adding the production
# non-overlap constraint yet.

overlap_context = make_interval_context()

overlap_model = overlap_context["model"]

overlap_variables = overlap_context[
    "room_variables"
]

living = overlap_variables["living_1"]

master_test = overlap_variables["master_1"]

# Force two rooms to occupy overlapping
# rectangles.

overlap_model.add(living["x"] == 0)

overlap_model.add(living["y"] == 0)

overlap_model.add(living["width"] == 120)

overlap_model.add(living["length"] == 120)

overlap_model.add(master_test["x"] == 60)

overlap_model.add(master_test["y"] == 60)

# Before non-overlap, the model permits this.

before_solver = make_solver()

before_status = before_solver.solve(
    overlap_model
)

assert before_status in (
    cp_model.OPTIMAL,
    cp_model.FEASIBLE,
)

# Add non-overlap only to this test model.

overlap_model.add_no_overlap_2d(
    overlap_context["x_intervals"],
    overlap_context["y_intervals"],
)

after_solver = make_solver()

after_status = after_solver.solve(
    overlap_model
)

assert after_status == cp_model.INFEASIBLE

print("Test 17: Non-overlap compatibility - PASS")


# ==========================================
# Test 18: Shared boundary compatibility
# ==========================================

touch_context = make_interval_context()

touch_model = touch_context["model"]

touch_variables = touch_context[
    "room_variables"
]

living = touch_variables["living_1"]

master_touch = touch_variables["master_1"]

touch_model.add(living["x"] == 0)

touch_model.add(living["y"] == 0)

touch_model.add(living["width"] == 120)

touch_model.add(living["length"] == 120)

# Master starts exactly where living ends.

touch_model.add(master_touch["x"] == 120)

touch_model.add(master_touch["y"] == 0)

touch_model.add_no_overlap_2d(
    touch_context["x_intervals"],
    touch_context["y_intervals"],
)

touch_solver = make_solver()

touch_status = touch_solver.solve(
    touch_model
)

assert touch_status in (
    cp_model.OPTIMAL,
    cp_model.FEASIBLE,
)

assert touch_solver.value(
    living["x_end"]
) == touch_solver.value(
    master_touch["x"]
)

print("Test 18: Shared boundary compatibility - PASS")


# ==========================================
# Display final summary
# ==========================================

print("\n===== ROOM INTERVAL SUMMARY =====")

print("Total rooms:", summary["total_rooms"])

print("X intervals:", summary["x_interval_count"])

print("Y intervals:", summary["y_interval_count"])

print("Total intervals:", summary["total_intervals"])

print(
    "Integer geometry variables:",
    geometry_summary["total_geometry_variables"],
)

print(
    "Registered constraints:",
    len(context["constraint_registry"]),
)

print("\n===== MASTER BEDROOM INTERVALS =====")

print(
    "X interval:",
    [
        solver.value(x_interval.start_expr()),
        solver.value(x_interval.end_expr()),
    ],
)

print(
    "Y interval:",
    [
        solver.value(y_interval.start_expr()),
        solver.value(y_interval.end_expr()),
    ],
)

print("\nAll room interval variable tests passed!")
