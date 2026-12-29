"""
HousePlan AI - HouseTune Inference Tests
"""

import json

from copy import deepcopy
from pathlib import Path

import torch

from utils.housetune_inference_v1 import (
    HouseTuneInferenceEngine,
    prepare_housetune_inputs,
    export_housetune_predictions,
)

from utils.test_advanced_solver_integration_v1 import (
    make_original_houseplan_spec,
)


BACKEND_DIRECTORY = (
    Path(__file__).resolve().parents[1]
)

OUTPUT_PATH = (
    BACKEND_DIRECTORY
    / "generated"
    / "housetune_predictions_v1.json"
)


USER_PROMPT = """
Design a single-floor 2BHK house on a 60 by 70 feet plot.

Include a living room, master bedroom,
common bedroom, common bathroom, pooja room,
kitchen, dining room, attached master bathroom,
garden and parking.

Arrange the common bathroom, pooja room,
kitchen and dining room from left to right
in the rear section.

Keep the kitchen near the dining room.
Keep the master bedroom away from the kitchen.
Provide parking in the front section.
""".strip()


def main():

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    raw_spec = make_original_houseplan_spec()

    original_spec = deepcopy(raw_spec)

    # ========================================================
    # 1. INPUT PREPARATION
    # ========================================================

    print("\n===== MODEL INPUT PREPARATION =====")

    prepared = prepare_housetune_inputs(
        raw_spec
    )

    check(
        "Input specification unchanged",
        raw_spec == original_spec,
    )

    check(
        "Layout shape correct",
        tuple(prepared["layout_init"].shape)
        == (1, 12, 14),
    )

    check(
        "Room mask shape correct",
        tuple(prepared["room_mask"].shape)
        == (1, 12),
    )

    check(
        "Seven learned rooms available",
        prepared["active_room_count"] == 7,
    )

    check(
        "Complete specification retains ten rooms",
        len(prepared["complete_spec"]["rooms"]) == 10,
    )

    mapped_rooms = {
        room["id"]
        for room in prepared["slot_to_room"].values()
    }

    for room_id in (
        "pooja_1",
        "garden_1",
        "parking_1",
    ):

        check(
            f"{room_id} excluded from model tensor",
            room_id not in mapped_rooms,
        )

    # ========================================================
    # 2. MODEL LOADING
    # ========================================================

    print("\n===== MODEL LOADING =====")

    engine = HouseTuneInferenceEngine()

    metadata = engine.load()

    check(
        "Inference engine loaded",
        engine.loaded,
    )

    check(
        "Trained model loaded",
        engine.model is not None,
    )

    check(
        "Text encoder loaded",
        engine.text_encoder is not None,
    )

    check(
        "Model in evaluation mode",
        not engine.model.training,
    )

    check(
        "Text encoder in evaluation mode",
        not engine.text_encoder.training,
    )

    check(
        "Model parameters available",
        metadata["model_parameters"] > 0,
    )

    original_model = engine.model

    engine.load()

    check(
        "Existing model reused",
        engine.model is original_model,
    )

    print(json.dumps(metadata, indent=4))

    # ========================================================
    # 3. REAL MODEL INFERENCE
    # ========================================================

    print("\n===== HOUSE TUNE INFERENCE =====")

    response = engine.predict(
        USER_PROMPT,
        raw_spec,
    )

    check(
        "Inference successful",
        response["success"],
    )

    check(
        "Final geometry shape correct",
        tuple(response["final_geometry"].shape)
        == (1, 12, 14),
    )

    check(
        "Final geometry finite",
        bool(
            torch.isfinite(
                response["final_geometry"]
            ).all()
        ),
    )

    check(
        "Seven room predictions returned",
        len(response["predictions"]) == 7,
    )

    check(
        "Specification unchanged after inference",
        raw_spec == original_spec,
    )

    # ========================================================
    # 4. PREDICTION VALIDATION
    # ========================================================

    print("\n===== ROOM PREDICTIONS =====")

    predicted_ids = set()

    for prediction in response["predictions"]:

        room_id = prediction["room_id"]

        predicted_ids.add(room_id)

        geometry = prediction["predicted_geometry"]

        check(
            f"{room_id}: positive width",
            geometry["width"] > 0,
        )

        check(
            f"{room_id}: positive length",
            geometry["length"] > 0,
        )

        check(
            f"{room_id}: normalized center",
            0 <= geometry["center_x"] <= 1
            and 0 <= geometry["center_y"] <= 1,
        )

        check(
            f"{room_id}: valid geometry change",
            prediction[
                "mean_absolute_geometry_change"
            ] >= 0,
        )

        print(
            room_id,
            json.dumps(geometry),
        )

    check(
        "All predicted room IDs preserved",
        predicted_ids == mapped_rooms,
    )

    check(
        "Architectural-only spaces not predicted",
        not predicted_ids.intersection({
            "pooja_1",
            "garden_1",
            "parking_1",
        }),
    )

    check(
        "Solver integration not falsely claimed",
        not response["solver_integrated"],
    )

    # ========================================================
    # 5. JSON EXPORT
    # ========================================================

    print("\n===== PREDICTION EXPORT =====")

    output = export_housetune_predictions(
        response,
        OUTPUT_PATH,
    )

    check(
        "Prediction JSON created",
        Path(output).is_file(),
    )

    with Path(output).open(
        "r",
        encoding="utf-8",
    ) as file:

        exported = json.load(file)

    check(
        "Exported predictions preserved",
        exported["predictions"]
        == response["predictions"],
    )

    check(
        "Tensor fields excluded from JSON",
        "final_geometry" not in exported,
    )

    print("\n===== INFERENCE SUMMARY =====")

    print(json.dumps({
        "device": metadata["device"],
        "model_parameters": metadata[
            "model_parameters"
        ],
        "active_room_count": response[
            "active_room_count"
        ],
        "load_time_seconds": metadata[
            "load_time_seconds"
        ],
        "inference_time_seconds": response[
            "inference_time_seconds"
        ],
        "average_geometry_change": (
            sum(
                prediction[
                    "mean_absolute_geometry_change"
                ]
                for prediction in response["predictions"]
            ) / len(response["predictions"])
        ),
        "output_path": output,
        "tests_passed": passed,
    }, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print("\nAll HouseTune inference tests passed!")


if __name__ == "__main__":

    main()