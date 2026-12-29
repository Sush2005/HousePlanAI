"""
HousePlan AI - Hybrid Spatial Solver Tests
"""

import json

from copy import deepcopy
from pathlib import Path

from utils.hybrid_spatial_solver_v1 import (
    build_hybrid_geometry_model,
    solve_hybrid_geometry,
    safely_solve_hybrid_geometry,
    calculate_housetune_deviation,
)

from utils.test_advanced_solver_integration_v1 import (
    make_original_houseplan_spec,
)


BACKEND_DIRECTORY = Path(__file__).resolve().parents[1]

INPUT_PATH = (
    BACKEND_DIRECTORY
    / "generated"
    / "housetune_predictions_v1.json"
)

OUTPUT_PATH = (
    BACKEND_DIRECTORY
    / "generated"
    / "hybrid_houseplan_v1.json"
)

TEST_CONFIG = {
    "max_time_seconds": 60,
    "num_workers": 8,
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

    raw_spec = make_original_houseplan_spec()

    inference_response = json.loads(
        INPUT_PATH.read_text(
            encoding="utf-8"
        )
    )

    original_spec = deepcopy(raw_spec)

    original_response = deepcopy(
        inference_response
    )

    # ========================================================
    # 1. HYBRID MODEL CONSTRUCTION
    # ========================================================

    print("\n===== HYBRID MODEL CONSTRUCTION =====")

    context = build_hybrid_geometry_model(
        raw_spec=raw_spec,
        inference_response=inference_response,
        config=TEST_CONFIG,
    )

    check(
        "Hybrid context initialized",
        context["hybrid_initialized"],
    )

    check(
        "All ten solver rooms retained",
        len(context["room_variables"]) == 10,
    )

    check(
        "Seven learned target rooms",
        context["housetune_targets"][
            "target_count"
        ] == 7,
    )

    check(
        "Twenty-eight learned penalties",
        context["housetune_penalty_count"] == 28,
    )

    check(
        "Position weight registered",
        context["optimization_weights"][
            "housetune_position"
        ] == 1,
    )

    check(
        "Dimension weight registered",
        context["optimization_weights"][
            "housetune_size"
        ] == 3,
    )

    position_penalties = [
        penalty
        for penalty in context["optimization_penalties"]
        if penalty["category"] == "housetune_position"
    ]

    size_penalties = [
        penalty
        for penalty in context["optimization_penalties"]
        if penalty["category"] == "housetune_size"
    ]

    check(
        "Fourteen position penalties",
        len(position_penalties) == 14,
    )

    check(
        "Fourteen dimension penalties",
        len(size_penalties) == 14,
    )

    check(
        "Hybrid CP-SAT model valid",
        not context["model"].validate(),
    )

    check(
        "Original specification unchanged",
        raw_spec == original_spec,
    )

    check(
        "Original predictions unchanged",
        inference_response == original_response,
    )

    # ========================================================
    # 2. HYBRID OPTIMIZATION
    # ========================================================

    print("\n===== HYBRID OPTIMIZATION =====")

    print("Solving feasibility and optimization phases...")

    result = solve_hybrid_geometry(
        raw_spec=raw_spec,
        inference_response=inference_response,
        config=TEST_CONFIG,
    )

    if not result["success"]:

        print(json.dumps(result, indent=4))

    check(
        "Hybrid solver successful",
        result["success"],
    )

    check(
        "Final geometry independently verified",
        result["verification"]["success"],
    )

    check(
        "All supported hard geometry verified",
        result["verification"][
            "all_supported_hard_geometry_verified"
        ],
    )

    check(
        "All ten rooms exported",
        len(result["geometry"]["rooms"]) == 10,
    )

    check(
        "Combined objective registered",
        result["housetune"][
            "objective_integrated"
        ],
    )

    check(
        "HouseTune objective active",
        result["housetune"][
            "objective_active"
        ],
    )

    optimization = result["optimization"]

    check(
        "Final penalty not worse than baseline",
        optimization["final_penalty"]
        <= optimization["baseline_penalty"],
    )

    check(
        "Penalty reduction non-negative",
        optimization["penalty_reduction"] >= 0,
    )

    check(
        "Valid selected solution",
        optimization["selected_solution"]
        in {"baseline", "hybrid"},
    )

    check(
        "HouseTune integration flag accurate",
        result["housetune_integrated"]
        == (
            optimization["selected_solution"]
            == "hybrid"
        ),
    )

    # ========================================================
    # 3. ARCHITECTURAL ROOM PRESERVATION
    # ========================================================

    print("\n===== ROOM PRESERVATION =====")

    room_lookup = {
        room["room_id"]: room
        for room in result["geometry"]["rooms"]
    }

    for room_id in (
        "pooja_1",
        "garden_1",
        "parking_1",
    ):

        check(
            f"{room_id} retained",
            room_id in room_lookup,
        )

        check(
            f"{room_id} remains architectural-only",
            room_lookup[room_id][
                "is_architectural_space"
            ],
        )

    # ========================================================
    # 4. VERIFY ORIGINAL REAR SEQUENCE
    # ========================================================

    print("\n===== ORIGINAL USER REQUIREMENTS =====")

    sequence = [
        "bath_1",
        "pooja_1",
        "kitchen_1",
        "dining_1",
    ]

    for first, second in zip(
        sequence,
        sequence[1:],
    ):

        first_geometry = room_lookup[
            first
        ]["geometry_inches"]

        second_geometry = room_lookup[
            second
        ]["geometry_inches"]

        check(
            f"{first} remains left of {second}",
            first_geometry["x_end"]
            <= second_geometry["x"],
        )

    # ========================================================
    # 5. INDEPENDENT MODEL DEVIATION
    # ========================================================

    print("\n===== HOUSETUNE DEVIATION =====")

    baseline_deviation = result[
        "housetune"
    ]["baseline_deviation"]

    final_deviation = result[
        "housetune"
    ]["final_deviation"]

    check(
        "Seven learned rooms evaluated",
        final_deviation["room_count"] == 7,
    )

    check(
        "Valid position deviation",
        0 <= final_deviation[
            "mean_position_error"
        ] <= 1,
    )

    check(
        "Valid dimension deviation",
        0 <= final_deviation[
            "mean_size_error"
        ] <= 1,
    )

    check(
        "Valid total geometry deviation",
        0 <= final_deviation[
            "mean_absolute_geometry_error"
        ] <= 1,
    )

    recalculated = calculate_housetune_deviation(
        result["geometry"],
        context["housetune_targets"],
    )

    check(
        "Independent deviation reproducible",
        recalculated == final_deviation,
    )

    # ========================================================
    # 6. ZERO-WEIGHT MODEL CONSTRUCTION
    # ========================================================

    print("\n===== MODEL INFLUENCE CONTROL =====")

    zero_context = build_hybrid_geometry_model(
        raw_spec=raw_spec,
        inference_response=inference_response,
        config=TEST_CONFIG,
        position_weight=0,
        size_weight=0,
    )

    zero_penalties = [
        penalty
        for penalty in zero_context[
            "optimization_penalties"
        ]
        if penalty["category"] in {
            "housetune_position",
            "housetune_size",
        }
    ]

    check(
        "Zero-weight model valid",
        not zero_context["model"].validate(),
    )

    check(
        "Zero HouseTune position coefficient",
        zero_context["optimization_weights"][
            "housetune_position"
        ] == 0,
    )

    check(
        "Zero HouseTune dimension coefficient",
        zero_context["optimization_weights"][
            "housetune_size"
        ] == 0,
    )

    check(
        "Learned objective contribution disabled",
        all(
            penalty["weight"] == 0
            for penalty in zero_penalties
        ),
    )

    # ========================================================
    # 7. INVALID INPUT HANDLING
    # ========================================================

    print("\n===== INVALID INPUT TESTS =====")

    invalid_result = safely_solve_hybrid_geometry(
        raw_spec=raw_spec,
        inference_response=inference_response,
        position_weight=-1,
    )

    check(
        "Invalid weight rejected",
        not invalid_result["success"],
    )

    check(
        "Invalid input status returned",
        invalid_result["status"] == "INVALID_INPUT",
    )

    check(
        "Original specification still unchanged",
        raw_spec == original_spec,
    )

    check(
        "Original predictions still unchanged",
        inference_response == original_response,
    )

    check(
        "Door implementation not falsely claimed",
        not result["doors_implemented"],
    )

    check(
        "Circulation verification not falsely claimed",
        not result["circulation_verified"],
    )

    # ========================================================
    # 8. EXPORT
    # ========================================================

    print("\n===== HYBRID GEOMETRY EXPORT =====")

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_PATH.write_text(
        json.dumps(
            result,
            indent=4,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    check(
        "Hybrid JSON generated",
        OUTPUT_PATH.is_file(),
    )

    exported = json.loads(
        OUTPUT_PATH.read_text(
            encoding="utf-8"
        )
    )

    check(
        "Exported geometry preserved",
        exported["geometry"]
        == result["geometry"],
    )

    # ========================================================
    # 9. FINAL SUMMARY
    # ========================================================

    print("\n===== HYBRID SOLVER SUMMARY =====")

    print(json.dumps({
        "success": result["success"],

        "solver_status": optimization[
            "solver_status"
        ],

        "selected_solution": optimization[
            "selected_solution"
        ],

        "housetune_integrated": result[
            "housetune_integrated"
        ],

        "optimality_proven": optimization[
            "optimality_proven"
        ],

        "all_hard_constraints_verified": (
            result["verification"][
                "all_supported_hard_geometry_verified"
            ]
        ),

        "total_rooms": len(
            result["geometry"]["rooms"]
        ),

        "housetune_penalties": result[
            "housetune"
        ]["penalty_count"],

        "baseline_penalty": optimization[
            "baseline_penalty"
        ],

        "final_penalty": optimization[
            "final_penalty"
        ],

        "improvement_percentage": optimization[
            "improvement_percentage"
        ],

        "baseline_model_position_error": (
            baseline_deviation[
                "mean_position_error"
            ]
        ),

        "final_model_position_error": (
            final_deviation[
                "mean_position_error"
            ]
        ),

        "baseline_model_size_error": (
            baseline_deviation[
                "mean_size_error"
            ]
        ),

        "final_model_size_error": (
            final_deviation[
                "mean_size_error"
            ]
        ),

        "baseline_model_geometry_error": (
            baseline_deviation[
                "mean_absolute_geometry_error"
            ]
        ),

        "final_model_geometry_error": (
            final_deviation[
                "mean_absolute_geometry_error"
            ]
        ),

        "area_summary": result[
            "geometry"
        ]["area_summary"],

        "statistics": result["statistics"],

        "fallback_reason": result[
            "housetune"
        ]["fallback_reason"],

        "output_path": str(OUTPUT_PATH),

        "tests_passed": passed,

    }, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print("\nAll hybrid solver tests passed!")


if __name__ == "__main__":

    main()