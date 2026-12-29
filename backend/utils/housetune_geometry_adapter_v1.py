"""
HousePlan AI - HouseTune Geometry Target Adapter V1

Converts normalized HouseTune predictions into
integer geometry targets for OR-Tools.
"""

import math

from utils.spatial_constraint_solver_v1 import (
    prepare_solver_inputs_from_raw_spec,
)


ADAPTER_VERSION = "1.0"

DEFAULT_POSITION_WEIGHT = 1

DEFAULT_SIZE_WEIGHT = 3

SUPPORTED_REFERENCE_FRAMES = {
    "plot",
}


# ============================================================
# 1. VALIDATE NORMALIZED GEOMETRY
# ============================================================

def validate_normalized_geometry(geometry):

    if not isinstance(geometry, dict):

        raise ValueError(
            "Predicted geometry must be a dictionary."
        )

    required = (
        "center_x",
        "center_y",
        "width",
        "length",
    )

    validated = {}

    for key in required:

        value = geometry.get(key)

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):

            raise ValueError(
                f"Invalid normalized value: {key}"
            )

        if not 0 <= value <= 1:

            raise ValueError(
                f"{key} must be between 0 and 1."
            )

        if key in ("width", "length") and value <= 0:

            raise ValueError(
                f"{key} must be positive."
            )

        validated[key] = float(value)

    return validated


# ============================================================
# 2. VALIDATE TARGET WEIGHTS
# ============================================================

def validate_target_weight(weight):

    if type(weight) is not int or not 0 <= weight <= 100:

        raise ValueError(
            "Target weight must be an integer "
            "between 0 and 100."
        )

    return weight


# ============================================================
# 3. NORMALIZED GEOMETRY CONVERSION
# ============================================================

def convert_normalized_geometry_to_targets(
    geometry,
    plot,
):

    geometry = validate_normalized_geometry(
        geometry
    )

    plot_width = plot["width"]

    plot_length = plot["length"]

    if plot.get("unit") != "inch":

        raise ValueError(
            "Solver plot must use inches."
        )

    if (
        type(plot_width) is not int
        or type(plot_length) is not int
        or plot_width <= 0
        or plot_length <= 0
    ):

        raise ValueError(
            "Invalid solver plot dimensions."
        )

    return {
        "center_x2": round(
            geometry["center_x"] * plot_width * 2
        ),

        "center_y2": round(
            geometry["center_y"] * plot_length * 2
        ),

        "width": max(
            1,
            round(
                geometry["width"] * plot_width
            ),
        ),

        "length": max(
            1,
            round(
                geometry["length"] * plot_length
            ),
        ),
    }


# ============================================================
# 4. PREPARE ALL HOUSETUNE TARGETS
# ============================================================

def prepare_housetune_targets(
    inference_response,
    raw_spec,
    reference_frame="plot",
    position_weight=DEFAULT_POSITION_WEIGHT,
    size_weight=DEFAULT_SIZE_WEIGHT,
):

    if inference_response.get("success") is not True:

        raise ValueError(
            "HouseTune inference was unsuccessful."
        )

    if reference_frame not in SUPPORTED_REFERENCE_FRAMES:

        raise ValueError(
            "Unsupported geometry reference frame."
        )

    position_weight = validate_target_weight(
        position_weight
    )

    size_weight = validate_target_weight(
        size_weight
    )

    prepared = prepare_solver_inputs_from_raw_spec(
        raw_spec
    )

    if (
        inference_response.get("complete_spec")
        != prepared["complete_spec"]
    ):

        raise ValueError(
            "Inference and solver specifications differ."
        )

    plot = prepared["plot"]

    room_lookup = {
        room["id"]: room
        for room in prepared["rooms"]
    }

    expected_ids = set(
        prepared["learned_room_ids"]
    )

    predictions = inference_response.get(
        "predictions"
    )

    if not isinstance(predictions, list):

        raise ValueError(
            "Predictions must be a list."
        )

    targets = []

    seen_ids = set()

    for prediction in predictions:

        room_id = prediction["room_id"]

        if room_id in seen_ids:

            raise ValueError(
                f"Duplicate prediction: {room_id}"
            )

        if room_id not in expected_ids:

            raise ValueError(
                f"Unexpected learned room: {room_id}"
            )

        room = room_lookup[room_id]

        if prediction["room_type"] != room["type"]:

            raise ValueError(
                f"Room type mismatch: {room_id}"
            )

        if prediction.get("unit") != "normalized":

            raise ValueError(
                f"Invalid prediction unit: {room_id}"
            )

        normalized = validate_normalized_geometry(
            prediction["predicted_geometry"]
        )

        geometry_targets = (
            convert_normalized_geometry_to_targets(
                normalized,
                plot,
            )
        )

        targets.append({
            "room_id": room_id,
            "room_type": room["type"],

            "normalized_prediction": normalized,

            "targets": geometry_targets,

            "weights": {
                "center_x2": position_weight,
                "center_y2": position_weight,
                "width": size_weight,
                "length": size_weight,
            },

            "priority": "soft",

            "source": "HouseTune_V2.1",

            "reference_frame": reference_frame,

            "unit": "inch",

            "center_coordinate_scale": 2,
        })

        seen_ids.add(room_id)

    if seen_ids != expected_ids:

        raise ValueError(
            "Missing learned room predictions: "
            f"{sorted(expected_ids - seen_ids)}"
        )

    return {
        "version": ADAPTER_VERSION,

        "success": True,

        "reference_frame": reference_frame,

        "reference_frame_confirmed": False,

        "target_count": len(targets),

        "target_parameter_count": len(targets) * 4,

        "position_weight": position_weight,

        "size_weight": size_weight,

        "targets": targets,

        "excluded_room_ids": (
            prepared["architectural_room_ids"]
        ),

        "plot": plot,

        "hard_constraints_modified": False,

        "warnings": [
            "Plot-relative scaling is an experimental "
            "assumption pending training normalization "
            "verification."
        ],
    }