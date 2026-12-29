
from copy import deepcopy

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (
    initialize_spatial_solver,
    create_cp_sat_solver,
    create_all_room_geometry_variables,
    calculate_derived_geometry_domains,
    create_room_derived_geometry_variables,
    create_all_room_derived_geometry_variables,
    get_complete_geometry_variable_summary,
)


print("\n===== DERIVED GEOMETRY VARIABLE TESTS =====")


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
            "dimensions": {
                "width": 9,
                "unit": "ft",
                "mode": "minimum",
            },
        },
        {
            "id": "bathroom_1",
            "type": "Bathroom",
            "attached_to": "master_1",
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


def expect_value_error(function):

    try:
        function()

    except ValueError:
        return

    raise AssertionError(
        "Expected ValueError was not raised."
    )


def make_context():

    context = initialize_spatial_solver(
        raw_spec
    )

    create_all_room_geometry_variables(
        context
    )

    return context


def make_complete_context():

    context = make_context()

    create_all_room_derived_geometry_variables(
        context
    )

    return context


# ==========================================
# Test 1: Derived geometry domains
# ==========================================

context = make_context()

master = context["room_variables"]["master_1"]

domains = calculate_derived_geometry_domains(
    master
)

assert domains["x_end"] == [144, 480]

assert domains["y_end"] == [168, 720]

assert domains["center_x2"] == [144, 816]

assert domains["center_y2"] == [168, 1272]

assert domains["area"] == [24192, 24192]

print("Test 1: Derived geometry domains - PASS")


# ==========================================
# Test 2: Individual derived variables
# ==========================================

master = create_room_derived_geometry_variables(
    context,
    "master_1",
)

for name in (
    "x_end",
    "y_end",
    "center_x2",
    "center_y2",
    "area",
):

    assert isinstance(
        master[name],
        cp_model.IntVar,
    )

print("Test 2: Individual derived variables - PASS")


# ==========================================
# Test 3: Derived variable naming
# ==========================================

assert master["x_end"].name == "master_1_x_end"

assert master["y_end"].name == "master_1_y_end"

assert master["area"].name == "master_1_area"

assert master["center_x2"].name == (
    "master_1_center_x2"
)

print("Test 3: Variable naming - PASS")


# ==========================================
# Test 4: Duplicate creation rejection
# ==========================================

expect_value_error(
    lambda: create_room_derived_geometry_variables(
        context,
        "master_1",
    )
)

print("Test 4: Duplicate creation rejection - PASS")


# ==========================================
# Test 5: Unknown room rejection
# ==========================================

expect_value_error(
    lambda: create_room_derived_geometry_variables(
        context,
        "unknown_room",
    )
)

print("Test 5: Unknown room rejection - PASS")


# ==========================================
# Test 6: Missing basic geometry rejection
# ==========================================

empty_context = initialize_spatial_solver(
    raw_spec
)

expect_value_error(
    lambda: create_all_room_derived_geometry_variables(
        empty_context
    )
)

print("Test 6: Missing basic geometry - PASS")


# ==========================================
# Test 7: Dynamic creation for all rooms
# ==========================================

context = make_complete_context()

variables = context["room_variables"]

assert len(variables) == 7

assert all(
    "derived_domains" in room
    for room in variables.values()
)

print("Test 7: Dynamic derived creation - PASS")


# ==========================================
# Test 8: Total geometry variable count
# ==========================================

summary = get_complete_geometry_variable_summary(
    context
)

assert summary["basic_variables"] == 28

assert summary["derived_variables"] == 35

assert summary["total_geometry_variables"] == 63

assert len(
    context["model"].proto.variables
) == 63

print("Test 8: Geometry variable count - PASS")


# ==========================================
# Test 9: Geometry definition constraints
# ==========================================

assert summary[
    "geometry_definition_constraints"
] == 35

assert len(
    context["model"].proto.constraints
) == 35

print("Test 9: Geometry constraints - PASS")


# ==========================================
# Test 10: Architectural space variables
# ==========================================

for room_id in (
    "garden_1",
    "parking_1",
):

    assert "area" in variables[room_id]

    assert "x_end" in variables[room_id]

    assert "center_x2" in variables[room_id]

print("Test 10: Architectural space variables - PASS")


# ==========================================
# Test 11: Repeated initialization
# ==========================================

expect_value_error(
    lambda: create_all_room_derived_geometry_variables(
        context
    )
)

print("Test 11: Repeated initialization - PASS")


# ==========================================
# Test 12: Solve known room geometry
# ==========================================

model = context["model"]

master = variables["master_1"]

model.add(
    master["x"] == 120
)

model.add(
    master["y"] == 180
)

solver = create_cp_sat_solver({
    "timeout_seconds": 5,
    "num_search_workers": 1,
})

status = solver.solve(model)

assert status in (
    cp_model.OPTIMAL,
    cp_model.FEASIBLE,
)

assert solver.value(master["width"]) == 144

assert solver.value(master["length"]) == 168

assert solver.value(master["x_end"]) == 264

assert solver.value(master["y_end"]) == 348

assert solver.value(master["center_x2"]) == 384

assert solver.value(master["center_y2"]) == 528

assert solver.value(master["area"]) == 24192

print("Test 12: Known room geometry - PASS")


# ==========================================
# Test 13: Half-inch center precision
# ==========================================

odd_context = make_complete_context()

odd_model = odd_context["model"]

living = odd_context[
    "room_variables"
]["living_1"]

odd_model.add(living["x"] == 20)

odd_model.add(living["y"] == 30)

odd_model.add(living["width"] == 101)

odd_model.add(living["length"] == 121)

odd_solver = create_cp_sat_solver({
    "timeout_seconds": 5,
    "num_search_workers": 1,
})

status = odd_solver.solve(
    odd_model
)

assert status in (
    cp_model.OPTIMAL,
    cp_model.FEASIBLE,
)

assert odd_solver.value(
    living["center_x2"]
) == 141

assert odd_solver.value(
    living["center_y2"]
) == 181

assert odd_solver.value(
    living["center_x2"]
) / 2 == 70.5

assert odd_solver.value(
    living["center_y2"]
) / 2 == 90.5

print("Test 13: Half-inch center precision - PASS")


# ==========================================
# Test 14: Dynamic area multiplication
# ==========================================

assert odd_solver.value(
    living["area"]
) == 101 * 121

assert odd_solver.value(
    living["area"]
) == 12221

print("Test 14: Dynamic area multiplication - PASS")


# ==========================================
# Test 15: Reject inconsistent endpoint
# ==========================================

invalid_context = make_complete_context()

invalid_model = invalid_context["model"]

invalid_master = invalid_context[
    "room_variables"
]["master_1"]

invalid_model.add(
    invalid_master["x"] == 120
)

# Correct endpoint must be 264.

invalid_model.add(
    invalid_master["x_end"] == 265
)

invalid_solver = create_cp_sat_solver({
    "timeout_seconds": 5,
    "num_search_workers": 1,
})

status = invalid_solver.solve(
    invalid_model
)

assert status == cp_model.INFEASIBLE

print("Test 15: Inconsistent endpoint rejection - PASS")


# ==========================================
# Test 16: Reject inconsistent area
# ==========================================

invalid_context = make_complete_context()

invalid_model = invalid_context["model"]

invalid_living = invalid_context[
    "room_variables"
]["living_1"]

invalid_model.add(
    invalid_living["width"] == 100
)

invalid_model.add(
    invalid_living["length"] == 120
)

# Correct area must be 12000.

invalid_model.add(
    invalid_living["area"] == 12001
)

invalid_solver = create_cp_sat_solver({
    "timeout_seconds": 5,
    "num_search_workers": 1,
})

status = invalid_solver.solve(
    invalid_model
)

assert status == cp_model.INFEASIBLE

print("Test 16: Inconsistent area rejection - PASS")


# ==========================================
# Test 17: Dynamic additional rooms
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

larger_context = initialize_spatial_solver(
    larger_spec
)

create_all_room_geometry_variables(
    larger_context
)

create_all_room_derived_geometry_variables(
    larger_context
)

larger_summary = (
    get_complete_geometry_variable_summary(
        larger_context
    )
)

assert larger_summary["total_rooms"] == 9

assert larger_summary["basic_variables"] == 36

assert larger_summary["derived_variables"] == 45

assert larger_summary[
    "total_geometry_variables"
] == 81

print("Test 17: Dynamic additional rooms - PASS")


# ==========================================
# Test 18: Independent geometry verification
# ==========================================

for room_id, room in variables.items():

    x = solver.value(room["x"])

    y = solver.value(room["y"])

    width = solver.value(room["width"])

    length = solver.value(room["length"])

    assert solver.value(
        room["x_end"]
    ) == x + width

    assert solver.value(
        room["y_end"]
    ) == y + length

    assert solver.value(
        room["center_x2"]
    ) == 2 * x + width

    assert solver.value(
        room["center_y2"]
    ) == 2 * y + length

    assert solver.value(
        room["area"]
    ) == width * length

print("Test 18: Independent geometry verification - PASS")


# ==========================================
# Display summary
# ==========================================

print("\n===== COMPLETE GEOMETRY SUMMARY =====")

print("Total rooms:", summary["total_rooms"])

print("Basic variables:", summary["basic_variables"])

print("Derived variables:", summary["derived_variables"])

print(
    "Total geometry variables:",
    summary["total_geometry_variables"],
)

print(
    "Geometry definition constraints:",
    summary["geometry_definition_constraints"],
)

print("\n===== SOLVED MASTER BEDROOM =====")

for name in (
    "x",
    "y",
    "width",
    "length",
    "x_end",
    "y_end",
    "center_x2",
    "center_y2",
    "area",
):

    print(
        f"{name}:",
        solver.value(master[name]),
    )

print(
    "Area in sqft:",
    solver.value(master["area"]) / 144,
)

print("\nAll derived geometry variable tests passed!")
