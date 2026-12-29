"""
HousePlan AI - Compact Geometry Optimizer Tests V2

Tests:
- Actual hybrid geometry refinement
- Mandatory constraint preservation
- Compactness improvement
- Area growth prevention
- HouseTune geometry preservation
- Room proportions
- Zero-gap handling
- Safe fallback
"""

import json

from pathlib import Path
from copy import deepcopy

from utils.hybrid_spatial_solver_v1 import (
    build_hybrid_geometry_model,
    calculate_housetune_deviation,
)

from utils.housetune_geometry_adapter_v1 import (
    prepare_housetune_targets,
)

from utils.compact_geometry_optimizer_v2 import (
    refine_compact_geometry,
    compare_partition_results,
)

from utils.dynamic_architectural_partition_v2 import (
    analyze_architectural_partition,
)

from utils.test_advanced_solver_integration_v1 import (
    make_original_houseplan_spec,
)


BACKEND_DIRECTORY = Path(
    __file__
).resolve().parents[1]

GENERATED_DIRECTORY = (
    BACKEND_DIRECTORY / "generated"
)

TEST_CONFIG = {
    "timeout_seconds": 60.0,
    "num_search_workers": 8,
    "random_seed": 42,
    "log_search_progress": False,
}

TOLERANCE = 0.000001


# ============================================================
# 1. LOAD EXISTING OUTPUTS
# ============================================================

def load_json(filename):

    return json.loads(
        (
            GENERATED_DIRECTORY / filename
        ).read_text(encoding="utf-8")
    )


def get_room_lookup(geometry):

    return {
        room["room_id"]: room
        for room in geometry["rooms"]
    }


def get_living_room_proportion(analysis):

    for room in analysis["room_proportions"]:

        if room["room_type"] == "LivingRoom":

            return room

    raise ValueError("Living room not found.")


# ============================================================
# 2. MAIN TEST
# ============================================================

