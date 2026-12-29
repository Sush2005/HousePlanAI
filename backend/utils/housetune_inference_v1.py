"""
HousePlan AI - HouseTune Inference V1

Reusable inference module for the trained
HouseTune V2.1 diffusion model.
"""

import json
import time

from pathlib import Path
from copy import deepcopy

import torch

from models.diffusion_v21 import GeometryRoomDiffusion
from models.text_encoder import TextEncoder

from utils.architectural_spec_v2 import (
    prepare_houseplan_inputs_v2,
)

from utils.automatic_layout_init_v1 import (
    generate_layout_init,
)

from utils.final_geometry_pipeline import (
    generate_final_geometry,
)


# ============================================================
# 1. CONFIGURATION
# ============================================================

INFERENCE_VERSION = "1.0"

BACKEND_DIRECTORY = Path(__file__).resolve().parents[1]

CHECKPOINT_PATH = (
    BACKEND_DIRECTORY / "models" / "epoch_20.pt"
)

PRIORS_PATH = (
    BACKEND_DIRECTORY
    / "configs"
    / "room_geometry_priors.json"
)

MODEL_ROOM_TYPES = [
    "LivingRoom",
    "MasterRoom",
    "Kitchen",
    "Bathroom",
    "CommonRoom",
    "Balcony",
    "DiningRoom",
    "Storage",
]

MAX_ROOMS = 12
VECTOR_DIM = 14

DEFAULT_INFERENCE_T = 25

DEFAULT_MIN_ROOM_SIZE = 0.02

DEFAULT_CONNECTIVITY_THRESHOLD = 0.02


# ============================================================
# 2. DEVICE SELECTION
# ============================================================

def get_inference_device():

    return torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )


# ============================================================
# 3. LOAD GEOMETRY PRIORS
# ============================================================

def load_inference_priors():

    if not PRIORS_PATH.is_file():

        raise FileNotFoundError(
            f"Geometry priors not found: {PRIORS_PATH}"
        )

    with PRIORS_PATH.open(
        "r",
        encoding="utf-8",
    ) as file:

        return json.load(file)


# ============================================================
# 4. PREPARE MODEL INPUTS
# ============================================================

def prepare_housetune_inputs(raw_spec):

    prepared = prepare_houseplan_inputs_v2(
        raw_spec
    )

    model_spec = prepared["model_spec"]

    priors = load_inference_priors()

    init_result = generate_layout_init(
        deepcopy(model_spec),
        priors,
    )

    layout_init = init_result["layout_init"]

    room_mask = init_result["room_mask"]

    slot_to_room = init_result["slot_to_room"]

    validate_housetune_tensors(
        layout_init,
        room_mask,
        slot_to_room,
        model_spec,
    )

    return {
        "layout_init": layout_init,
        "room_mask": room_mask,
        "slot_to_room": slot_to_room,
        "model_spec": model_spec,
        "complete_spec": prepared["complete_spec"],
        "active_room_count": int(
            room_mask.sum().item()
        ),
        "warnings": init_result.get(
            "validation_warnings",
            [],
        ),
    }


# ============================================================
# 5. VALIDATE MODEL TENSORS
# ============================================================

def validate_housetune_tensors(
    layout,
    room_mask,
    slot_to_room,
    model_spec,
):

    if tuple(layout.shape) != (
        1,
        MAX_ROOMS,
        VECTOR_DIM,
    ):

        raise ValueError(
            f"Invalid layout shape: {layout.shape}"
        )

    if tuple(room_mask.shape) != (
        1,
        MAX_ROOMS,
    ):

        raise ValueError(
            f"Invalid mask shape: {room_mask.shape}"
        )

    if not torch.isfinite(layout).all():

        raise ValueError(
            "Layout contains non-finite values."
        )

    if not torch.all(
        (room_mask == 0) | (room_mask == 1)
    ):

        raise ValueError(
            "Room mask must contain only 0 or 1."
        )

    expected_rooms = {
        room["id"]: room["type"]
        for room in model_spec["rooms"]
    }

    actual_rooms = {}

    active_slots = set()

    for slot in range(MAX_ROOMS):

        if room_mask[0, slot].item() == 0:

            continue

        active_slots.add(slot)

        room = slot_to_room.get(slot)

        if room is None:

            raise ValueError(
                f"Missing room mapping for slot {slot}"
            )

        room_id = room["id"]
        room_type = room["type"]

        if room_id in actual_rooms:

            raise ValueError(
                f"Duplicate room ID: {room_id}"
            )

        if room_type not in MODEL_ROOM_TYPES:

            raise ValueError(
                f"Unsupported model room: {room_type}"
            )

        if room_type == "Balcony":

            raise ValueError(
                "Balcony is excluded from current inference."
            )

        actual_rooms[room_id] = room_type

        geometry = layout[0, slot, :4]

        if geometry[2].item() <= 0:

            raise ValueError(
                f"Invalid width: {room_id}"
            )

        if geometry[3].item() <= 0:

            raise ValueError(
                f"Invalid length: {room_id}"
            )

        if not torch.all(
            (geometry >= 0) & (geometry <= 1)
        ):

            raise ValueError(
                f"Invalid normalized geometry: {room_id}"
            )

        expected_class = torch.zeros(
            len(MODEL_ROOM_TYPES),
            device=layout.device,
            dtype=layout.dtype,
        )

        expected_class[
            MODEL_ROOM_TYPES.index(room_type)
        ] = 1

        actual_class = layout[0, slot, 6:14]

        if not torch.allclose(
            actual_class,
            expected_class,
            atol=1e-5,
        ):

            raise ValueError(
                f"Room class mismatch: {room_id}"
            )

    if set(slot_to_room) != active_slots:

        raise ValueError(
            "Room mapping and active slots differ."
        )

    if actual_rooms != expected_rooms:

        raise ValueError(
            "Model room identities do not match specification."
        )

    return True


