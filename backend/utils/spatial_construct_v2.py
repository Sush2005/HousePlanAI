
import numpy as np
import torch


def construct_room_regions_rectilinear(
    layout,
    room_mask,
    resolution=256,
):
    """
    Convert V2.1 room proposals into mutually-exclusive
    rectilinear raster regions.

    Uses only generated layout geometry.

    No ground truth.
    No Structural V1.
    No reference polygons.

    Ownership rule:
        Among room proposals covering a pixel,
        choose the room with the smallest normalized
        Manhattan distance from its predicted center.

    Returns
    -------
    ownership : [H, W] integer array

        -1 = background
        >=0 = room index
    """

    if layout.ndim == 3:
        layout = layout[0]

    if room_mask.ndim == 2:
        room_mask = room_mask[0]

    layout = (
        layout
        .detach()
        .cpu()
    )

    room_mask = (
        room_mask
        .detach()
        .cpu()
        .bool()
    )

    valid_indices = torch.where(
        room_mask
    )[0].tolist()

    H = W = int(resolution)

    xs = (
        np.arange(W, dtype=np.float32)
        + 0.5
    ) / W

    ys = (
        np.arange(H, dtype=np.float32)
        + 0.5
    ) / H

    X, Y = np.meshgrid(
        xs,
        ys
    )

    ownership = np.full(
        (H, W),
        -1,
        dtype=np.int16
    )

    best_score = np.full(
        (H, W),
        np.inf,
        dtype=np.float32
    )


    for idx in valid_indices:

        cx = float(layout[idx, 0])
        cy = float(layout[idx, 1])

        w = max(
            float(layout[idx, 2]),
            1e-6
        )

        h = max(
            float(layout[idx, 3]),
            1e-6
        )


        # ====================================================
        # ROOM PROPOSAL
        # ====================================================

        x1 = cx - w / 2
        x2 = cx + w / 2

        y1 = cy - h / 2
        y2 = cy + h / 2

        inside = (
            (X >= x1)
            &
            (X <= x2)
            &
            (Y >= y1)
            &
            (Y <= y2)
        )


        # ====================================================
        # RECTILINEAR OWNERSHIP SCORE
        #
        # L1 / Manhattan distance instead of Euclidean.
        # ====================================================

        dx = np.abs(
            (X - cx)
            /
            (w / 2)
        )

        dy = np.abs(
            (Y - cy)
            /
            (h / 2)
        )

        score = dx + dy


        take = (
            inside
            &
            (score < best_score)
        )

        ownership[take] = idx

        best_score[take] = score[take]


    return ownership
