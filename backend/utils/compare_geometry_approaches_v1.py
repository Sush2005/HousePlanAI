"""
HousePlan AI - Comparative Geometry Evaluation V1

Compares:
1. HouseTune learned geometry
2. Optimized spatial solver geometry
3. Hybrid HouseTune + spatial solver geometry
"""

import json

from pathlib import Path
from itertools import combinations

from utils.housetune_geometry_adapter_v1 import (
    prepare_housetune_targets,
)

from utils.hybrid_spatial_solver_v1 import (
    calculate_housetune_deviation,
)

from utils.test_advanced_solver_integration_v1 import (
    make_original_houseplan_spec,
)


BACKEND_DIRECTORY = Path(__file__).resolve().parents[1]

GENERATED_DIRECTORY = BACKEND_DIRECTORY / "generated"


# ============================================================
# 1. LOAD EXISTING OUTPUTS
# ============================================================

def load_json(filename):

    path = GENERATED_DIRECTORY / filename

    if not path.is_file():

        raise FileNotFoundError(path)

    return json.loads(
        path.read_text(encoding="utf-8")
    )


# ============================================================
# 2. CONVERT MODEL PREDICTIONS INTO RECTANGLES
# ============================================================

def extract_model_rectangles(target_response):

    rectangles = []

    for room in target_response["targets"]:

        target = room["targets"]

        width = target["width"]

        length = target["length"]

        x = (
            target["center_x2"] - width
        ) / 2

        y = (
            target["center_y2"] - length
        ) / 2

        rectangles.append({
            "room_id": room["room_id"],
            "room_type": room["room_type"],

            "x": x,
            "y": y,

            "width": width,
            "length": length,

            "x_end": x + width,
            "y_end": y + length,
        })

    return rectangles


# ============================================================
# 3. EXTRACT SOLVER RECTANGLES
# ============================================================

def extract_solver_rectangles(geometry):

    rectangles = []

    for room in geometry["rooms"]:

        rectangle = room["geometry_inches"]

        rectangles.append({
            "room_id": room["room_id"],
            "room_type": room["room_type"],

            "x": rectangle["x"],
            "y": rectangle["y"],

            "width": rectangle["width"],
            "length": rectangle["length"],

            "x_end": (
                rectangle["x"]
                + rectangle["width"]
            ),

            "y_end": (
                rectangle["y"]
                + rectangle["length"]
            ),
        })

    return rectangles


# ============================================================
# 4. CALCULATE ROOM OVERLAP
# ============================================================

def calculate_overlap_area(first, second):

    overlap_width = max(
        0,

        min(
            first["x_end"],
            second["x_end"],
        )
        - max(
            first["x"],
            second["x"],
        ),
    )

    overlap_length = max(
        0,

        min(
            first["y_end"],
            second["y_end"],
        )
        - max(
            first["y"],
            second["y"],
        ),
    )

    return overlap_width * overlap_length


def evaluate_room_overlaps(rectangles):

    overlapping_pairs = []

    total_pairwise_overlap = 0

    for first, second in combinations(
        rectangles, 2
    ):

        overlap = calculate_overlap_area(
            first,
            second,
        )

        if overlap > 0:

            overlapping_pairs.append({
                "room_a": first["room_id"],
                "room_b": second["room_id"],

                "overlap_sqft": overlap / 144,
            })

            total_pairwise_overlap += overlap

    return {
        "overlapping_pair_count": len(
            overlapping_pairs
        ),

        "pairwise_overlap_area_sqft": (
            total_pairwise_overlap / 144
        ),

        "overlapping_pairs": overlapping_pairs,
    }


# ============================================================
# 5. PLOT BOUNDARY VERIFICATION
# ============================================================

def evaluate_plot_boundaries(rectangles, plot):

    violations = []

    for room in rectangles:

        if (
            room["x"] < 0
            or room["y"] < 0
            or room["x_end"] > plot["width"]
            or room["y_end"] > plot["length"]
        ):

            violations.append(
                room["room_id"]
            )

    return {
        "boundary_violation_count": len(
            violations
        ),

        "violating_rooms": violations,
    }


