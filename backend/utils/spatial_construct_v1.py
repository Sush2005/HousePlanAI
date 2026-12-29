
import numpy as np
import torch


def construct_room_regions(
    layout,
    room_mask,
    resolution=256,
):
    """
    Convert overlapping V2.1 room proposals into
    mutually-exclusive raster room regions.

    Uses ONLY generated layout geometry.

    No GT.
    No Structural V1.
    No reference polygons.

    Returns
    -------
    ownership : [H,W] int array
        -1 = unassigned/background
         0..R-1 = room index
    """

    if layout.ndim == 3:
        layout = layout[0]

    if room_mask.ndim == 2:
        room_mask = room_mask[0]

    layout = layout.detach().cpu()
    room_mask = room_mask.detach().cpu().bool()

    valid_indices = torch.where(
        room_mask
    )[0].tolist()

    H = W = int(resolution)

    # Pixel-center coordinates in normalized space.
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

    # -1 means no room owns the pixel.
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


        # --------------------------------------------
        # Pixels covered by this room proposal
        # --------------------------------------------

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


        # --------------------------------------------
        # Normalized center distance
        #
        # Dividing by room width/height prevents
        # large rooms from automatically dominating.
        # --------------------------------------------

        dx = (
            (X - cx)
            /
            (w / 2)
        )

        dy = (
            (Y - cy)
            /
            (h / 2)
        )

        score = (
            dx * dx
            +
            dy * dy
        )


        # --------------------------------------------
        # Room owns pixel if:
        # 1. pixel lies inside its proposal
        # 2. it is a better match than previous owner
        # --------------------------------------------

        take = (
            inside
            &
            (score < best_score)
        )

        ownership[take] = idx

        best_score[take] = score[take]


    return ownership
