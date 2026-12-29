
import torch


# ============================================================
# BASIC RECTANGLE HELPERS
# ============================================================

def boxes_from_geometry(geometry):
    """
    Convert [cx, cy, w, h] to [x1, y1, x2, y2].

    geometry:
        Tensor [..., 4]

    returns:
        Tensor [..., 4]
    """

    cx = geometry[..., 0]
    cy = geometry[..., 1]
    w = geometry[..., 2]
    h = geometry[..., 3]

    x1 = cx - w / 2
    y1 = cy - h / 2
    x2 = cx + w / 2
    y2 = cy + h / 2

    return torch.stack(
        [x1, y1, x2, y2],
        dim=-1
    )


# ============================================================
# BOUNDARY CHECK
# ============================================================

def check_boundary(
    geometry,
    room_mask
):
    """
    Check whether each valid room is completely inside
    normalized [0, 1] x [0, 1] floor-plan coordinates.

    Returns:
        violation_mask: [B, R]
    """

    boxes = boxes_from_geometry(
        geometry
    )

    x1 = boxes[..., 0]
    y1 = boxes[..., 1]
    x2 = boxes[..., 2]
    y2 = boxes[..., 3]

    violation = (
        (x1 < 0.0)
        | (y1 < 0.0)
        | (x2 > 1.0)
        | (y2 > 1.0)
    )

    violation = (
        violation
        & room_mask.bool()
    )

    return violation


# ============================================================
# MINIMUM SIZE CHECK
# ============================================================

def check_minimum_size(
    geometry,
    room_mask,
    min_width=0.02,
    min_height=0.02
):
    """
    Detect rooms smaller than allowed minimum dimensions.

    Returns:
        violation_mask: [B, R]
    """

    width = geometry[..., 2]
    height = geometry[..., 3]

    violation = (
        (width < min_width)
        | (height < min_height)
    )

    violation = (
        violation
        & room_mask.bool()
    )

    return violation


# ============================================================
# PAIRWISE OVERLAP
# ============================================================

def pairwise_overlap_area(
    geometry
):
    """
    Compute pairwise intersection area.

    geometry:
        [B, R, 4]

    returns:
        overlap:
        [B, R, R]
    """

    boxes = boxes_from_geometry(
        geometry
    )

    x1 = boxes[..., 0]
    y1 = boxes[..., 1]
    x2 = boxes[..., 2]
    y2 = boxes[..., 3]

    left = torch.maximum(
        x1.unsqueeze(2),
        x1.unsqueeze(1)
    )

    top = torch.maximum(
        y1.unsqueeze(2),
        y1.unsqueeze(1)
    )

    right = torch.minimum(
        x2.unsqueeze(2),
        x2.unsqueeze(1)
    )

    bottom = torch.minimum(
        y2.unsqueeze(2),
        y2.unsqueeze(1)
    )

    overlap_w = (
        right - left
    ).clamp(min=0)

    overlap_h = (
        bottom - top
    ).clamp(min=0)

    overlap = (
        overlap_w
        * overlap_h
    )

    return overlap


def check_overlap(
    geometry,
    room_mask,
    min_overlap_area=1e-6
):
    """
    Detect meaningful overlap between different valid rooms.

    Returns:
        pair_violation: [B, R, R]
        overlap_area:   [B, R, R]
    """

    overlap = pairwise_overlap_area(
        geometry
    )

    valid_pairs = (
        room_mask.bool().unsqueeze(2)
        &
        room_mask.bool().unsqueeze(1)
    )

    num_rooms = geometry.shape[1]

    diagonal = torch.eye(
        num_rooms,
        dtype=torch.bool,
        device=geometry.device
    ).unsqueeze(0)

    valid_pairs = (
        valid_pairs
        & (~diagonal)
    )

    pair_violation = (
        (overlap > min_overlap_area)
        & valid_pairs
    )

    return (
        pair_violation,
        overlap
    )


# ============================================================
# ROOM AREA
# ============================================================

def room_area(
    geometry,
    room_mask
):
    """
    Calculate area of each valid rectangular room.
    """

    area = (
        geometry[..., 2]
        * geometry[..., 3]
    )

    return (
        area
        * room_mask.float()
    )


# ============================================================
# COMPLETE BATCH DIAGNOSTIC
# ============================================================

