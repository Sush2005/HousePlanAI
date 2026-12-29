
from __future__ import annotations

import numpy as np

from utils.vectorize_v2 import RoomBox


ROOM_TYPES_V2 = [
    "LivingRoom",
    "MasterRoom",
    "Kitchen",
    "Bathroom",
    "CommonRoom",
    "Balcony",
    "DiningRoom",
    "Storage",
]


def room_type_to_onehot(
    room_type: str,
    room_types: list[str] = ROOM_TYPES_V2
) -> np.ndarray:

    if room_type not in room_types:
        raise ValueError(
            f"Unknown room type: {room_type}"
        )

    vec = np.zeros(
        len(room_types),
        dtype=np.float32
    )

    vec[
        room_types.index(room_type)
    ] = 1.0

    return vec


def rooms_to_tensor(
    rooms: list[RoomBox],
    room_types: list[str] = ROOM_TYPES_V2,
    max_rooms: int = 12
):

    """
    Each room vector:

    [
        center_x,
        center_y,
        width,
        height,
        cos(angle),
        sin(angle),
        room_type_onehot...
    ]

    With 8 room classes:

        6 geometry + 8 semantic = 14 dimensions
    """

    dim = 6 + len(room_types)

    out = np.zeros(
        (max_rooms, dim),
        dtype=np.float32
    )

    mask = np.zeros(
        (max_rooms,),
        dtype=np.float32
    )

    if len(rooms) > max_rooms:
        raise ValueError(
            f"House has {len(rooms)} rooms, "
            f"but max_rooms={max_rooms}"
        )

    for i, room in enumerate(rooms):

        out[i, 0] = room.center_x
        out[i, 1] = room.center_y
        out[i, 2] = room.width
        out[i, 3] = room.height

        out[i, 4] = np.cos(
            room.angle
        )

        out[i, 5] = np.sin(
            room.angle
        )

        out[i, 6:] = room_type_to_onehot(
            room.room_type,
            room_types
        )

        mask[i] = 1.0

    return out, mask


def tensor_to_rooms(
    vec: np.ndarray,
    mask: np.ndarray,
    room_types: list[str] = ROOM_TYPES_V2
):

    rooms = []

    for i in range(vec.shape[0]):

        if mask[i] < 0.5:
            continue

        cx, cy, w, h, cos_t, sin_t = (
            vec[i, :6]
        )

        type_idx = int(
            np.argmax(vec[i, 6:])
        )

        rooms.append(
            RoomBox(
                room_type=room_types[type_idx],

                center_x=float(
                    np.clip(cx, 0, 1)
                ),

                center_y=float(
                    np.clip(cy, 0, 1)
                ),

                width=float(
                    np.clip(w, 0.02, 1)
                ),

                height=float(
                    np.clip(h, 0.02, 1)
                ),

                angle=float(
                    np.arctan2(
                        sin_t,
                        cos_t
                    )
                ),
            )
        )

    return rooms


def synthesize_pseudo_layout_init(
    room_vec,
    room_mask,
    position_noise: float = 0.08,
    size_noise: float = 0.05
):

    """
    Create an imperfect Layout-Init during training.

    This simulates the rough initial layout that the
    Stage-1 LLM will provide during inference.
    """

    import torch

    noise = torch.zeros_like(
        room_vec
    )

    # position
    noise[..., 0:2] = (
        torch.randn_like(
            room_vec[..., 0:2]
        ) * position_noise
    )

    # size
    noise[..., 2:4] = (
        torch.randn_like(
            room_vec[..., 2:4]
        ) * size_noise
    )

    pseudo = room_vec + noise

    pseudo[..., 0:4] = (
        pseudo[..., 0:4]
        .clamp(0.0, 1.0)
    )

    return (
        pseudo *
        room_mask.unsqueeze(-1)
    )