# ============================================================
# 6. REUSABLE MODEL ENGINE
# ============================================================

class HouseTuneInferenceEngine:

    def __init__(self, device=None):

        self.device = (
            torch.device(device)
            if device is not None
            else get_inference_device()
        )

        self.text_encoder = None

        self.model = None

        self.metadata = {}

        self.loaded = False

    def load(self):

        if self.loaded:

            return self.metadata

        start_time = time.perf_counter()

        if not CHECKPOINT_PATH.is_file():

            raise FileNotFoundError(
                f"Checkpoint not found: {CHECKPOINT_PATH}"
            )

        print("Loading T5-base...")

        self.text_encoder = TextEncoder(
            model_name="t5-base",
            max_text_tokens=256,
            freeze=True,
        ).to(self.device)

        self.text_encoder.eval()

        print("Loading HouseTune V2.1...")

        # Load only your trusted local training checkpoint.

        checkpoint = torch.load(
            CHECKPOINT_PATH,
            map_location="cpu",
            weights_only=False,
        )

        config = checkpoint["config"]

        self.model = GeometryRoomDiffusion(
            cfg=config,
            text_dim=self.text_encoder.hidden_dim,
        ).to(self.device)

        self.model.load_state_dict(
            checkpoint["model"],
            strict=True,
        )

        self.model.eval()

        self.metadata = {
            "version": INFERENCE_VERSION,
            "device": str(self.device),
            "checkpoint": str(CHECKPOINT_PATH),
            "checkpoint_version": str(
                checkpoint.get("version", "unknown")
            ),
            "epoch": str(
                checkpoint.get("epoch", "unknown")
            ),
            "model_parameters": sum(
                parameter.numel()
                for parameter in self.model.parameters()
            ),
            "text_hidden_dim": (
                self.text_encoder.hidden_dim
            ),
            "load_time_seconds": (
                time.perf_counter() - start_time
            ),
        }

        del checkpoint

        self.loaded = True

        return self.metadata

    # ========================================================
    # 7. EXECUTE MODEL INFERENCE
    # ========================================================

    def predict(self, user_prompt, raw_spec):

        if (
            not isinstance(user_prompt, str)
            or not user_prompt.strip()
        ):

            raise ValueError(
                "A non-empty user prompt is required."
            )

        prepared = prepare_housetune_inputs(
            raw_spec
        )

        self.load()

        start_time = time.perf_counter()

        layout_init = prepared[
            "layout_init"
        ].to(self.device)

        room_mask = prepared[
            "room_mask"
        ].to(self.device)

        initial_geometry = (
            layout_init.detach().cpu().clone()
        )

        with torch.no_grad():

            text_emb, text_mask = self.text_encoder(
                [user_prompt],
                self.device,
            )

            geometry_result = generate_final_geometry(
                model=self.model,
                layout_init=layout_init,
                text_emb=text_emb,
                text_mask=text_mask,
                room_mask=room_mask,
                inference_t=DEFAULT_INFERENCE_T,
                min_room_size=DEFAULT_MIN_ROOM_SIZE,
                connectivity_threshold=(
                    DEFAULT_CONNECTIVITY_THRESHOLD
                ),
            )

        final_geometry = (
            geometry_result["final_geometry"]
            .detach()
            .cpu()
        )

        cpu_mask = room_mask.detach().cpu()

        validate_housetune_tensors(
            final_geometry,
            cpu_mask,
            prepared["slot_to_room"],
            prepared["model_spec"],
        )

        predictions = extract_room_predictions(
            initial_geometry,
            final_geometry,
            cpu_mask,
            prepared["slot_to_room"],
        )

        return {
            "success": True,
            "version": INFERENCE_VERSION,
            "model_metadata": deepcopy(self.metadata),
            "active_room_count": prepared[
                "active_room_count"
            ],
            "predictions": predictions,
            "layout_init": initial_geometry,
            "final_geometry": final_geometry,
            "room_mask": cpu_mask,
            "slot_to_room": prepared["slot_to_room"],
            "complete_spec": prepared["complete_spec"],
            "warnings": prepared["warnings"],
            "inference_time_seconds": (
                time.perf_counter() - start_time
            ),
            "solver_integrated": False,
            "architectural_geometry_verified": False,
        }