def diagnose_layout_batch(
    room_vectors,
    room_mask,
    min_width=0.02,
    min_height=0.02,
    min_overlap_area=1e-6
):
    """
    Run basic geometric constraint diagnostics.

    room_vectors:
        [B, R, 14]

    room_mask:
        [B, R]

    Returns dictionary containing raw violation tensors.
    """

    geometry = room_vectors[..., :4]

    boundary = check_boundary(
        geometry,
        room_mask
    )

    minimum_size = check_minimum_size(
        geometry,
        room_mask,
        min_width=min_width,
        min_height=min_height
    )

    overlap_pairs, overlap_area = (
        check_overlap(
            geometry,
            room_mask,
            min_overlap_area=min_overlap_area
        )
    )

    areas = room_area(
        geometry,
        room_mask
    )

    return {
        "boundary_violation":
            boundary,

        "minimum_size_violation":
            minimum_size,

        "overlap_pair_violation":
            overlap_pairs,

        "overlap_area":
            overlap_area,

        "room_area":
            areas,
    }


# ============================================================
# FINAL V2.1 OUTPUT VALIDATOR
# ============================================================

def validate_refined_layout(
    room_vectors,
    room_mask,
    min_width=0.02,
    min_height=0.02
):
    """
    Validate hard constraints for refined V2.1 layouts.

    Hard constraints:
      1. finite geometry
      2. centers inside normalized coordinate space
      3. positive/minimum room dimensions
      4. full rectangular boundary containment
      5. valid room-type one-hot vector

    NOTE:
    Rectangle overlap is intentionally NOT treated as a hard
    failure because bounding-box overlap is common in the
    Tell2Design ground-truth representation.

    room_vectors:
        [B, R, 14]

    room_mask:
        [B, R]

    Returns:
        dictionary containing violation masks and validity.
    """

    geometry = room_vectors[..., :4]

    valid_rooms = room_mask.bool()

    # --------------------------------------------------------
    # 1. FINITE VALUES
    # --------------------------------------------------------

    finite_values = torch.isfinite(
        room_vectors
    ).all(dim=-1)

    finite_violation = (
        (~finite_values)
        & valid_rooms
    )


    # --------------------------------------------------------
    # 2. CENTER COORDINATES
    # --------------------------------------------------------

    cx = geometry[..., 0]
    cy = geometry[..., 1]

    center_violation = (
        (
            (cx < 0.0)
            | (cx > 1.0)
            | (cy < 0.0)
            | (cy > 1.0)
        )
        & valid_rooms
    )


    # --------------------------------------------------------
    # 3. MINIMUM DIMENSIONS
    # --------------------------------------------------------

    size_violation = check_minimum_size(
        geometry,
        room_mask,
        min_width=min_width,
        min_height=min_height
    )


    # --------------------------------------------------------
    # 4. COMPLETE BOUNDARY CONTAINMENT
    # --------------------------------------------------------

    boundary_violation = check_boundary(
        geometry,
        room_mask
    )


    # --------------------------------------------------------
    # 5. ROOM TYPE VALIDITY
    #
    # Vector:
    # [cx,cy,w,h,cos,sin,8 room types]
    # --------------------------------------------------------

    room_types = room_vectors[..., 6:14]

    type_sum = room_types.sum(
        dim=-1
    )

    type_max = room_types.max(
        dim=-1
    ).values

    type_min = room_types.min(
        dim=-1
    ).values

    type_violation = (
        (
            (torch.abs(type_sum - 1.0) > 1e-4)
            | (type_max < 0.9999)
            | (type_min < -1e-6)
        )
        & valid_rooms
    )


    # --------------------------------------------------------
    # ROOM-LEVEL HARD FAILURE
    # --------------------------------------------------------

    room_invalid = (
        finite_violation
        | center_violation
        | size_violation
        | boundary_violation
        | type_violation
    )


    # --------------------------------------------------------
    # HOUSE-LEVEL VALIDITY
    # --------------------------------------------------------

    invalid_room_count = (
        room_invalid.sum(dim=1)
    )

    layout_valid = (
        invalid_room_count == 0
    )


    return {

        "layout_valid":
            layout_valid,

        "room_invalid":
            room_invalid,

        "invalid_room_count":
            invalid_room_count,

        "finite_violation":
            finite_violation,

        "center_violation":
            center_violation,

        "size_violation":
            size_violation,

        "boundary_violation":
            boundary_violation,

        "type_violation":
            type_violation,
    }
