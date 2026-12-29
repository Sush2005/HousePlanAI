
from copy import deepcopy

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (
    initialize_spatial_solver,
    create_cp_sat_solver,
    validate_geometry_variable_bounds,
    calculate_room_position_domains,
    create_room_geometry_variables,
    create_all_room_geometry_variables,
    get_geometry_variable_summary,
)


print("\n===== ROOM GEOMETRY VARIABLE TESTS =====")


# ==========================================
# 1. Sample architectural specification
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
            "size": "large",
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
            "dimensions": {
                "width": 6,
                "length": 8,
                "unit": "ft",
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


def expect_value_error(function):

    try:
        function()

    except ValueError:
        return

    raise AssertionError(
        "Expected ValueError was not raised."
    )


context = initialize_spatial_solver(
    raw_spec
)


# ==========================================
# Test 1: Valid geometry bounds
# ==========================================

for room in context["room_lookup"].values():

    assert validate_geometry_variable_bounds(
        room,
        context["plot"],
    )

print("Test 1: Geometry bound validation - PASS")


# ==========================================
# Test 2: Position domains
# ==========================================

master_room = context[
    "room_lookup"
]["master_1"]

domains = calculate_room_position_domains(
    master_room,
    context["plot"],
)

assert domains["min_x"] == 0

assert domains["max_x"] == 336

assert domains["min_y"] == 0

assert domains["max_y"] == 552

print("Test 2: Position domains - PASS")


# ==========================================
# Test 3: Individual room creation
# ==========================================

master = create_room_geometry_variables(
    context,
    "master_1",
)

assert "master_1" in context["room_variables"]

assert isinstance(
    master["x"],
    cp_model.IntVar,
)

assert isinstance(
    master["width"],
    cp_model.IntVar,
)

print("Test 3: Individual room creation - PASS")


# ==========================================
# Test 4: Exact dimension domains
# ==========================================

assert master["domains"]["width"] == [
    144, 144
]

assert master["domains"]["length"] == [
    168, 168
]

print("Test 4: Exact dimension domains - PASS")


# ==========================================
# Test 5: Variable names
# ==========================================

assert master["x"].name == "master_1_x"

assert master["y"].name == "master_1_y"

assert master["width"].name == "master_1_width"

assert master["length"].name == "master_1_length"

print("Test 5: Variable naming - PASS")


# ==========================================
# Test 6: Reject duplicate creation
# ==========================================

expect_value_error(
    lambda: create_room_geometry_variables(
        context,
        "master_1",
    )
)

print("Test 6: Duplicate creation rejection - PASS")


# ==========================================
# Test 7: Reject unknown room
# ==========================================

expect_value_error(
    lambda: create_room_geometry_variables(
        context,
        "unknown_room",
    )
)

print("Test 7: Unknown room rejection - PASS")


# ==========================================
# Test 8: Dynamic creation of all rooms
# ==========================================

context = initialize_spatial_solver(
    raw_spec
)

create_all_room_geometry_variables(
    context
)

variables = context["room_variables"]

assert len(variables) == 7

assert set(variables) == set(
    context["room_ids"]
)

print("Test 8: Dynamic room creation - PASS")


# ==========================================
# Test 9: Minimum width preservation
# ==========================================

kitchen = variables["kitchen_1"]

assert kitchen["domains"]["width"][0] == 108

assert kitchen["domains"]["width"][1] == 480

print("Test 9: Minimum width domain - PASS")


# ==========================================
# Test 10: Maximum dimension preservation
# ==========================================

bathroom = variables["bathroom_1"]

assert bathroom["domains"]["width"][1] == 72

assert bathroom["domains"]["length"][1] == 96

print("Test 10: Maximum dimension domains - PASS")


# ==========================================
# Test 11: Architectural space variables
# ==========================================

assert "garden_1" in variables

assert "parking_1" in variables

assert variables["garden_1"]["room_type"] == (
    "Garden"
)

assert variables["parking_1"]["room_type"] == (
    "Parking"
)

print("Test 11: Architectural spaces - PASS")


# ==========================================
# Test 12: Geometry variable count
# ==========================================

summary = get_geometry_variable_summary(
    context
)

assert summary["total_rooms"] == 7

assert summary["initialized_rooms"] == 7

assert summary["basic_geometry_variables"] == 28

assert len(
    context["model"].proto.variables
) == 28

print("Test 12: Geometry variable count - PASS")


# ==========================================
# Test 13: Reject repeated initialization
# ==========================================

expect_value_error(
    lambda: create_all_room_geometry_variables(
        context
    )
)

print("Test 13: Repeated initialization - PASS")


# ==========================================
# Test 14: Reject invalid width bounds
# ==========================================

invalid_room = deepcopy(master_room)

invalid_room["bounds"]["min_width"] = 500

expect_value_error(
    lambda: validate_geometry_variable_bounds(
        invalid_room,
        context["plot"],
    )
)

print("Test 14: Invalid width bounds - PASS")


# ==========================================
# Test 15: Reject non-integer bounds
# ==========================================

invalid_room = deepcopy(master_room)

invalid_room["bounds"]["min_width"] = 144.5

expect_value_error(
    lambda: validate_geometry_variable_bounds(
        invalid_room,
        context["plot"],
    )
)

print("Test 15: Non-integer bounds - PASS")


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

larger_context = initialize_spatial_solver(
    larger_spec
)

create_all_room_geometry_variables(
    larger_context
)

larger_summary = get_geometry_variable_summary(
    larger_context
)

assert larger_summary["initialized_rooms"] == 9

assert larger_summary[
    "basic_geometry_variables"
] == 36

assert "garden_2" in larger_context[
    "room_variables"
]

print("Test 16: Dynamic additional rooms - PASS")


# ==========================================
# Test 17: Independent model contexts
# ==========================================

independent = initialize_spatial_solver(
    raw_spec
)

assert independent["room_variables"] == {}

assert independent["model"] is not context["model"]

print("Test 17: Independent contexts - PASS")


# ==========================================
# Test 18: Actual CP-SAT domain solving
# ==========================================

model = context["model"]

master = variables["master_1"]

kitchen = variables["kitchen_1"]

model.add(master["x"] == 120)

model.add(master["y"] == 180)

model.add(kitchen["width"] == 120)

solver = create_cp_sat_solver({
    "timeout_seconds": 5,
    "num_search_workers": 1,
})

status = solver.solve(model)

assert status in (
    cp_model.OPTIMAL,
    cp_model.FEASIBLE,
)

assert solver.value(master["x"]) == 120

assert solver.value(master["y"]) == 180

assert solver.value(master["width"]) == 144

assert solver.value(master["length"]) == 168

assert solver.value(kitchen["width"]) == 120

print("Test 18: CP-SAT domain solving - PASS")


# ==========================================
# Test 19: Reject impossible exact dimension
# ==========================================

# This is a separate mathematical model.

invalid_context = initialize_spatial_solver(
    raw_spec
)

create_all_room_geometry_variables(
    invalid_context
)

invalid_model = invalid_context["model"]

invalid_master = invalid_context[
    "room_variables"
]["master_1"]

# Master width is exactly 144 inches.
# Force an incompatible width.

invalid_model.add(
    invalid_master["width"] == 145
)

invalid_solver = create_cp_sat_solver({
    "timeout_seconds": 5,
    "num_search_workers": 1,
})

invalid_status = invalid_solver.solve(
    invalid_model
)

assert invalid_status == cp_model.INFEASIBLE

print("Test 19: Impossible dimension rejection - PASS")


# ==========================================
# Display geometry summary
# ==========================================

print("\n===== GEOMETRY VARIABLE SUMMARY =====")

print("Total rooms:", summary["total_rooms"])

print(
    "Initialized rooms:",
    summary["initialized_rooms"],
)

print(
    "Basic geometry variables:",
    summary["basic_geometry_variables"],
)

print("Unit:", summary["unit"])

for room in summary["rooms"]:

    print(
        f"\n{room['room_id']} "
        f"({room['room_type']})"
    )

    for name, domain in room["domains"].items():

        print(f"  {name}: {domain}")

print("\nAll room geometry variable tests passed!")
