
from copy import deepcopy
import math
import json

from utils.spatial_constraint_solver_v1 import (
    build_fundamental_geometry_model,
    execute_fundamental_solver,
    safely_solve_fundamental_geometry,
    extract_solved_building_footprint,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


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

    for name, spec, validator in VALID_CASES:

        if name == case_name:
            return deepcopy(spec)

    raise ValueError(
        f"Unknown case: {case_name}"
    )


def make_room(
    room_id,
    room_type,
    width,
    length,
):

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


def make_context(raw_spec):

    return build_fundamental_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )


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


def assert_verified_execution(context):

    execution = execute_fundamental_solver(
        context
    )

    result = execution["result"]

    assert result["success"], result

    assert result["solver_status"] in (
        "OPTIMAL",
        "FEASIBLE",
    )

    assert result["solution_available"]

    assert result["verification_performed"]

    assert result["geometry_verified"]

    assert result["verification"]["success"]

    assert result["verification"][
        "violation_count"
    ] == 0

    return execution


def get_room_geometry(
    context,
    solver,
    room_id,
):

    variables = context[
        "room_variables"
    ][room_id]

    return {
        key: solver.value(variables[key])

        for key in (
            "x",
            "y",
            "width",
            "length",
            "x_end",
            "y_end",
            "area",
        )
    }


def approximately_equal(a, b):

    return math.isclose(
        a,
        b,
        rel_tol=1e-9,
        abs_tol=1e-6,
    )


# ==========================================
# 2. Main test runner
# ==========================================

