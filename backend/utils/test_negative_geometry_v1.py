
from copy import deepcopy
from unittest.mock import patch
import json

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    build_fundamental_geometry_model,
    check_preliminary_spatial_feasibility,
    execute_fundamental_solver,
    safely_solve_fundamental_geometry,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
    INVALID_CASES,
)


MODULE = "utils.spatial_constraint_solver_v1"

TEST_CONFIG = {
    "timeout_seconds": 30.0,
    "num_search_workers": 1,
    "random_seed": 42,
    "log_search_progress": False,
}


# ==========================================
# 1. Test helpers
# ==========================================

def get_case(case_name):

    for name, raw_spec, validator in VALID_CASES:

        if name == case_name:

            return deepcopy(raw_spec)

    raise ValueError(
        f"Unknown case: {case_name}"
    )


def make_context(case_name="Standard 2BHK"):

    return build_fundamental_geometry_model(
        get_case(case_name),
        config=TEST_CONFIG,
    )


def make_room(room_id, room_type, width, length):

    return {
        "id": room_id,

        "type": room_type,

        "dimensions": {
            "width": width,
            "length": length,
            "unit": "ft",
            "mode": "exact",
            "priority": "hard",
        },
    }


def make_spec(width, length, rooms):

    return {
        "plot": {
            "width": width,
            "length": length,
            "unit": "ft",
        },

        "building": {
            "floors": 1,
        },

        "house_type": "custom",

        "rooms": rooms,

        "relationships": [],
    }


def assert_build_rejected(raw_spec):

    execution = safely_solve_fundamental_geometry(
        raw_spec,
        config=TEST_CONFIG,
    )

    result = execution["result"]

    assert not result["success"], result

    assert result["application_status"] == (
        "MODEL_BUILD_REJECTED"
    ), result

    assert result["solver_status"] is None

    assert execution["context"] is None

    assert execution["solver"] is None

    assert result["error"] is not None

    return result


def assert_infeasible(context):

    execution = execute_fundamental_solver(
        context
    )

    result = execution["result"]

    assert result["solver_status"] == (
        "INFEASIBLE"
    ), result

    assert not result["success"]

    assert not result["solution_available"]

    assert result["infeasibility_proven"]

    assert not result["verification_performed"]

    assert result["verification"] is None

    assert not result["geometry_verified"]

    return result


def fix_rectangle(
    model,
    variables,
    x,
    y,
    width,
    length,
):

    model.add(variables["x"] == x)

    model.add(variables["y"] == y)

    model.add(variables["width"] == width)

    model.add(variables["length"] == length)


# ==========================================
# 2. Main test runner
# ==========================================