def main():

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 3. INPUT PREPARATION
    # ========================================================

    print("\n===== INPUT PREPARATION =====")

    raw_spec = make_original_houseplan_spec()

    inference = load_json(
        "housetune_predictions_v1.json"
    )

    hybrid = load_json(
        "hybrid_houseplan_v1.json"
    )

    original_spec = deepcopy(raw_spec)

    original_inference = deepcopy(inference)

    original_hybrid = deepcopy(hybrid)

    check(
        "Original hybrid response successful",
        hybrid["success"],
    )

    check(
        "Original hard constraints verified",
        hybrid["verification"][
            "all_supported_hard_geometry_verified"
        ],
    )

    check(
        "HouseTune integration active",
        hybrid["housetune_integrated"],
    )

    # ========================================================
    # 4. REBUILD HYBRID SOLVER CONTEXT
    # ========================================================

    print("\n===== HYBRID MODEL PREPARATION =====")

    context = build_hybrid_geometry_model(
        raw_spec=raw_spec,
        inference_response=inference,
        config=TEST_CONFIG,
    )

    check(
        "All ten rooms available",
        len(context["room_ids"]) == 10,
    )

    check(
        "Hybrid optimization penalties available",
        len(context["optimization_penalties"]) > 0,
    )

    check(
        "Hybrid model valid",
        not context["model"].validate(),
    )

    # ========================================================
    # 5. EXECUTE COMPACTNESS REFINEMENT
    # ========================================================

    print("\n===== COMPACT GEOMETRY REFINEMENT =====")

    print(
        "Executing compactness and quality phases..."
    )

    result = refine_compact_geometry(
        context=context,
        original_response=hybrid,
        config=TEST_CONFIG,
    )

    check(
        "Refinement response successful",
        result["success"],
    )

    check(
        "Valid selected solution",
        result["selected_solution"]
        in ("original", "refined"),
    )

    check(
        "Final hard constraints verified",
        result["verification"][
            "all_supported_hard_geometry_verified"
        ],
    )

    check(
        "All ten rooms retained",
        len(result["geometry"]["rooms"]) == 10,
    )

    check(
        "Original specification unchanged",
        raw_spec == original_spec,
    )

    check(
        "Original predictions unchanged",
        inference == original_inference,
    )

    check(
        "Original hybrid response unchanged",
        hybrid == original_hybrid,
    )

    # ========================================================
    # 6. COMPACTNESS VERIFICATION
    # ========================================================

    print("\n===== COMPACTNESS VERIFICATION =====")

    before = result[
        "original_partition_analysis"
    ]

    after = result[
        "refined_partition_analysis"
    ]

    comparison = result["comparison"]

    before_area = before["area_summary"]

    after_area = after["area_summary"]

    check(
        "Original area conservation verified",
        before_area["area_conservation_verified"],
    )

    check(
        "Refined area conservation verified",
        after_area["area_conservation_verified"],
    )

    check(
        "Unallocated area did not increase",
        after_area["unallocated_area_sqft"]
        <= before_area["unallocated_area_sqft"]
        + TOLERANCE,
    )

    check(
        "Gap reduction non-negative",
        comparison["gap_reduction_sqft"]
        >= -TOLERANCE,
    )

    check(
        "Building footprint did not increase",
        after_area["building_area_sqft"]
        <= before_area["building_area_sqft"]
        + TOLERANCE,
    )

    check(
        "Indoor room area not artificially inflated",
        after_area["occupied_area_sqft"]
        <= before_area["occupied_area_sqft"]
        + TOLERANCE,
    )

    check(
        "Independent comparison reproducible",
        comparison
        == compare_partition_results(
            before, after
        ),
    )

    check(
        "Selection consistent with improvement",
        (
            result["selected_solution"] == "refined"
            and comparison["compactness_improved"]
        )
        or (
            result["selected_solution"] == "original"
            and result["geometry"] == hybrid["geometry"]
        ),
    )

    # ========================================================
    # 7. ROOM PRESERVATION
    # ========================================================

    print("\n===== ROOM PRESERVATION =====")

    original_rooms = get_room_lookup(
        hybrid["geometry"]
    )

    refined_rooms = get_room_lookup(
        result["geometry"]
    )

    check(
        "Original room IDs preserved",
        set(original_rooms) == set(refined_rooms),
    )

    for room_id in original_rooms:

        check(
            f"{room_id}: room type preserved",
            original_rooms[room_id]["room_type"]
            == refined_rooms[room_id]["room_type"],
        )

    for room_id in (
        "pooja_1",
        "garden_1",
        "parking_1",
    ):

        check(
            f"{room_id}: architectural space retained",
            refined_rooms[room_id][
                "is_architectural_space"
            ],
        )

    # ========================================================
    # 8. ORIGINAL MANDATORY ROOM ORDER
    # ========================================================

    print("\n===== MANDATORY ROOM ORDER =====")

    sequence = [
        "bath_1",
        "pooja_1",
        "kitchen_1",
        "dining_1",
    ]

    for first, second in zip(
        sequence, sequence[1:]
    ):

        first_geometry = refined_rooms[first][
            "geometry_inches"
        ]

        second_geometry = refined_rooms[second][
            "geometry_inches"
        ]

        check(
            f"{first} remains left of {second}",
            first_geometry["x"]
            + first_geometry["width"]
            <= second_geometry["x"],
        )

    # ========================================================
    # 9. HOUSETUNE GEOMETRY DEVIATION
    # ========================================================

    print("\n===== HOUSETUNE DEVIATION =====")

    target_response = prepare_housetune_targets(
        inference_response=inference,
        raw_spec=raw_spec,
    )

    original_deviation = (
        calculate_housetune_deviation(
            hybrid["geometry"],
            target_response,
        )
    )

    refined_deviation = (
        calculate_housetune_deviation(
            result["geometry"],
            target_response,
        )
    )

    original_error = original_deviation[
        "mean_absolute_geometry_error"
    ]

    refined_error = refined_deviation[
        "mean_absolute_geometry_error"
    ]

    check(
        "Original model deviation valid",
        original_error >= 0,
    )

    check(
        "Refined model deviation valid",
        refined_error >= 0,
    )

    check(
        "HouseTune integration metadata retained",
        result["housetune_integrated"],
    )

    deviation_comparison = {
        "original_geometry_error": original_error,

        "refined_geometry_error": refined_error,

        "absolute_error_change": (
            refined_error - original_error
        ),

        "model_agreement_improved": (
            refined_error < original_error
        ),

        "relative_error_change_percentage": (
            (refined_error - original_error)
            / original_error * 100
            if original_error > 0
            else None
        ),
    }

    result["housetune_comparison"] = (
        deviation_comparison
    )

    # ========================================================
    # 10. ROOM PROPORTIONS
    # ========================================================

    print("\n===== ROOM PROPORTIONS =====")

    original_living = get_living_room_proportion(
        before
    )

    refined_living = get_living_room_proportion(
        after
    )

    check(
        "All indoor proportions evaluated",
        len(after["room_proportions"]) == 8,
    )

    check(
        "All aspect ratios valid",
        all(
            room["aspect_ratio"] >= 1
            for room in after["room_proportions"]
        ),
    )

    check(
        "Indoor area shares sum to 100 percent",
        abs(
            sum(
                room["indoor_area_share_percentage"]
                for room in after["room_proportions"]
            ) - 100
        ) < TOLERANCE,
    )

    result["proportion_comparison"] = {

        "original_living_area_sqft": (
            original_living["area_sqft"]
        ),

        "refined_living_area_sqft": (
            refined_living["area_sqft"]
        ),

        "original_living_area_share": (
            original_living[
                "indoor_area_share_percentage"
            ]
        ),

        "refined_living_area_share": (
            refined_living[
                "indoor_area_share_percentage"
            ]
        ),
    }

    # ========================================================
    # 11. ZERO-GAP HANDLING
    # ========================================================

    print("\n===== ZERO-GAP HANDLING =====")

    # Synthetic geometry tests only the early-return
    # behavior, not full architectural feasibility.

    compact_response = {
        "success": True,

        "verification": {
            "all_supported_hard_geometry_verified": True,
        },

        "housetune_integrated": False,

        "geometry": {

            "building_footprint": {
                "x": 0,
                "y": 0,
                "width": 240,
                "length": 240,
            },

            "rooms": [
                {
                    "room_id": "living_1",
                    "room_type": "LivingRoom",
                    "is_outdoor_space": False,

                    "geometry_inches": {
                        "x": 0,
                        "y": 0,
                        "width": 120,
                        "length": 240,
                    },
                },

                {
                    "room_id": "bedroom_1",
                    "room_type": "CommonRoom",
                    "is_outdoor_space": False,

                    "geometry_inches": {
                        "x": 120,
                        "y": 0,
                        "width": 120,
                        "length": 240,
                    },
                },
            ],
        },
    }

    compact_original = deepcopy(
        compact_response
    )

    # No solver context required for zero-gap
    # early return.

    compact_result = refine_compact_geometry(
        context=None,
        original_response=compact_response,
    )

    check(
        "Already compact geometry recognized",
        compact_result["status"]
        == "ALREADY_COMPACT",
    )

    check(
        "Compact geometry not modified",
        not compact_result["geometry_modified"],
    )

    check(
        "Original compact geometry retained",
        compact_result["geometry"]
        == compact_original["geometry"],
    )

    check(
        "No unnecessary solver execution",
        compact_result["statistics"] == {},
    )

    check(
        "Zero unallocated area preserved",
        compact_result["comparison"][
            "refined_unallocated_sqft"
        ] == 0,
    )

    # ========================================================
    # 12. INVALID INPUT HANDLING
    # ========================================================

    print("\n===== INVALID INPUT HANDLING =====")

    invalid_response = deepcopy(hybrid)

    invalid_response["verification"][
        "all_supported_hard_geometry_verified"
    ] = False

    try:

        refine_compact_geometry(
            context=None,
            original_response=invalid_response,
        )

    except ValueError:

        check(
            "Unverified geometry rejected",
            True,
        )

    else:

        check(
            "Unverified geometry rejected",
            False,
        )

    check(
        "Doors not falsely implemented",
        not result["doors_implemented"],
    )

    check(
        "Circulation not falsely verified",
        not result["circulation_verified"],
    )

    check(
        "Architectural usability not falsely verified",
        not result[
            "architectural_usability_verified"
        ],
    )

    # ========================================================
    # 13. EXPORT
    # ========================================================

    print("\n===== EXPORT =====")

    output_path = (
        GENERATED_DIRECTORY
        / "compact_houseplan_v2.json"
    )

    output_path.write_text(
        json.dumps(
            result,
            indent=4,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    check(
        "Compact geometry JSON exported",
        output_path.is_file(),
    )

    exported = json.loads(
        output_path.read_text(encoding="utf-8")
    )

    check(
        "Exported geometry preserved",
        exported["geometry"] == result["geometry"],
    )

    # ========================================================
    # 14. FINAL SUMMARY
    # ========================================================

    print("\n===== COMPACT REFINEMENT SUMMARY =====")

    summary = {

        "success": result["success"],

        "status": result["status"],

        "selected_solution": (
            result["selected_solution"]
        ),

        "geometry_modified": (
            result["geometry_modified"]
        ),

        "compactness": comparison,

        "housetune_comparison": (
            deviation_comparison
        ),

        "proportion_comparison": (
            result["proportion_comparison"]
        ),

        "original_area_summary": before_area,

        "refined_area_summary": after_area,

        "statistics": result["statistics"],

        "fallback_reason": result["fallback_reason"],

        "output_path": str(output_path),

        "tests_passed": passed,
    }

    print(json.dumps(
        summary,
        indent=4,
    ))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll compact geometry optimizer "
        "safety tests passed!"
    )

    if comparison["compactness_improved"]:

        print(
            "Actual compactness improvement achieved."
        )

    else:

        print(
            "WARNING: No compactness improvement "
            "achieved. Further optimization required."
        )


if __name__ == "__main__":

    main()