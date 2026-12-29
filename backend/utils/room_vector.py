"""Shared helpers for converting between RoomBox objects and the fixed-length
numeric vectors the diffusion model actually trains on. Kept in one place so
dataset.py, layout_llm.py output, and inference.py all agree on the encoding.
"""
from __future__ import annotations

import numpy as np

from utils.vectorize import RoomBox


def room_type_to_onehot(room_type: str, room_types: list[str]) -> np.ndarray:
    vec = np.zeros(len(room_types), dtype=np.float32)
    idx = room_types.index(room_type) if room_type in room_types else room_types.index("Unknown")
    vec[idx] = 1.0
    return vec


def rooms_to_tensor(rooms: list[RoomBox], room_types: list[str], max_rooms: int) -> tuple[np.ndarray, np.ndarray]:
    """Returns (room_vectors [max_rooms, 6+len(room_types)], mask [max_rooms])."""
    dim = 6 + len(room_types)
    out = np.zeros((max_rooms, dim), dtype=np.float32)
    mask = np.zeros((max_rooms,), dtype=np.float32)
    for i, r in enumerate(rooms[:max_rooms]):
        out[i, 0] = r.center_x
        out[i, 1] = r.center_y
        out[i, 2] = r.width
        out[i, 3] = r.height
        out[i, 4] = np.cos(r.angle)
        out[i, 5] = np.sin(r.angle)
        out[i, 6:] = room_type_to_onehot(r.room_type, room_types)
        mask[i] = 1.0
    return out, mask


def synthesize_pseudo_layout_init(room_vec, room_mask, position_noise: float = 0.08,
                                   size_noise: float = 0.05):
    """Training-time stand-in for the Stage-1 LLM output.

    Calling the LLM API for every training example would be slow and costly, so
    during training we perturb the *ground-truth* room vectors to approximate
    what an imperfect LLM guess would look like (roughly right rooms/positions,
    imprecise sizes and centers). Stage 2 then learns to correct exactly that
    kind of error, which is what it needs to do at inference time against real
    LLM output. Import torch lazily so this module still works from numpy-only
    contexts (e.g. prepare_data.py).

    Accepts and returns torch.Tensor, matching how it's called from train.py.
    """
    import torch
    noise = torch.zeros_like(room_vec)
    noise[..., 0:2] = torch.randn_like(room_vec[..., 0:2]) * position_noise   # center x, y
    noise[..., 2:4] = torch.randn_like(room_vec[..., 2:4]) * size_noise        # width, height
    pseudo = room_vec + noise
    pseudo[..., 0:4] = pseudo[..., 0:4].clamp(0.0, 1.0)
    return pseudo * room_mask.unsqueeze(-1)


def tensor_to_rooms(vec: np.ndarray, mask: np.ndarray, room_types: list[str]) -> list[RoomBox]:
    rooms = []
    for i in range(vec.shape[0]):
        if mask[i] < 0.5:
            continue
        cx, cy, w, h, cos_t, sin_t = vec[i, :6]
        type_idx = int(np.argmax(vec[i, 6:]))
        rooms.append(RoomBox(
            room_type=room_types[type_idx],
            center_x=float(np.clip(cx, 0, 1)),
            center_y=float(np.clip(cy, 0, 1)),
            width=float(np.clip(w, 0.02, 1)),
            height=float(np.clip(h, 0.02, 1)),
            angle=float(np.arctan2(sin_t, cos_t)),
        ))
    return rooms
