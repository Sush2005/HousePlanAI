
from copy import deepcopy

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (
    normalize_solver_config,
    create_cp_sat_solver,
    validate_prepared_solver_inputs,
    create_solver_context,
    initialize_spatial_solver,
    prepare_solver_inputs_from_raw_spec,
)


print("\n===== CP-SAT MODEL FOUNDATION TESTS =====")


# ==========================================
# Sample specification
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
            "attached_to": "master_1",
        },
        {
            "id": "garden_1",
            "type": "Garden",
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


# ==========================================
# Test 1: Default configuration
# ==========================================

config = normalize_solver_config()

assert config["timeout_seconds"] == 30.0

assert config["num_search_workers"] == 8

assert config["random_seed"] == 42

assert config["log_search_progress"] is False

print("Test 1: Default configuration - PASS")


# ==========================================
# Test 2: Custom configuration
# ==========================================

custom = normalize_solver_config({
    "timeout_seconds": 60,
    "num_search_workers": 4,
    "random_seed": 100,
    "log_search_progress": True,
})

assert custom["timeout_seconds"] == 60

assert custom["num_search_workers"] == 4

assert custom["random_seed"] == 100

assert custom["log_search_progress"] is True

print("Test 2: Custom configuration - PASS")


# ==========================================
# Test 3: Invalid configuration
# ==========================================

invalid_configs = [
    {"timeout_seconds": 0},
    {"timeout_seconds": -10},
    {"num_search_workers": 0},
    {"num_search_workers": True},
    {"num_search_workers": 2.5},
    {"random_seed": -1},
    {"random_seed": 2147483648},
    {"log_search_progress": "yes"},
]

for invalid in invalid_configs:

    expect_value_error(
        lambda: normalize_solver_config(invalid)
    )

print("Test 3: Invalid configuration - PASS")


# ==========================================
# Test 4: Solver creation
# ==========================================

solver = create_cp_sat_solver(custom)

assert isinstance(solver, cp_model.CpSolver)

assert solver.parameters.max_time_in_seconds == 60

assert solver.parameters.num_search_workers == 4

assert solver.parameters.random_seed == 100

assert solver.parameters.log_search_progress

print("Test 4: Solver creation - PASS")


# ==========================================
# Test 5: Prepared input validation
# ==========================================

prepared = prepare_solver_inputs_from_raw_spec(
    raw_spec
)

assert validate_prepared_solver_inputs(prepared)

print("Test 5: Prepared input validation - PASS")


# ==========================================
# Test 6: Model context creation
# ==========================================

context = create_solver_context(prepared)

assert isinstance(
    context["model"],
    cp_model.CpModel,
)

assert context["plot"]["width"] == 360

assert context["plot"]["length"] == 480

print("Test 6: Model context creation - PASS")


# ==========================================
# Test 7: Room registry
# ==========================================

assert len(context["room_lookup"]) == 5

assert set(context["room_ids"]) == {
    "living_1",
    "master_1",
    "kitchen_1",
    "bathroom_1",
    "garden_1",
}

assert (
    context["room_lookup"]["master_1"]["type"]
    == "MasterRoom"
)

print("Test 7: Room registry - PASS")


# ==========================================
# Test 8: Empty variable registries
# ==========================================

assert context["room_variables"] == {}

assert context["x_intervals"] == []

assert context["y_intervals"] == []

assert context["constraint_registry"] == []

assert context["objective_terms"] == []

print("Test 8: Empty variable registries - PASS")


# ==========================================
# Test 9: Exact dimension preservation
# ==========================================

master = context["room_lookup"]["master_1"]

assert master["bounds"]["min_width"] == 144

assert master["bounds"]["max_width"] == 144

assert master["bounds"]["min_length"] == 168

assert master["bounds"]["max_length"] == 168

print("Test 9: Exact dimension preservation - PASS")


# ==========================================
# Test 10: Attachment preservation
# ==========================================

attachments = context[
    "prepared_inputs"
]["attachments"]

assert len(attachments) == 1

assert attachments[0]["source"] == "bathroom_1"

assert attachments[0]["target"] == "master_1"

print("Test 10: Attachment preservation - PASS")


# ==========================================
# Test 11: Input isolation
# ==========================================

original = deepcopy(prepared)

context["room_lookup"]["master_1"][
    "bounds"
]["preferred_width"] = 100

assert prepared == original

print("Test 11: Input isolation - PASS")


# ==========================================
# Test 12: Independent model contexts
# ==========================================

first = create_solver_context(prepared)

second = create_solver_context(prepared)

first["constraint_registry"].append(
    "test_constraint"
)

assert second["constraint_registry"] == []

assert first["model"] is not second["model"]

print("Test 12: Independent model contexts - PASS")


# ==========================================
# Test 13: Reject missing fields
# ==========================================

invalid = deepcopy(prepared)

del invalid["plot"]

expect_value_error(
    lambda: create_solver_context(invalid)
)

print("Test 13: Missing field rejection - PASS")


# ==========================================
# Test 14: Reject duplicate room IDs
# ==========================================

invalid = deepcopy(prepared)

invalid["rooms"].append(
    deepcopy(invalid["rooms"][0])
)

expect_value_error(
    lambda: create_solver_context(invalid)
)

print("Test 14: Duplicate room rejection - PASS")


# ==========================================
# Test 15: Raw specification initialization
# ==========================================

initialized = initialize_spatial_solver(
    raw_spec,
    config={
        "timeout_seconds": 45,
        "num_search_workers": 4,
    },
)

assert len(initialized["room_ids"]) == 5

assert initialized["config"]["timeout_seconds"] == 45

assert initialized["config"]["num_search_workers"] == 4

print("Test 15: Raw spec initialization - PASS")


# ==========================================
# Test 16: CP-SAT smoke test
# ==========================================

smoke_context = create_solver_context(
    prepared,
    config={
        "timeout_seconds": 5,
        "num_search_workers": 1,
    },
)

model = smoke_context["model"]

test_variable = model.new_int_var(
    0,
    10,
    "test_variable",
)

model.add(test_variable == 7)

smoke_solver = create_cp_sat_solver(
    smoke_context["config"]
)

status = smoke_solver.solve(model)

assert status in (
    cp_model.OPTIMAL,
    cp_model.FEASIBLE,
)

assert smoke_solver.value(test_variable) == 7

print("Test 16: CP-SAT smoke test - PASS")


# ==========================================
# Display summary
# ==========================================

print("\n===== MODEL CONTEXT SUMMARY =====")

print("Model type:", type(initialized["model"]).__name__)

print("Plot width:", initialized["plot"]["width"], "in")

print("Plot length:", initialized["plot"]["length"], "in")

print("Registered rooms:", len(initialized["room_ids"]))

print("Room IDs:", initialized["room_ids"])

print("Geometry variables:", len(initialized["room_variables"]))

print("Registered constraints:", len(initialized["constraint_registry"]))

print("Solver configuration:", initialized["config"])

print("\nAll CP-SAT model foundation tests passed!")