def main():

    print(
        "\n===== VALID GEOMETRY "
        "EDGE-CASE TESTS ====="
    )

    verified_results = []


    # ======================================
    # Test 1: Exact plot fit
    # ======================================

    raw_spec = make_spec(
        12,
        12,
        [
            make_room(
                "living_1",
                "LivingRoom",
                12,
                12,
            ),
        ],
    )

    context = make_context(raw_spec)

    execution = assert_verified_execution(
        context
    )

    verified_results.append(
        execution["result"]
    )

    solver = execution["solver"]

    room = get_room_geometry(
        context,
        solver,
        "living_1",
    )

    assert room["x"] == 0

    assert room["y"] == 0

    assert room["width"] == 144

    assert room["length"] == 144

    assert room["area"] == 20736

    print("Test 1: Exact plot fit - PASS")


    # ======================================
    # Test 2: Exact building utilization
    # ======================================

    building = extract_solved_building_footprint(
        context,
        solver,
    )

    assert approximately_equal(
        building["area_sqft"],
        144.0,
    )

    assert building["x"] == 0

    assert building["y"] == 0

    assert building["width"] == 144

    assert building["length"] == 144

    print(
        "Test 2: Exact building utilization - PASS"
    )


    # ======================================
    # Test 3: Two rooms exactly fill plot
    # ======================================

    raw_spec = make_spec(
        20,
        12,
        [
            make_room(
                "living_1",
                "LivingRoom",
                10,
                12,
            ),

            make_room(
                "master_1",
                "MasterRoom",
                10,
                12,
            ),
        ],
    )

    context = make_context(raw_spec)

    execution = assert_verified_execution(
        context
    )

    verified_results.append(
        execution["result"]
    )

    solver = execution["solver"]

    living = get_room_geometry(
        context,
        solver,
        "living_1",
    )

    master = get_room_geometry(
        context,
        solver,
        "master_1",
    )

    assert (
        living["area"] + master["area"]
        == context["plot"]["width"]
        * context["plot"]["length"]
    )

    print("Test 3: Exact two-room packing - PASS")


    # ======================================
    # Test 4: Horizontal shared boundary
    # ======================================

    assert (
        living["x_end"] == master["x"]
        or master["x_end"] == living["x"]
    )

    assert living["y"] == master["y"]

    print(
        "Test 4: Horizontal boundary contact - PASS"
    )


    # ======================================
    # Test 5: Vertical shared boundary
    # ======================================

    raw_spec = make_spec(
        12,
        24,
        [
            make_room(
                "living_1",
                "LivingRoom",
                12,
                12,
            ),

            make_room(
                "master_1",
                "MasterRoom",
                12,
                12,
            ),
        ],
    )

    context = make_context(raw_spec)

    execution = assert_verified_execution(
        context
    )

    verified_results.append(
        execution["result"]
    )

    solver = execution["solver"]

    living = get_room_geometry(
        context,
        solver,
        "living_1",
    )

    master = get_room_geometry(
        context,
        solver,
        "master_1",
    )

    assert (
        living["y_end"] == master["y"]
        or master["y_end"] == living["y"]
    )

    assert living["x"] == master["x"]

    print(
        "Test 5: Vertical boundary contact - PASS"
    )


    # ======================================
    # Test 6: Corner-only contact
    # ======================================

    raw_spec = make_spec(
        24,
        24,
        [
            make_room(
                "living_1",
                "LivingRoom",
                12,
                12,
            ),

            make_room(
                "master_1",
                "MasterRoom",
                12,
                12,
            ),
        ],
    )

    context = make_context(raw_spec)

    fix_rectangle(
        context["model"],
        context["room_variables"]["living_1"],
        0, 0, 144, 144,
    )

    fix_rectangle(
        context["model"],
        context["room_variables"]["master_1"],
        144, 144, 144, 144,
    )

    execution = assert_verified_execution(
        context
    )

    verified_results.append(
        execution["result"]
    )

    print("Test 6: Corner-only contact - PASS")


    # ======================================
    # Test 7: One-inch room separation
    # ======================================

    raw_spec = make_spec(
        21,
        12,
        [
            make_room(
                "living_1",
                "LivingRoom",
                10,
                12,
            ),

            make_room(
                "master_1",
                "MasterRoom",
                10,
                12,
            ),
        ],
    )

    context = make_context(raw_spec)

    fix_rectangle(
        context["model"],
        context["room_variables"]["living_1"],
        0, 0, 120, 144,
    )

    fix_rectangle(
        context["model"],
        context["room_variables"]["master_1"],
        121, 0, 120, 144,
    )

    execution = assert_verified_execution(
        context
    )

    verified_results.append(
        execution["result"]
    )

    print("Test 7: One-inch separation - PASS")


    # ======================================
    # Test 8: Garden shares building boundary
    # ======================================

    raw_spec = make_spec(
        20,
        12,
        [
            make_room(
                "living_1",
                "LivingRoom",
                12,
                12,
            ),

            make_room(
                "garden_1",
                "Garden",
                8,
                12,
            ),
        ],
    )

    context = make_context(raw_spec)

    fix_rectangle(
        context["model"],
        context["building_variables"],
        0, 0, 144, 144,
    )

    fix_rectangle(
        context["model"],
        context["room_variables"]["garden_1"],
        144, 0, 96, 144,
    )

    execution = assert_verified_execution(
        context
    )

    verified_results.append(
        execution["result"]
    )

    solver = execution["solver"]

    garden = get_room_geometry(
        context,
        solver,
        "garden_1",
    )

    building = extract_solved_building_footprint(
        context,
        solver,
    )

    assert garden["x"] == building["x_end"]

    print(
        "Test 8: Garden boundary contact - PASS"
    )


    # ======================================
    # Test 9: Exact indoor/outdoor allocation
    # ======================================

    plot_area = (
        context["plot"]["width"]
        * context["plot"]["length"]
    )

    assert (
        building["area"] + garden["area"]
        == plot_area
    )

    print(
        "Test 9: Exact indoor/outdoor allocation "
        "- PASS"
    )


    # ======================================
    # Test 10: Garden touches building corner
    # ======================================

    raw_spec = make_spec(
        24,
        24,
        [
            make_room(
                "living_1",
                "LivingRoom",
                12,
                12,
            ),

            make_room(
                "garden_1",
                "Garden",
                8,
                8,
            ),
        ],
    )

    context = make_context(raw_spec)

    fix_rectangle(
        context["model"],
        context["building_variables"],
        0, 0, 144, 144,
    )

    fix_rectangle(
        context["model"],
        context["room_variables"]["garden_1"],
        144, 144, 96, 96,
    )

    execution = assert_verified_execution(
        context
    )

    verified_results.append(
        execution["result"]
    )

    print(
        "Test 10: Outdoor corner contact - PASS"
    )


    # ======================================
    # Test 11: Parking outside building
    # ======================================

    raw_spec = make_spec(
        24,
        20,
        [
            make_room(
                "living_1",
                "LivingRoom",
                12,
                16,
            ),

            make_room(
                "parking_1",
                "Parking",
                9,
                16,
            ),
        ],
    )

    context = make_context(raw_spec)

    fix_rectangle(
        context["model"],
        context["building_variables"],
        0, 0, 144, 192,
    )

    fix_rectangle(
        context["model"],
        context["room_variables"]["parking_1"],
        144, 0, 108, 192,
    )

    execution = assert_verified_execution(
        context
    )

    verified_results.append(
        execution["result"]
    )

    print(
        "Test 11: Parking boundary contact - PASS"
    )


    # ======================================
    # Test 12: Explicit dimension override
    # ======================================

    context = make_context(
        get_case("Explicit user override")
    )

    execution = assert_verified_execution(
        context
    )

    verified_results.append(
        execution["result"]
    )

    master = get_room_geometry(
        context,
        execution["solver"],
        "master_1",
    )

    assert master["width"] == 96

    assert master["length"] == 120

    assert master["area"] == 11520

    print(
        "Test 12: Explicit user override - PASS"
    )


    # ======================================
    # Test 13: Fractional dimensions
    # ======================================

    raw_spec = make_spec(
        20,
        20,
        [
            make_room(
                "living_1",
                "LivingRoom",
                10.5,
                12.25,
            ),
        ],
    )

    context = make_context(raw_spec)

    execution = assert_verified_execution(
        context
    )

    verified_results.append(
        execution["result"]
    )

    living = get_room_geometry(
        context,
        execution["solver"],
        "living_1",
    )

    assert living["width"] == 126

    assert living["length"] == 147

    assert living["area"] == 18522

    assert approximately_equal(
        living["area"] / 144,
        128.625,
    )

    print(
        "Test 13: Fractional dimensions - PASS"
    )


    # ======================================
    # Test 14: Exact area requirement
    # ======================================

    raw_spec = make_spec(
        20,
        20,
        [
            {
                "id": "living_1",
                "type": "LivingRoom",

                "area": {
                    "value": 180,
                    "unit": "sqft",
                    "mode": "exact",
                    "priority": "hard",
                },
            },
        ],
    )

    context = make_context(raw_spec)

    execution = assert_verified_execution(
        context
    )

    verified_results.append(
        execution["result"]
    )

    living = get_room_geometry(
        context,
        execution["solver"],
        "living_1",
    )

    assert living["area"] == 180 * 144

    print("Test 14: Exact area requirement - PASS")


    # ======================================
    # Test 15: Minimum area at exact limit
    # ======================================

    raw_spec = make_spec(
        12,
        12,
        [
            {
                "id": "living_1",
                "type": "LivingRoom",

                "area": {
                    "value": 144,
                    "unit": "sqft",
                    "mode": "minimum",
                    "priority": "hard",
                },
            },
        ],
    )

    context = make_context(raw_spec)

    execution = assert_verified_execution(
        context
    )

    verified_results.append(
        execution["result"]
    )

    living = get_room_geometry(
        context,
        execution["solver"],
        "living_1",
    )

    assert living["area"] == 144 * 144

    print(
        "Test 15: Minimum area at plot limit - PASS"
    )


    # ======================================
    # Test 16: Maximum area at practical minimum
    # ======================================

    raw_spec = make_spec(
        20,
        20,
        [
            {
                "id": "living_1",
                "type": "LivingRoom",

                "area": {
                    "value": 120,
                    "unit": "sqft",
                    "mode": "maximum",
                    "priority": "hard",
                },
            },
        ],
    )

    context = make_context(raw_spec)

    execution = assert_verified_execution(
        context
    )

    verified_results.append(
        execution["result"]
    )

    living = get_room_geometry(
        context,
        execution["solver"],
        "living_1",
    )

    # Practical minimum:
    # 10 ft width x 12 ft length = 120 sqft.

    assert living["area"] == 120 * 144

    assert living["width"] == 120

    assert living["length"] == 144

    print(
        "Test 16: Maximum area at minimum limit "
        "- PASS"
    )


    # ======================================
    # Test 17: Metric plot
    # ======================================

    context = make_context(
        get_case("Metric plot")
    )

    execution = assert_verified_execution(
        context
    )

    verified_results.append(
        execution["result"]
    )

    assert context["plot"]["width"] == 472

    assert context["plot"]["length"] == 708

    print("Test 17: Metric plot - PASS")


    # ======================================
    # Test 18: Maximum learned room count
    # ======================================

    context = make_context(
        get_case("Large 4BHK")
    )

    execution = assert_verified_execution(
        context
    )

    verified_results.append(
        execution["result"]
    )

    assert len(context["room_ids"]) == 15

    assert len(
        context["prepared_inputs"]["learned_room_ids"]
    ) == 12

    print(
        "Test 18: Maximum learned room count - PASS"
    )


    # ======================================
    # Test 19: Safe wrapper accepts exact fit
    # ======================================

    raw_spec = make_spec(
        12,
        12,
        [
            make_room(
                "living_1",
                "LivingRoom",
                12,
                12,
            ),
        ],
    )

    safe_execution = (
        safely_solve_fundamental_geometry(
            raw_spec,
            config=TEST_CONFIG,
        )
    )

    safe_result = safe_execution["result"]

    assert safe_result["success"]

    assert safe_result[
        "application_status"
    ] == "SUCCESS"

    assert safe_result["execution_result"][
        "geometry_verified"
    ]

    print(
        "Test 19: Safe exact-fit execution - PASS"
    )


    # ======================================
    # Test 20: JSON serialization
    # ======================================

    json.dumps(verified_results)

    json.dumps(safe_result)

    print("Test 20: JSON serialization - PASS")


    # ======================================
    # Test 21: Aggregate verification
    # ======================================

    total_rooms = sum(
        result["total_rooms"]
        for result in verified_results
    )

    total_violations = sum(
        result["verification"]["violation_count"]
        for result in verified_results
    )

    assert all(
        result["success"]
        for result in verified_results
    )

    assert total_violations == 0

    print(
        "Test 21: Aggregate verification - PASS"
    )


    # ======================================
    # Final summary
    # ======================================

    print(
        "\n===== VALID EDGE-CASE SUMMARY ====="
    )

    print(
        "Verified direct executions:",
        len(verified_results),
    )

    print(
        "Total room instances verified:",
        total_rooms,
    )

    print(
        "Optimal solutions:",
        sum(
            result["solver_status"] == "OPTIMAL"
            for result in verified_results
        ),
    )

    print(
        "Feasible solutions:",
        sum(
            result["solver_status"] == "FEASIBLE"
            for result in verified_results
        ),
    )

    print(
        "Total violations:",
        total_violations,
    )

    print(
        "Exact-fit safe execution:",
        safe_result["application_status"],
    )

    print(
        "All geometry verified:",
        all(
            result["geometry_verified"]
            for result in verified_results
        ),
    )

    print(
        "\nAll valid geometry edge-case "
        "tests passed!"
    )


if __name__ == "__main__":

    main()
