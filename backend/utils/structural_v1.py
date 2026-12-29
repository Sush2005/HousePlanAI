
import cv2
import numpy as np


ROOM_COLORS = {
    (238, 232, 170): "LivingRoom",
    (255, 215, 0):   "CommonRoom",
    (255, 165, 0):   "MasterRoom",
    (240, 128, 128): "Kitchen",
    (173, 216, 230): "Bathroom",
    (107, 142, 35):  "Balcony",
    (218, 112, 214): "DiningRoom",
    (221, 160, 221): "Storage",
}


# ============================================================
# CONTOUR → COMPACT POLYGON
# ============================================================

def contour_to_polygon(
    contour,
    width,
    height,
    epsilon_ratio=0.005
):
    """
    Convert OpenCV contour into a simplified normalized polygon.

    Output coordinates are normalized to [0, 1].
    """

    perimeter = cv2.arcLength(
        contour,
        True
    )

    epsilon = (
        epsilon_ratio
        * perimeter
    )

    approx = cv2.approxPolyDP(
        contour,
        epsilon,
        True
    )

    points = (
        approx[:, 0, :]
        .astype(np.float32)
    )

    points[:, 0] /= float(width)
    points[:, 1] /= float(height)

    return points.tolist()


# ============================================================
# COMPONENT EXTRACTION
# ============================================================

def extract_room_components(
    rgb,
    min_area=20
):
    """
    Extract room components using the validated exact RGB palette.
    """

    H, W = rgb.shape[:2]

    rooms = []

    for color, room_type in ROOM_COLORS.items():

        color_array = np.array(
            color,
            dtype=np.uint8
        )

        mask = np.all(
            rgb == color_array,
            axis=2
        ).astype(np.uint8)


        num_labels, labels, stats, centroids = (
            cv2.connectedComponentsWithStats(
                mask,
                connectivity=4
            )
        )


        for label_id in range(
            1,
            num_labels
        ):

            area = int(
                stats[
                    label_id,
                    cv2.CC_STAT_AREA
                ]
            )

            if area < min_area:
                continue


            x = int(
                stats[
                    label_id,
                    cv2.CC_STAT_LEFT
                ]
            )

            y = int(
                stats[
                    label_id,
                    cv2.CC_STAT_TOP
                ]
            )

            w = int(
                stats[
                    label_id,
                    cv2.CC_STAT_WIDTH
                ]
            )

            h = int(
                stats[
                    label_id,
                    cv2.CC_STAT_HEIGHT
                ]
            )

            component_mask = (
                labels == label_id
            ).astype(np.uint8)


            contours, _ = cv2.findContours(
                component_mask,
                cv2.RETR_EXTERNAL,
                cv2.CHAIN_APPROX_SIMPLE
            )

            if len(contours) == 0:
                continue


            contour = max(
                contours,
                key=cv2.contourArea
            )

            polygon = contour_to_polygon(
                contour,
                W,
                H
            )


            cx, cy = centroids[
                label_id
            ]


            rooms.append({
                "room_type":
                    room_type,

                "color":
                    list(color),

                "area_pixels":
                    area,

                "centroid":
                    [
                        float(cx / W),
                        float(cy / H)
                    ],

                "bbox":
                    [
                        float(x / W),
                        float(y / H),
                        float(w / W),
                        float(h / H)
                    ],

                "polygon":
                    polygon,
            })


    # Stable ordering:
    # top-to-bottom, then left-to-right.
    rooms.sort(
        key=lambda r: (
            r["centroid"][1],
            r["centroid"][0]
        )
    )

    return rooms


# ============================================================
# ENTRANCE EXTRACTION
# ============================================================

def extract_entrance(
    rgb
):
    """
    Extract exact-red entrance pixels.
    """

    H, W = rgb.shape[:2]

    mask = np.all(
        rgb == np.array(
            [255, 0, 0],
            dtype=np.uint8
        ),
        axis=2
    ).astype(np.uint8)


    ys, xs = np.where(
        mask > 0
    )


    if len(xs) == 0:

        return {
            "present": False,
            "pixel_count": 0,
            "centroid": None,
            "bbox": None,
        }


    x_min = int(xs.min())
    x_max = int(xs.max())

    y_min = int(ys.min())
    y_max = int(ys.max())


    return {
        "present":
            True,

        "pixel_count":
            int(len(xs)),

        "centroid":
            [
                float(xs.mean() / W),
                float(ys.mean() / H)
            ],

        "bbox":
            [
                float(x_min / W),
                float(y_min / H),

                float(
                    (x_max - x_min + 1)
                    / W
                ),

                float(
                    (y_max - y_min + 1)
                    / H
                ),
            ],
    }


# ============================================================
# WALL SUMMARY
# ============================================================

