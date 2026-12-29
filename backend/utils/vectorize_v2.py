
from __future__ import annotations

import cv2
import numpy as np
from dataclasses import dataclass
from typing import List


@dataclass
class RoomBox:
    room_type: str

    # Normalized geometry [0,1]
    center_x: float
    center_y: float
    width: float
    height: float

    # Tell2Design layouts are axis-aligned
    angle: float = 0.0


# ---------------------------------------------------------
# VERIFIED TELL2DESIGN RGB PALETTE
# ---------------------------------------------------------

ROOM_COLORS = {

    (238, 232, 170): "LivingRoom",
    (255, 215,   0): "CommonRoom",
    (255, 165,   0): "MasterRoom",
    (240, 128, 128): "Kitchen",
    (173, 216, 230): "Bathroom",
    (107, 142,  35): "Balcony",
    (218, 112, 214): "DiningRoom",
    (221, 160, 221): "Storage",
}


def vectorize_floorplan(
    image_path: str,
    min_area: int = 20
) -> List[RoomBox]:

    """
    Convert one Tell2Design semantic PNG into
    room instances.

    Uses exact RGB semantic colors instead of
    k-means/approximate color matching.
    """

    image_bgr = cv2.imread(
        image_path,
        cv2.IMREAD_COLOR
    )

    if image_bgr is None:
        raise FileNotFoundError(image_path)

    image = cv2.cvtColor(
        image_bgr,
        cv2.COLOR_BGR2RGB
    )

    h, w = image.shape[:2]

    rooms: List[RoomBox] = []

    # -----------------------------------------------------
    # Extract each semantic room type independently
    # -----------------------------------------------------

    for rgb, room_type in ROOM_COLORS.items():

        target = np.array(
            rgb,
            dtype=np.uint8
        )

        mask = np.all(
            image == target,
            axis=2
        ).astype(np.uint8)

        # -------------------------------------------------
        # Separate multiple rooms of the same type
        # -------------------------------------------------

        num_labels, labels, stats, _ = (
            cv2.connectedComponentsWithStats(
                mask,
                connectivity=4
            )
        )

        for component_id in range(
            1,
            num_labels
        ):

            x = int(
                stats[
                    component_id,
                    cv2.CC_STAT_LEFT
                ]
            )

            y = int(
                stats[
                    component_id,
                    cv2.CC_STAT_TOP
                ]
            )

            bw = int(
                stats[
                    component_id,
                    cv2.CC_STAT_WIDTH
                ]
            )

            bh = int(
                stats[
                    component_id,
                    cv2.CC_STAT_HEIGHT
                ]
            )

            area = int(
                stats[
                    component_id,
                    cv2.CC_STAT_AREA
                ]
            )

            # Ignore tiny artifacts
            if area < min_area:
                continue

            center_x = (
                x + bw / 2.0
            ) / w

            center_y = (
                y + bh / 2.0
            ) / h

            width = bw / w
            height = bh / h

            rooms.append(
                RoomBox(
                    room_type=room_type,
                    center_x=float(center_x),
                    center_y=float(center_y),
                    width=float(width),
                    height=float(height),
                    angle=0.0,
                )
            )

    # Stable ordering helps reproducibility.
    rooms.sort(
        key=lambda r: (
            r.center_y,
            r.center_x,
            r.room_type
        )
    )

    return rooms