# ============================================================
# 6. ROOM PRESERVATION
# ============================================================

def evaluate_room_preservation(
    rectangles,
    expected_ids,
):

    actual_ids = {
        room["room_id"]
        for room in rectangles
    }

    expected_ids = set(expected_ids)

    missing = expected_ids - actual_ids

    unexpected = actual_ids - expected_ids

    return {
        "expected_room_count": len(expected_ids),

        "actual_room_count": len(rectangles),

        "preserved_room_count": len(
            actual_ids & expected_ids
        ),

        "missing_rooms": sorted(missing),

        "unexpected_rooms": sorted(unexpected),

        "all_rooms_preserved": (
            not missing
            and not unexpected
            and len(rectangles) == len(expected_ids)
        ),
    }


# ============================================================
# 7. COMMON GEOMETRY EVALUATION
# ============================================================

def evaluate_rectangles(
    rectangles,
    plot,
    expected_ids,
):

    return {
        "room_preservation": (
            evaluate_room_preservation(
                rectangles,
                expected_ids,
            )
        ),

        "overlap": evaluate_room_overlaps(
            rectangles
        ),

        "boundaries": evaluate_plot_boundaries(
            rectangles,
            plot,
        ),
    }


# ============================================================
# 8. SOLVER OUTPUT EVALUATION
# ============================================================

def evaluate_solver_output(
    response,
    target_response,
    expected_ids,
):

    if not response.get("success"):

        raise ValueError(
            "Solver output was unsuccessful."
        )

    geometry = response["geometry"]

    rectangles = extract_solver_rectangles(
        geometry
    )

    evaluation = evaluate_rectangles(
        rectangles,
        target_response["plot"],
        expected_ids,
    )

    area_summary = geometry["area_summary"]

    building_area = area_summary[
        "building_footprint_area_sqft"
    ]

    indoor_area = area_summary[
        "indoor_room_area_sqft"
    ]

    evaluation.update({

        "hard_constraints_verified": (
            response["verification"][
                "all_supported_hard_geometry_verified"
            ]
        ),

        "verification_layers_passed": (
            response["verification"][
                "passed_verification_layers"
            ]
        ),

        "verification_layers_total": (
            response["verification"][
                "total_verification_layers"
            ]
        ),

        "housetune_deviation": (
            calculate_housetune_deviation(
                geometry,
                target_response,
            )
        ),

        "area_summary": area_summary,

        "building_utilization_percentage": (
            indoor_area / building_area * 100
            if building_area > 0
            else None
        ),

        "statistics": response.get(
            "statistics", {}
        ),

        "housetune_integrated": response.get(
            "housetune_integrated", False
        ),

        "doors_verified": False,

        "circulation_verified": False,
    })

    return evaluation


# ============================================================
# 9. COMPARE EXISTING OUTPUTS
# ============================================================