def extract_wall_summary(
    rgb
):
    """
    Extract compact information about exact-black wall pixels.
    """

    H, W = rgb.shape[:2]

    mask = np.all(
        rgb == np.array(
            [0, 0, 0],
            dtype=np.uint8
        ),
        axis=2
    )


    ys, xs = np.where(
        mask
    )


    if len(xs) == 0:

        return {
            "present": False,
            "pixel_count": 0,
            "bbox": None,
        }


    return {
        "present":
            True,

        "pixel_count":
            int(len(xs)),

        "bbox":
            [
                float(xs.min() / W),
                float(ys.min() / H),

                float(
                    (
                        xs.max()
                        - xs.min()
                        + 1
                    ) / W
                ),

                float(
                    (
                        ys.max()
                        - ys.min()
                        + 1
                    ) / H
                ),
            ],
    }


# ============================================================
# MAIN STRUCTURAL EXTRACTOR
# ============================================================

def extract_structural_floorplan(
    image_path,
    image_id=None,
    min_room_area=20
):
    """
    Extract compact structural information from one
    Tell2Design floorplan PNG.
    """

    bgr = cv2.imread(
        image_path,
        cv2.IMREAD_COLOR
    )

    if bgr is None:
        raise ValueError(
            f"Could not read image: {image_path}"
        )


    rgb = cv2.cvtColor(
        bgr,
        cv2.COLOR_BGR2RGB
    )


    H, W = rgb.shape[:2]


    rooms = extract_room_components(
        rgb,
        min_area=min_room_area
    )


    entrance = extract_entrance(
        rgb
    )


    wall = extract_wall_summary(
        rgb
    )


    return {
        "version":
            "structural_v1",

        "image_id":
            str(image_id)
            if image_id is not None
            else None,

        "image_size":
            [int(H), int(W)],

        "num_rooms":
            len(rooms),

        "rooms":
            rooms,

        "entrance":
            entrance,

        "wall":
            wall,
    }


# ============================================================
# FULL ROOM MASKS
# ============================================================

def extract_room_masks(
    rgb,
    min_area=20
):
    """
    Extract individual connected-component masks for every room.

    Used temporarily for structural relationship analysis.
    Masks are NOT intended to be stored directly in structural_v1.pt.
    """

    room_masks = []

    for color, room_type in ROOM_COLORS.items():

        color_array = np.array(
            color,
            dtype=np.uint8
        )

        mask = np.all(
            rgb == color_array,
            axis=2
        ).astype(np.uint8)

        num_labels, labels, stats, _ = (
            cv2.connectedComponentsWithStats(
                mask,
                connectivity=4
            )
        )

        for label_id in range(
            1,
            num_labels
        ):

            area = int(
                stats[
                    label_id,
                    cv2.CC_STAT_AREA
                ]
            )

            if area < min_area:
                continue

            component = (
                labels == label_id
            ).astype(np.uint8)

            ys, xs = np.where(
                component > 0
            )

            room_masks.append({
                "room_type":
                    room_type,

                "mask":
                    component,

                "centroid":
                    [
                        float(xs.mean()),
                        float(ys.mean())
                    ],
            })


    # Same spatial ordering used by our structural extractor.
    room_masks.sort(
        key=lambda r: (
            r["centroid"][1],
            r["centroid"][0]
        )
    )

    return room_masks


# ============================================================
# HOUSE / FLOORPLAN OUTER BOUNDARY
# ============================================================

def extract_house_boundary(
    rgb,
    epsilon_ratio=0.003
):
    """
    Extract the external footprint contour.

    The occupied structure is defined from all non-background
    pixels belonging to known room, wall or entrance colors.

    Returns normalized polygon coordinates.
    """

    H, W = rgb.shape[:2]

    occupied = np.zeros(
        (H, W),
        dtype=np.uint8
    )


    # Rooms
    for color in ROOM_COLORS.keys():

        occupied |= np.all(
            rgb == np.array(
                color,
                dtype=np.uint8
            ),
            axis=2
        ).astype(np.uint8)


    # Black walls
    occupied |= np.all(
        rgb == np.array(
            [0, 0, 0],
            dtype=np.uint8
        ),
        axis=2
    ).astype(np.uint8)


    # Red entrance
    occupied |= np.all(
        rgb == np.array(
            [255, 0, 0],
            dtype=np.uint8
        ),
        axis=2
    ).astype(np.uint8)


    contours, _ = cv2.findContours(
        occupied,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE
    )


    if len(contours) == 0:
        return None


    contour = max(
        contours,
        key=cv2.contourArea
    )


    perimeter = cv2.arcLength(
        contour,
        True
    )

    approx = cv2.approxPolyDP(
        contour,
        epsilon_ratio * perimeter,
        True
    )


    points = (
        approx[:, 0, :]
        .astype(np.float32)
    )

    points[:, 0] /= float(W)
    points[:, 1] /= float(H)


    return points.tolist()


# ============================================================
# ADJACENCY CANDIDATES
# ============================================================

