
import torch


def enforce_boundary_containment(
    layout,
    room_mask,
    min_size=0.02,
):
    """
    Deterministic boundary-safe postprocessing for V2.1 layouts.

    Representation:
        [cx, cy, w, h, cos, sin, room-type one-hot...]

    Operations:
        1. Preserve semantics exactly.
        2. Enforce minimum room size.
        3. Ensure the complete rectangle lies inside [0,1] x [0,1].
        4. Preserve padded slots exactly.

    This function does NOT:
        - remove overlaps
        - modify room type
        - use ground truth
        - use Structural V1
        - change adjacency using reference information
    """

    result = layout.clone()

    valid = room_mask.bool()

    if valid.ndim == 1:
        valid = valid.unsqueeze(0)

    if result.ndim == 2:
        result = result.unsqueeze(0)
        squeeze_output = True
    else:
        squeeze_output = False

    original = result.clone()

    # --------------------------------------------------------
    # Width / height
    # --------------------------------------------------------

    w = result[:, :, 2].clamp(
        min=min_size,
        max=1.0,
    )

    h = result[:, :, 3].clamp(
        min=min_size,
        max=1.0,
    )

    result[:, :, 2] = w
    result[:, :, 3] = h

    # --------------------------------------------------------
    # Legal center ranges
    #
    # For complete containment:
    #
    #     w/2 <= cx <= 1-w/2
    #     h/2 <= cy <= 1-h/2
    # --------------------------------------------------------

    half_w = w / 2.0
    half_h = h / 2.0

    cx = result[:, :, 0]
    cy = result[:, :, 1]

    cx = torch.maximum(
        cx,
        half_w
    )

    cx = torch.minimum(
        cx,
        1.0 - half_w
    )

    cy = torch.maximum(
        cy,
        half_h
    )

    cy = torch.minimum(
        cy,
        1.0 - half_h
    )

    result[:, :, 0] = cx
    result[:, :, 1] = cy

    # --------------------------------------------------------
    # Restore padded slots exactly
    # --------------------------------------------------------

    valid_f = (
        valid
        .to(result.dtype)
        .unsqueeze(-1)
    )

    result = (
        result * valid_f
        +
        original * (1.0 - valid_f)
    )

    # --------------------------------------------------------
    # Semantics [4:] were never modified.
    # --------------------------------------------------------

    if squeeze_output:
        result = result.squeeze(0)

    return result