def main():

    print(
        "\n===== NEGATIVE GEOMETRY TESTS ====="
    )

    rejected_results = []

    infeasible_results = []


    # ======================================
    # Level 1: Specification rejection
    # ======================================

    # Test 1: Existing invalid specifications

    for name, raw_spec in INVALID_CASES:

        rejected_results.append(
            assert_build_rejected(
                deepcopy(raw_spec)
            )
        )

    print("Test 1: Invalid specifications - PASS")


    # Test 2: Zero plot width

    raw_spec = get_case("Standard 2BHK")

    raw_spec["plot"]["width"] = 0

    rejected_results.append(
        assert_build_rejected(raw_spec)
    )

    print("Test 2: Zero plot width - PASS")


    # Test 3: Negative plot length

    raw_spec = get_case("Standard 2BHK")

    raw_spec["plot"]["length"] = -40

    rejected_results.append(
        assert_build_rejected(raw_spec)
    )

    print("Test 3: Negative plot length - PASS")


    # Test 4: Missing living room

    raw_spec = get_case("Standard 2BHK")

    raw_spec["rooms"] = [
        room
        for room in raw_spec["rooms"]
        if room["type"] != "LivingRoom"
    ]

    rejected_results.append(
        assert_build_rejected(raw_spec)
    )

    print("Test 4: Missing living room - PASS")


    # Test 5: Room larger than plot

    raw_spec = make_spec(
        20,
        20,
        [
            make_room(
                "living_1",
                "LivingRoom",
                25,
                15,
            ),
        ],
    )

    rejected_results.append(
        assert_build_rejected(raw_spec)
    )

    print("Test 5: Oversized room - PASS")


    # Test 6: Combined mandatory area
    # exceeds available plot area.

    raw_spec = make_spec(
        20,
        20,
        [
            make_room(
                "living_1",
                "LivingRoom",
                15,
                15,
            ),

            make_room(
                "master_1",
                "MasterRoom",
                15,
                15,
            ),
        ],
    )

    rejected_results.append(
        assert_build_rejected(raw_spec)
    )

    print("Test 6: Mandatory area overflow - PASS")


    # ======================================
    # Level 2: Preliminary feasibility
    # ======================================

    # Test 7: Area fits, but room pair
    # cannot fit horizontally or vertically.

    raw_spec = make_spec(
        20,
        20,
        [
            make_room(
                "living_1",
                "LivingRoom",
                11,
                12,
            ),

            make_room(
                "master_1",
                "MasterRoom",
                11,
                11,
            ),
        ],
    )

    context = build_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    preliminary = (
        check_preliminary_spatial_feasibility(
            context
        )
    )

    assert not preliminary["success"]

    assert any(
        violation["type"] == "impossible_room_pair"
        for violation in preliminary["violations"]
    ), preliminary

    rejected_results.append(
        assert_build_rejected(raw_spec)
    )

    print("Test 7: Impossible room pair - PASS")


    # ======================================
    # Level 3: Actual CP-SAT infeasibility
    # ======================================

    # Test 8: Negative room coordinate

    context = make_context()

    room = context["room_variables"]["living_1"]

    context["model"].add(room["x"] == -1)

    infeasible_results.append(
        assert_infeasible(context)
    )

    print("Test 8: Negative coordinate - PASS")


    # Test 9: Room extends beyond plot

    context = make_context()

    room = context["room_variables"]["living_1"]

    plot_width = context["plot"]["width"]

    context["model"].add(
        room["x_end"] == plot_width + 1
    )

    infeasible_results.append(
        assert_infeasible(context)
    )

    print("Test 9: Plot boundary violation - PASS")


    # Test 10: Contradict an exact width.

    context = make_context(
        "Explicit user override"
    )

    room = context["room_variables"]["master_1"]

    # Explicit master bedroom width is 8 ft.
    # 8 ft = 96 inches.

    context["model"].add(
        room["width"] == 97
    )

    infeasible_results.append(
        assert_infeasible(context)
    )

    print("Test 10: Exact width contradiction - PASS")


    # Test 11: Contradict mandatory area.

    context = make_context(
        "Explicit user override"
    )

    room = context["room_variables"]["master_1"]

    # 8 ft x 10 ft = 80 sqft.
    # 80 sqft = 11520 square inches.

    context["model"].add(
        room["area"] == 11521
    )

    infeasible_results.append(
        assert_infeasible(context)
    )

    print("Test 11: Mandatory area contradiction - PASS")


    # Test 12: Practical room dimension violation

    context = make_context()

    room = context["room_variables"]["living_1"]

    effective_bounds = context[
        "practical_dimension_bounds"
    ]["living_1"]

    minimum_width = effective_bounds["min_width"]

    context["model"].add(
        room["width"] == minimum_width - 1
    )

    infeasible_results.append(
        assert_infeasible(context)
    )

    print("Test 12: Practical dimension violation - PASS")


    # Test 13: Force two indoor rooms
    # to occupy the same starting position.

    context = make_context()

    living = context["room_variables"]["living_1"]

    master = context["room_variables"]["master_1"]

    context["model"].add(
        living["x"] == master["x"]
    )

    context["model"].add(
        living["y"] == master["y"]
    )

    infeasible_results.append(
        assert_infeasible(context)
    )

    print("Test 13: Indoor room overlap - PASS")


    # Test 14: Force an indoor room
    # outside the building footprint.

    context = make_context()

    living = context["room_variables"]["living_1"]

    building = context["building_variables"]

    context["model"].add(
        living["x"] == building["x"] - 1
    )

    infeasible_results.append(
        assert_infeasible(context)
    )

    print("Test 14: Indoor containment violation - PASS")


    # Test 15: Force a garden completely
    # inside the building footprint.

    context = make_context("Multiple gardens")

    building = context["building_variables"]

    garden_id = context[
        "spatial_zones"
    ]["outdoor_room_ids"][0]

    garden = context["room_variables"][garden_id]

    context["model"].add(
        garden["x"] >= building["x"]
    )

    context["model"].add(
        garden["y"] >= building["y"]
    )

    context["model"].add(
        garden["x_end"] <= building["x_end"]
    )

    context["model"].add(
        garden["y_end"] <= building["y_end"]
    )

    infeasible_results.append(
        assert_infeasible(context)
    )

    print("Test 15: Garden inside building - PASS")


    # Test 16: Force two gardens to overlap.

    context = make_context("Multiple gardens")

    outdoor_ids = context[
        "spatial_zones"
    ]["outdoor_room_ids"]

    garden_a = context["room_variables"][
        outdoor_ids[0]
    ]

    garden_b = context["room_variables"][
        outdoor_ids[1]
    ]

    context["model"].add(
        garden_a["x"] == garden_b["x"]
    )

    context["model"].add(
        garden_a["y"] == garden_b["y"]
    )

    infeasible_results.append(
        assert_infeasible(context)
    )

    print("Test 16: Outdoor space overlap - PASS")


    # Test 17: Building occupies entire plot.
    # No exterior space remains for gardens.

    context = make_context("Multiple gardens")

    fix_rectangle(
        context["model"],
        context["building_variables"],
        x=0,
        y=0,
        width=context["plot"]["width"],
        length=context["plot"]["length"],
    )

    infeasible_results.append(
        assert_infeasible(context)
    )

    print("Test 17: No available outdoor space - PASS")


    # ======================================
    # 3. Complex packing infeasibility
    # ======================================

    # Test 18:
    # Total area fits.
    # Every individual room fits.
    # Every room pair can fit.
    # But all three rooms cannot fit together.

    raw_spec = make_spec(
        20,
        20,
        [
            make_room(
                "living_1",
                "LivingRoom",
                9,
                13,
            ),

            make_room(
                "master_1",
                "MasterRoom",
                9,
                13,
            ),

            make_room(
                "common_1",
                "CommonRoom",
                9,
                13,
            ),
        ],
    )

    context = build_fundamental_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    assert context[
        "preliminary_feasibility"
    ]["success"]

    infeasible_results.append(
        assert_infeasible(context)
    )

    print(
        "Test 18: Complex packing infeasibility "
        "- PASS"
    )


    # ======================================
    # 4. Safe execution integration
    # ======================================

    # Test 19: Actual infeasible CP-SAT model
    # through the safe application wrapper.

    # This is the same impossible packing
    # specification from Test 18.

    safe_execution = (
        safely_solve_fundamental_geometry(
            raw_spec,
            config=TEST_CONFIG,
        )
    )

    safe_result = safe_execution["result"]

    assert not safe_result["success"]

    assert safe_result["application_status"] == (
        "INFEASIBLE"
    ), safe_result

    assert safe_result["solver_status"] == (
        "INFEASIBLE"
    )

    assert safe_result["execution_result"][
        "infeasibility_proven"
    ]

    assert safe_result["execution_result"][
        "verification"
    ] is None

    print("Test 19: Actual safe infeasibility - PASS")


    # Test 20: All failure reports must
    # remain JSON serializable.

    json.dumps(rejected_results)

    json.dumps(infeasible_results)

    json.dumps(safe_result)

    print("Test 20: Failure serialization - PASS")


    # Test 21: Ensure that failures do not
    # contaminate subsequent solver executions.

    valid_execution = (
        safely_solve_fundamental_geometry(
            get_case("Standard 2BHK"),
            config=TEST_CONFIG,
        )
    )

    valid_result = valid_execution["result"]

    assert valid_result["success"]

    assert valid_result["application_status"] == (
        "SUCCESS"
    )

    assert valid_result["execution_result"][
        "geometry_verified"
    ]

    assert valid_result["execution_result"][
        "verification"
    ]["violation_count"] == 0

    print("Test 21: Recovery after failures - PASS")


    # ======================================
    # Final summary
    # ======================================

    print("\n===== NEGATIVE GEOMETRY SUMMARY =====")

    print(
        "Construction rejections:",
        len(rejected_results),
    )

    print(
        "Actual infeasible models:",
        len(infeasible_results),
    )

    print(
        "Complex packing preliminary check:",
        context["preliminary_feasibility"]["status"],
    )

    print(
        "Complex packing solver status:",
        infeasible_results[-1]["solver_status"],
    )

    print(
        "Safe application status:",
        safe_result["application_status"],
    )

    print(
        "Verification performed for infeasible models:",
        any(
            result["verification_performed"]
            for result in infeasible_results
        ),
    )

    print(
        "Valid configuration after failures:",
        valid_result["application_status"],
    )

    print(
        "Recovery geometry verified:",
        valid_result["execution_result"][
            "geometry_verified"
        ],
    )

    print(
        "\nAll negative geometry tests passed!"
    )


if __name__ == "__main__":

    main()