def adjacency_from_dilation(
    rgb,
    dilation_pixels=2,
    min_area=20
):
    """
    Generate room-adjacency candidates.

    Two rooms are considered candidates when their expanded
    masks reach each other across a small wall gap.

    This is diagnostic for now; dilation distance will be
    validated before becoming a final rule.
    """

    rooms = extract_room_masks(
        rgb,
        min_area=min_area
    )

    n = len(rooms)

    adjacency = np.zeros(
        (n, n),
        dtype=np.uint8
    )


    kernel_size = (
        2 * dilation_pixels + 1
    )

    kernel = np.ones(
        (
            kernel_size,
            kernel_size
        ),
        dtype=np.uint8
    )


    dilated = []

    for room in rooms:

        expanded = cv2.dilate(
            room["mask"],
            kernel,
            iterations=1
        )

        dilated.append(
            expanded
        )


    for i in range(n):

        for j in range(
            i + 1,
            n
        ):

            # Expanded room i reaches actual room j
            reach_ij = np.any(
                (dilated[i] > 0)
                &
                (rooms[j]["mask"] > 0)
            )

            # Expanded room j reaches actual room i
            reach_ji = np.any(
                (dilated[j] > 0)
                &
                (rooms[i]["mask"] > 0)
            )

            if reach_ij or reach_ji:

                adjacency[i, j] = 1
                adjacency[j, i] = 1


    room_info = [
        {
            "index": i,
            "room_type":
                room["room_type"],
            "centroid":
                room["centroid"],
        }
        for i, room in enumerate(
            rooms
        )
    ]


    return {
        "rooms":
            room_info,

        "adjacency_matrix":
            adjacency,
    }


# ============================================================
# FINAL STRUCTURAL V1 SPATIAL ADJACENCY
# ============================================================

def _room_boundary_mask(mask):
    """
    Return a one-pixel internal boundary of a binary room mask.
    """

    mask = mask.astype(np.uint8)

    kernel = np.ones(
        (3, 3),
        dtype=np.uint8
    )

    eroded = cv2.erode(
        mask,
        kernel,
        iterations=1
    )

    return mask - eroded


def _pair_contact_metrics(
    mask_a,
    mask_b,
    max_distance=6.0
):
    """
    Measure minimum room-to-room distance and approximate
    shared-wall contact length.
    """

    boundary_a = _room_boundary_mask(
        mask_a
    )

    boundary_b = _room_boundary_mask(
        mask_b
    )


    inverse_b = np.where(
        mask_b > 0,
        0,
        1
    ).astype(np.uint8)

    inverse_a = np.where(
        mask_a > 0,
        0,
        1
    ).astype(np.uint8)


    distance_to_b = cv2.distanceTransform(
        inverse_b,
        cv2.DIST_L2,
        cv2.DIST_MASK_PRECISE
    )

    distance_to_a = cv2.distanceTransform(
        inverse_a,
        cv2.DIST_L2,
        cv2.DIST_MASK_PRECISE
    )


    distances_a = distance_to_b[
        boundary_a > 0
    ]

    distances_b = distance_to_a[
        boundary_b > 0
    ]


    min_distance = min(
        float(distances_a.min()),
        float(distances_b.min())
    )


    close_a = int(
        (
            distances_a
            <= max_distance
        ).sum()
    )

    close_b = int(
        (
            distances_b
            <= max_distance
        ).sum()
    )


    contact_pixels = min(
        close_a,
        close_b
    )


    return {
        "min_distance":
            min_distance,

        "contact_pixels":
            contact_pixels,
    }


def extract_spatial_adjacency(
    rgb,
    min_area=20,
    max_distance=6.0,
    min_contact_pixels=10
):
    """
    Extract spatial room adjacency.

    A pair is considered spatially adjacent when:

        minimum distance <= 6 pixels
        AND
        approximate shared-wall contact >= 10 pixels

    These thresholds were calibrated on Tell2Design:
      - visual inspection of five representative houses
      - 100-house structural audit

    This represents spatial/shared-wall adjacency.
    It does NOT imply that a doorway connects the rooms.
    """

    rooms = extract_room_masks(
        rgb,
        min_area=min_area
    )

    n = len(rooms)

    matrix = np.zeros(
        (n, n),
        dtype=np.uint8
    )

    edges = []


    for i in range(n):

        for j in range(
            i + 1,
            n
        ):

            metrics = _pair_contact_metrics(
                rooms[i]["mask"],
                rooms[j]["mask"],
                max_distance=max_distance
            )


            is_adjacent = (
                metrics["min_distance"]
                <= max_distance
                and
                metrics["contact_pixels"]
                >= min_contact_pixels
            )


            if is_adjacent:

                matrix[i, j] = 1
                matrix[j, i] = 1

                edges.append({
                    "room_i":
                        i,

                    "room_j":
                        j,

                    "room_i_type":
                        rooms[i][
                            "room_type"
                        ],

                    "room_j_type":
                        rooms[j][
                            "room_type"
                        ],

                    "min_distance_pixels":
                        float(
                            metrics[
                                "min_distance"
                            ]
                        ),

                    "contact_pixels":
                        int(
                            metrics[
                                "contact_pixels"
                            ]
                        ),
                })


    return {
        "num_rooms":
            n,

        "adjacency_matrix":
            matrix.tolist(),

        "edges":
            edges,

        "parameters": {
            "max_distance_pixels":
                float(max_distance),

            "min_contact_pixels":
                int(
                    min_contact_pixels
                ),
        },
    }