# ============================================================
# 8. EXTRACT ROOM PREDICTIONS
# ============================================================

def extract_room_predictions(
    initial_geometry,
    final_geometry,
    room_mask,
    slot_to_room,
):

    predictions = []

    for slot in range(MAX_ROOMS):

        if room_mask[0, slot].item() == 0:

            continue

        room = slot_to_room[slot]

        initial = (
            initial_geometry[0, slot, :4].tolist()
        )

        predicted = (
            final_geometry[0, slot, :4].tolist()
        )

        cx, cy, width, length = predicted

        predictions.append({
            "slot": slot,
            "room_id": room["id"],
            "room_type": room["type"],
            "initial_geometry": {
                "center_x": initial[0],
                "center_y": initial[1],
                "width": initial[2],
                "length": initial[3],
            },
            "predicted_geometry": {
                "center_x": cx,
                "center_y": cy,
                "width": width,
                "length": length,
            },
            "mean_absolute_geometry_change": (
                sum(
                    abs(before - after)
                    for before, after in zip(
                        initial,
                        predicted,
                    )
                ) / 4
            ),
            "unit": "normalized",
        })

    return predictions


# ============================================================
# 9. JSON EXPORT
# ============================================================

def export_housetune_predictions(
    response,
    output_path,
):

    if response.get("success") is not True:

        raise ValueError(
            "Cannot export unsuccessful inference."
        )

    excluded_fields = {
        "layout_init",
        "final_geometry",
        "room_mask",
    }

    serializable = {
        key: value
        for key, value in response.items()
        if key not in excluded_fields
    }

    path = Path(output_path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        json.dumps(
            serializable,
            indent=4,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    return str(path)
# ============================================================
# 3B. V2 TO V1 SPECIFICATION ADAPTER
# ============================================================

def convert_model_spec_to_legacy_format(model_spec):

    legacy_spec = deepcopy(model_spec)

    supported_relationships = {
        "central",
        "near",
        "connected",
        "access",
    }

    legacy_relationships = []

    for relationship in model_spec.get(
        "relationships", []
    ):

        relation_type = relationship["type"]

        if relation_type not in supported_relationships:

            raise ValueError(
                f"Unsupported legacy relationship: "
                f"{relation_type}"
            )

        converted = {
            "room_a": relationship["source"],
            "relation": relation_type,
            "room_b": (
                None
                if relation_type == "central"
                else relationship["target"]
            ),
        }

        legacy_relationships.append(converted)

    legacy_spec["relationships"] = (
        legacy_relationships
    )

    return legacy_spec
# ============================================================
# 4. PREPARE MODEL INPUTS
# ============================================================

def prepare_housetune_inputs(raw_spec):

    prepared = prepare_houseplan_inputs_v2(
        raw_spec
    )

    model_spec = prepared["model_spec"]

    # Convert V2 relationship format into V1 format.

    legacy_model_spec = (
        convert_model_spec_to_legacy_format(
            model_spec
        )
    )

    priors = load_inference_priors()

    init_result = generate_layout_init(
        legacy_model_spec,
        priors,
    )

    layout_init = init_result["layout_init"]

    room_mask = init_result["room_mask"]

    slot_to_room = init_result["slot_to_room"]

    validate_housetune_tensors(
        layout_init,
        room_mask,
        slot_to_room,
        model_spec,
    )

    return {
        "layout_init": layout_init,
        "room_mask": room_mask,
        "slot_to_room": slot_to_room,
        "model_spec": model_spec,
        "legacy_model_spec": legacy_model_spec,
        "complete_spec": prepared["complete_spec"],
        "active_room_count": int(
            room_mask.sum().item()
        ),
        "warnings": init_result.get(
            "validation_warnings",
            [],
        ),
    }