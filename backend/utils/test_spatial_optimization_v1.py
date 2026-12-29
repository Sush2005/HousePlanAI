
"""
HousePlan AI - Spatial Optimization Integration Tests
"""

import json

from copy import deepcopy
from pathlib import Path

from utils.spatial_optimization_v1 import (
    build_optimized_geometry_model,
    solve_optimized_geometry,
    safely_solve_optimized_geometry,
)

from utils.test_advanced_solver_integration_v1 import (
    make_basic_spec,
    make_original_houseplan_spec,
)


TEST_CONFIG = {
    "timeout_seconds": 60.0,
    "num_search_workers": 8,
    "random_seed": 42,
    "log_search_progress": False,
}


def main():

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. MODEL CONSTRUCTION
    # ========================================================

    print("\n===== OPTIMIZATION MODEL =====")

    spec = make_basic_spec()

    original = deepcopy(spec)

    context = build_optimized_geometry_model(
        spec,
        config=TEST_CONFIG,
    )

    check(
        "Optimization initialized",
        context["optimization_initialized"],
    )

    check(
        "Hard constraint model preserved",
        context["advanced_solver_model"]["initialized"],
    )

    check(
        "Optimization penalties available",
        len(context["optimization_penalties"]) > 0,
    )

    check(
        "Optimization model valid",
        context["model"].validate() == "",
    )

    check(
        "Original specification unchanged",
        spec == original,
    )

    categories = {
        record["category"]
        for record in context[
            "optimization_penalties"
        ]
    }

    for category in (
        "preferred_dimensions",
        "preferred_area",
        "compactness",
    ):

        check(
            f"{category} implemented",
            category in categories,
        )

    # ========================================================
    # 2. BASIC HOUSE OPTIMIZATION
    # ========================================================

    print("\n===== BASIC HOUSE OPTIMIZATION =====")

    basic_response = solve_optimized_geometry(
        make_basic_spec(),
        config=TEST_CONFIG,
    )

    check(
        "Basic optimization successful",
        basic_response["success"],
    )

    check(
        "Mandatory geometry verified",
        basic_response["verification"]["success"],
    )

    optimization = basic_response["optimization"]

    check(
        "Optimization implemented",
        optimization["implemented"],
    )

    check(
        "Baseline penalty available",
        optimization["baseline_penalty"] >= 0,
    )

    check(
        "Final penalty not worse than baseline",
        optimization["final_penalty"]
        <= optimization["baseline_penalty"],
    )

    check(
        "Improvement calculation valid",
        optimization["penalty_reduction"]
        == (
            optimization["baseline_penalty"]
            - optimization["final_penalty"]
        ),
    )

    check(
        "All four rooms preserved",
        len(basic_response["geometry"]["rooms"]) == 4,
    )

    check(
        "JSON serializable response",
        isinstance(json.dumps(basic_response), str),
    )

    print("\nBasic house optimization:")

    print(json.dumps({
        key: optimization[key]
        for key in (
            "solver_status",
            "selected_solution",
            "baseline_penalty",
            "final_penalty",
            "improvement_percentage",
            "optimality_proven",
        )
    }, indent=4))

    # ========================================================
    # 3. SOFT RELATIONSHIP MODEL CONSTRUCTION
    # ========================================================

    print("\n===== SOFT RELATIONSHIPS =====")

    soft_spec = make_basic_spec()

    soft_spec["relationships"] = [
        {
            "type": "left_of",
            "source": "kitchen_1",
            "target": "living_1",
            "priority": "soft",
            "weight": 7,
        },
        {
            "type": "located_in",
            "source": "living_1",
            "location": "front",
            "priority": "soft",
            "weight": 7,
        },
        {
            "type": "near",
            "source": "kitchen_1",
            "target": "living_1",
            "distance": 3,
            "unit": "ft",
            "priority": "soft",
            "weight": 8,
        },
        {
            "type": "adjacent_to",
            "source": "bath_1",
            "target": "master_1",
            "priority": "soft",
            "weight": 8,
        },
        {
            "type": "between",
            "source": "kitchen_1",
            "targets": [
                "master_1",
                "living_1",
            ],
            "axis": "either",
            "priority": "soft",
            "weight": 5,
        },
        {
            "type": "ordered_sequence",
            "rooms": [
                "master_1",
                "kitchen_1",
                "living_1",
            ],
            "direction": "left_to_right",
            "priority": "soft",
            "weight": 7,
        },
    ]

    context = build_optimized_geometry_model(
        soft_spec,
        config=TEST_CONFIG,
    )

    categories = {
        record["category"]
        for record in context[
            "optimization_penalties"
        ]
    }

    for category in (
        "directional",
        "regional",
        "proximity",
        "connectivity",
        "between",
        "sequence",
        "alignment",
    ):

        check(
            f"Soft {category} penalty created",
            category in categories,
        )

    check(
        "Soft relationship model valid",
        context["model"].validate() == "",
    )

    soft_response = solve_optimized_geometry(
        soft_spec,
        config=TEST_CONFIG,
    )

    check(
        "Combined soft preferences solved",
        soft_response["success"],
    )

    check(
        "Combined mandatory constraints verified",
        soft_response["verification"]["success"],
    )

    check(
        "Combined objective not worse",
        soft_response["optimization"]["final_penalty"]
        <= soft_response["optimization"][
            "baseline_penalty"
        ],
    )

    # ========================================================
    # 4. IMPOSSIBLE SOFT PREFERENCE
    # ========================================================

    print("\n===== IMPOSSIBLE SOFT PREFERENCE =====")

    impossible = make_basic_spec()

    impossible["relationships"] = [
        {
            "type": "far_from",
            "source": "living_1",
            "target": "kitchen_1",
            "distance": 100,
            "unit": "ft",
            "priority": "soft",
            "weight": 10,
        }
    ]

    response = solve_optimized_geometry(
        impossible,
        config=TEST_CONFIG,
    )

    check(
        "Impossible soft preference remains feasible",
        response["success"],
    )

    check(
        "Mandatory requirements still verified",
        response["verification"]["success"],
    )

    check(
        "Unavoidable proximity penalty recorded",
        response["optimization"]["final_report"][
            "category_penalties"
        ]["proximity"] > 0,
    )

    # ========================================================
    # 5. ORIGINAL HOUSEPLAN CONFIGURATION
    # ========================================================

    print("\n===== ORIGINAL HOUSEPLAN OPTIMIZATION =====")

    original_spec = make_original_houseplan_spec()

    response = solve_optimized_geometry(
        original_spec,
        config=TEST_CONFIG,
    )

    check(
        "Original house optimization successful",
        response["success"],
    )

    check(
        "All mandatory constraints verified",
        response["verification"]["success"],
    )

    check(
        "All ten rooms preserved",
        len(response["geometry"]["rooms"]) == 10,
    )

    check(
        "Original objective not worse",
        response["optimization"]["final_penalty"]
        <= response["optimization"][
            "baseline_penalty"
        ],
    )

    rooms = {
        room["room_id"]: room["geometry_inches"]
        for room in response["geometry"]["rooms"]
    }

    ordered_ids = [
        "bath_1",
        "pooja_1",
        "kitchen_1",
        "dining_1",
    ]

    for first, second in zip(
        ordered_ids,
        ordered_ids[1:],
    ):

        check(
            f"Mandatory order preserved: {first} -> {second}",
            rooms[first]["x_end"]
            <= rooms[second]["x"],
        )

    check(
        "Baseline geometry retained",
        len(response["baseline_geometry"]["rooms"]) == 10,
    )

    check(
        "Doors not falsely verified",
        not response["doors_implemented"],
    )

    check(
        "HouseTune not falsely integrated",
        not response["housetune_integrated"],
    )

    # ========================================================
    # 6. INVALID WEIGHTS
    # ========================================================

    print("\n===== INVALID CONFIGURATION =====")

    rejected = safely_solve_optimized_geometry(
        make_basic_spec(),
        config=TEST_CONFIG,
        weights={"compactness": -5},
    )

    check(
        "Negative weight rejected",
        not rejected["success"],
    )

    rejected = safely_solve_optimized_geometry(
        make_basic_spec(),
        config=TEST_CONFIG,
        weights={"unknown_category": 10},
    )

    check(
        "Unknown weight category rejected",
        not rejected["success"],
    )

    # ========================================================
    # SAVE OUTPUT
    # ========================================================

    output_directory = (
        Path(__file__).resolve().parents[1]
        / "generated"
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = (
        output_directory
        / "optimized_houseplan_v1.json"
    )

    output_path.write_text(
        json.dumps(response, indent=4),
        encoding="utf-8",
    )

    optimization = response["optimization"]

    print("\n===== ORIGINAL HOUSEPLAN COMPARISON =====")

    print(json.dumps({
        "baseline_penalty":
            optimization["baseline_penalty"],

        "final_penalty":
            optimization["final_penalty"],

        "improvement_percentage":
            optimization["improvement_percentage"],

        "selected_solution":
            optimization["selected_solution"],

        "optimization_solver_status":
            optimization["solver_status"],

        "optimality_proven":
            optimization["optimality_proven"],

        "baseline_area_summary":
            response["baseline_geometry"][
                "area_summary"
            ],

        "optimized_area_summary":
            response["geometry"]["area_summary"],

        "geometry_output": str(output_path),

        "tests_passed": passed,
    }, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print("\nAll spatial optimization tests passed!")


if __name__ == "__main__":

    main()