def compare_geometry_approaches():

    inference = load_json(
        "housetune_predictions_v1.json"
    )

    solver_only = load_json(
        "optimized_houseplan_v1.json"
    )

    hybrid = load_json(
        "hybrid_houseplan_v1.json"
    )

    raw_spec = make_original_houseplan_spec()

    target_response = prepare_housetune_targets(
        inference,
        raw_spec,
    )

    expected_ids = {
        room["id"]
        for room in raw_spec["rooms"]
    }

    learned_ids = {
        room["room_id"]
        for room in target_response["targets"]
    }

    plot = target_response["plot"]

    model_rectangles = extract_model_rectangles(
        target_response
    )

    # Evaluate HouseTune against its supported scope.

    model_evaluation = evaluate_rectangles(
        model_rectangles,
        plot,
        learned_ids,
    )

    # Separately evaluate full requested room coverage.

    model_evaluation[
        "full_specification_coverage"
    ] = evaluate_room_preservation(
        model_rectangles,
        expected_ids,
    )

    model_evaluation.update({
        "hard_constraints_verified": None,

        "building_utilization_percentage": None,

        "housetune_deviation": None,

        "housetune_integrated": False,

        "doors_verified": False,

        "circulation_verified": False,

        "note": (
            "HouseTune predictions contain learned "
            "rooms only. Complete architectural "
            "verification is not applicable."
        ),
    })

    solver_evaluation = evaluate_solver_output(
        solver_only,
        target_response,
        expected_ids,
    )

    hybrid_evaluation = evaluate_solver_output(
        hybrid,
        target_response,
        expected_ids,
    )

    solver_error = solver_evaluation[
        "housetune_deviation"
    ]["mean_absolute_geometry_error"]

    hybrid_error = hybrid_evaluation[
        "housetune_deviation"
    ]["mean_absolute_geometry_error"]

    solver_gap = solver_evaluation[
        "area_summary"
    ]["unallocated_building_area_sqft"]

    hybrid_gap = hybrid_evaluation[
        "area_summary"
    ]["unallocated_building_area_sqft"]

    return {
        "version": "1.0",

        "success": True,

        "comparison_type": (
            "preliminary_saved_output_comparison"
        ),

        "model_only": model_evaluation,

        "solver_only": solver_evaluation,

        "hybrid": hybrid_evaluation,

        "comparison": {

            "solver_only_model_error": solver_error,

            "hybrid_model_error": hybrid_error,

            "model_agreement_improved": (
                hybrid_error < solver_error
            ),

            "model_error_reduction_percentage": (
                (solver_error - hybrid_error)
                / solver_error * 100
                if solver_error > 0
                else None
            ),

            "solver_only_unallocated_sqft": (
                solver_gap
            ),

            "hybrid_unallocated_sqft": hybrid_gap,

            "unallocated_area_change_sqft": (
                hybrid_gap - solver_gap
            ),

            "compactness_improved": (
                hybrid_gap < solver_gap
            ),
        },

        "limitations": [
            "Single architectural test specification.",

            "Saved runs are not a controlled "
            "performance benchmark.",

            "Plot-relative model scaling remains "
            "experimental.",

            "Model agreement is not ground-truth "
            "architectural accuracy.",

            "Pairwise overlap area may count "
            "multiply-overlapping regions more "
            "than once.",

            "Walls, doors and circulation "
            "are not verified.",
        ],
    }


# ============================================================
# 10. DISPLAY AND EXPORT
# ============================================================

def main():

    report = compare_geometry_approaches()

    print("\n===== GEOMETRY COMPARISON =====")

    for approach in (
        "model_only",
        "solver_only",
        "hybrid",
    ):

        result = report[approach]

        print(f"\n--- {approach.upper()} ---")

        print(
            "Rooms:",
            result["room_preservation"][
                "actual_room_count"
            ],
        )

        print(
            "Overlapping pairs:",
            result["overlap"][
                "overlapping_pair_count"
            ],
        )

        print(
            "Overlap area (sqft):",
            round(
                result["overlap"][
                    "pairwise_overlap_area_sqft"
                ],
                4,
            ),
        )

        print(
            "Boundary violations:",
            result["boundaries"][
                "boundary_violation_count"
            ],
        )

        print(
            "Hard constraints verified:",
            result["hard_constraints_verified"],
        )

        if result["housetune_deviation"]:

            print(
                "HouseTune geometry error:",
                result["housetune_deviation"][
                    "mean_absolute_geometry_error"
                ],
            )

        print(
            "Building utilization:",
            result["building_utilization_percentage"],
        )

    print("\n===== SOLVER VS HYBRID =====")

    print(json.dumps(
        report["comparison"],
        indent=4,
    ))

    output_path = (
        GENERATED_DIRECTORY
        / "geometry_comparison_report_v1.json"
    )

    output_path.write_text(
        json.dumps(
            report,
            indent=4,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    print("\nReport saved:", output_path)


if __name__ == "__main__":

    main()