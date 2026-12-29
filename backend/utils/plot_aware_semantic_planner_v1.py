from __future__ import annotations

from copy import deepcopy
import math
import torch

from utils.semantic_layout_init_v2 import arrange_semantic_layout_v2


EPS = 1e-8


# ============================================================
# HELPERS
# ============================================================

def _room_info(slot_to_room):
    """
    Normalizes slot_to_room into:
        room_id -> {
            "slot": int,
            "id": str,
            "type": str,
            ...
        }
    """
    result = {}

    for slot, room in slot_to_room.items():
        if not isinstance(room, dict):
            continue

        room_id = room.get("id")

        if room_id is None:
            continue

        result[room_id] = {
            **room,
            "slot": int(slot),
        }

    return result


def _inside(room):
    cx, cy, w, h = [
        float(v)
        for v in room[:4]
    ]

    return (
        cx - w / 2 >= -EPS
        and cy - h / 2 >= -EPS
        and cx + w / 2 <= 1.0 + EPS
        and cy + h / 2 <= 1.0 + EPS
    )


def _clamp_room(layout, slot, margin=0.01):
    w = float(layout[slot, 2])
    h = float(layout[slot, 3])

    min_x = margin + w / 2
    max_x = 1.0 - margin - w / 2

    min_y = margin + h / 2
    max_y = 1.0 - margin - h / 2

    layout[slot, 0] = max(
        min_x,
        min(max_x, float(layout[slot, 0]))
    )

    layout[slot, 1] = max(
        min_y,
        min(max_y, float(layout[slot, 1]))
    )


def _bounds(layout, slot):
    cx = float(layout[slot, 0])
    cy = float(layout[slot, 1])
    w = float(layout[slot, 2])
    h = float(layout[slot, 3])

    return {
        "left": cx - w / 2,
        "right": cx + w / 2,
        "top": cy - h / 2,
        "bottom": cy + h / 2,
        "cx": cx,
        "cy": cy,
        "w": w,
        "h": h,
    }


def _overlap_area(a, b):
    ix = max(
        0.0,
        min(a["right"], b["right"])
        - max(a["left"], b["left"])
    )

    iy = max(
        0.0,
        min(a["bottom"], b["bottom"])
        - max(a["top"], b["top"])
    )

    return ix * iy


def _physical_geometry(layout, slot, plot):
    b = _bounds(layout, slot)

    plot_w = float(plot["width"])
    plot_l = float(plot["length"])

    return {
        "cx": b["cx"] * plot_w,
        "cy": b["cy"] * plot_l,
        "width": b["w"] * plot_w,
        "length": b["h"] * plot_l,
        "unit": plot["unit"],
    }


# ============================================================
# PLOT GEOMETRY
# ============================================================

def _plot_profile(plot):
    """
    Returns useful physical/normalized plot information.

    x-axis = plot width
    y-axis = plot length
    """

    width = float(plot["width"])
    length = float(plot["length"])

    if width <= 0 or length <= 0:
        raise ValueError(
            "Plot width and length must be positive."
        )

    aspect = width / length

    return {
        "width": width,
        "length": length,
        "aspect_ratio": aspect,
        "unit": plot["unit"],
    }


# ============================================================
# SEMANTIC PLACEMENT RULES
# ============================================================

def _find_slots(room_info, room_type):
    return [
        info["slot"]
        for info in room_info.values()
        if info.get("type") == room_type
    ]


def _find_room_by_id(room_info, room_id):
    return room_info.get(room_id)


def _place_attached_bathroom(
    layout,
    bedroom_slot,
    bathroom_slot,
    gap=0.0,
):
    """
    Bathroom remains its own room region but is physically
    attached to the bedroom boundary.

    We first try the bedroom's lower edge. If plot containment
    is difficult, use the right edge.
    """

    bed = _bounds(layout, bedroom_slot)

    bw = float(layout[bathroom_slot, 2])
    bh = float(layout[bathroom_slot, 3])

    # Option A: attached along lower portion of bedroom.
    cx = bed["cx"] - max(
        0.0,
        bed["w"] / 2 - bw / 2 - 0.01
    )

    cy = bed["bottom"] + gap + bh / 2

    if (
        cx - bw / 2 >= 0.01
        and cx + bw / 2 <= 0.99
        and cy + bh / 2 <= 0.99
    ):
        layout[bathroom_slot, 0] = cx
        layout[bathroom_slot, 1] = cy
        return "bottom"

    # Option B: right side.
    cx = bed["right"] + gap + bw / 2
    cy = bed["cy"] + max(
        0.0,
        bed["h"] / 2 - bh / 2 - 0.01
    )

    layout[bathroom_slot, 0] = cx
    layout[bathroom_slot, 1] = cy

    _clamp_room(
        layout,
        bathroom_slot,
        margin=0.01
    )

    return "right"


def _place_balcony_on_perimeter(
    layout,
    balcony_slot,
    living_slot,
    gap=0.0,
):
    """
    Balcony is placed at the exterior side of the LivingRoom.
    Prefer lower side, then upper side.
    """

    living = _bounds(layout, living_slot)

    bw = float(layout[balcony_slot, 2])
    bh = float(layout[balcony_slot, 3])

    # Lower side
    cx = living["cx"]
    cy = living["bottom"] + gap + bh / 2

    if cy + bh / 2 <= 0.99:
        layout[balcony_slot, 0] = cx
        layout[balcony_slot, 1] = cy
        return "bottom"

    # Upper side
    layout[balcony_slot, 0] = living["cx"]
    layout[balcony_slot, 1] = (
        living["top"] - gap - bh / 2
    )

    _clamp_room(
        layout,
        balcony_slot,
        margin=0.01
    )

    return "top"


def _snap_dining_to_living(
    layout,
    dining_slot,
    living_slot,
):
    """
    Remove white gap between Dining and Living by creating
    an exact shared horizontal boundary.
    """

    living = _bounds(layout, living_slot)

    dining_h = float(
        layout[dining_slot, 3]
    )

    layout[dining_slot, 1] = (
        living["bottom"]
        + dining_h / 2
    )

    # Keep dining horizontally reasonably aligned.
    dining_w = float(
        layout[dining_slot, 2]
    )

    min_x = 0.01 + dining_w / 2
    max_x = 0.99 - dining_w / 2

    layout[dining_slot, 0] = max(
        min_x,
        min(
            max_x,
            float(layout[dining_slot, 0])
        )
    )


def _snap_kitchen_to_dining(
    layout,
    kitchen_slot,
    dining_slot,
):
    """
    Kitchen remains an independent room but shares a wall
    with Dining where possible.
    """

    dining = _bounds(
        layout,
        dining_slot
    )

    kw = float(
        layout[kitchen_slot, 2]
    )

    # Put kitchen directly to the left of dining.
    layout[kitchen_slot, 0] = (
        dining["left"]
        - kw / 2
    )

    layout[kitchen_slot, 1] = (
        dining["cy"]
    )

    _clamp_room(
        layout,
        kitchen_slot,
        margin=0.01
    )


# ============================================================
# ARCHITECTURAL-ONLY SPACE PLACEMENT
# ============================================================

def _architectural_space_size(
    room_type,
    size,
    plot,
):
    """
    Returns physical width/length for architectural-only spaces.

    These are planning defaults, not learned V2.1 dimensions.
    They scale with the plot while remaining bounded.
    """

    plot_w = float(plot["width"])
    plot_l = float(plot["length"])

    if room_type == "Parking":
        if size == "small":
            w_ratio, l_ratio = 0.28, 0.20
        elif size == "large":
            w_ratio, l_ratio = 0.40, 0.24
        else:
            w_ratio, l_ratio = 0.34, 0.22

    elif room_type == "PoojaRoom":
        if size == "small":
            w_ratio, l_ratio = 0.12, 0.10
        elif size == "large":
            w_ratio, l_ratio = 0.18, 0.15
        else:
            w_ratio, l_ratio = 0.15, 0.12

    else:
        w_ratio, l_ratio = 0.15, 0.12

    physical_w = plot_w * w_ratio
    physical_l = plot_l * l_ratio

    return {
        "width": physical_w,
        "length": physical_l,
        "w": physical_w / plot_w,
        "h": physical_l / plot_l,
    }


def _place_architectural_spaces(
    architectural_rooms,
    plot,
):
    """
    Architectural-only spaces are represented separately from
    the 14-D V2.1 tensor.

    Parking:
        front/bottom plot edge.

    PoojaRoom:
        inside building zone near lower-left/central circulation.
    """

    result = []

    parking_index = 0
    pooja_index = 0

    for room in architectural_rooms:
        room_type = room["type"]
        size = room.get(
            "size",
            "medium"
        )

        dims = _architectural_space_size(
            room_type,
            size,
            plot,
        )

        w = dims["w"]
        h = dims["h"]

        if room_type == "Parking":

            # Front/bottom edge.
            cx = (
                0.22
                + parking_index * (w + 0.02)
            )

            cy = 1.0 - h / 2 - 0.01

            parking_index += 1

        elif room_type == "PoojaRoom":

            # Lower-left internal planning zone.
            cx = (
                0.18
                + pooja_index * (w + 0.02)
            )

            cy = 0.72

            pooja_index += 1

        else:

            cx = 0.20
            cy = 0.70

        cx = max(
            0.01 + w / 2,
            min(
                0.99 - w / 2,
                cx
            )
        )

        cy = max(
            0.01 + h / 2,
            min(
                0.99 - h / 2,
                cy
            )
        )

        result.append({
            "id": room["id"],
            "type": room_type,
            "size": size,

            "cx": cx,
            "cy": cy,
            "w": w,
            "h": h,

            "physical_width":
                dims["width"],

            "physical_length":
                dims["length"],

            "unit":
                plot["unit"],
        })

    return result


# ============================================================
# MAIN PLANNER
# ============================================================

def plan_plot_aware_semantic_layout_v1(
    layout_init,
    room_mask,
    model_spec,
    complete_spec,
    slot_to_room,
    architectural_rooms=None,
):
    """
    Plot-Aware Semantic Planner V1

    INPUT
    -----
    layout_init:
        [1, 12, 14] V2.1-compatible initial tensor.

    room_mask:
        [1, 12]

    model_spec:
        Specification containing only V2.1-supported rooms.

    complete_spec:
        Complete architectural specification including plot.

    slot_to_room:
        Mapping returned by Automatic Layout-Init.

    architectural_rooms:
        Architectural-only rooms such as Parking/PoojaRoom.

    OUTPUT
    ------
    {
        "layout_init": [1,12,14],
        "room_mask": ...,
        "slot_to_room": ...,
        "architectural_spaces": [...],
        "physical_rooms": {...},
        "plot": {...},
        "attachment_records": [...],
        "success": bool,
        "boundary_failures": [...]
    }
    """

    if architectural_rooms is None:
        architectural_rooms = []

    if "plot" not in complete_spec:
        raise ValueError(
            "complete_spec must contain plot information"
        )

    plot = deepcopy(
        complete_spec["plot"]
    )

    plot_profile = _plot_profile(
        plot
    )

    # --------------------------------------------------------
    # Stage A:
    # Existing successful semantic arrangement.
    # --------------------------------------------------------

    semantic_result = arrange_semantic_layout_v2(
        layout_init,
        room_mask,
        model_spec,
        slot_to_room,
        gap=0.0,
    )

    planned = (
        semantic_result["layout_init"]
        .clone()
    )

    # Work with first house.
    layout = planned[0]

    room_info = _room_info(
        slot_to_room
    )

    attachment_records = []

    # --------------------------------------------------------
    # Find LivingRoom
    # --------------------------------------------------------

    living_slots = _find_slots(
        room_info,
        "LivingRoom"
    )

    if len(living_slots) != 1:
        raise ValueError(
            "Exactly one LivingRoom is required"
        )

    living_slot = living_slots[0]

    # Keep Living as central core.
    layout[living_slot, 0] = 0.50
    layout[living_slot, 1] = 0.43

    _clamp_room(
        layout,
        living_slot
    )

    # --------------------------------------------------------
    # Attached bathroom semantics
    # --------------------------------------------------------

    complete_rooms = {
        room["id"]: room
        for room in complete_spec["rooms"]
    }

    for room_id, room in complete_rooms.items():

        if room.get("type") != "Bathroom":
            continue

        attached_to = room.get(
            "attached_to"
        )

        if not attached_to:
            continue

        bath_info = _find_room_by_id(
            room_info,
            room_id
        )

        bedroom_info = _find_room_by_id(
            room_info,
            attached_to
        )

        # Both must be learned rooms to manipulate V2.1 tensor.
        if (
            bath_info is None
            or bedroom_info is None
        ):
            continue

        side = _place_attached_bathroom(
            layout,
            bedroom_info["slot"],
            bath_info["slot"],
            gap=0.0,
        )

        attachment_records.append({
            "room":
                room_id,

            "attached_to":
                attached_to,

            "type":
                "Bathroom",

            "side":
                side,
        })

    # --------------------------------------------------------
    # Balcony semantics
    # --------------------------------------------------------

    for room_id, room in complete_rooms.items():

        if room.get("type") != "Balcony":
            continue

        balcony_info = _find_room_by_id(
            room_info,
            room_id
        )

        if balcony_info is None:
            continue

        attached_to = room.get(
            "attached_to",
            "living_1"
        )

        target_info = _find_room_by_id(
            room_info,
            attached_to
        )

        if target_info is None:
            target_slot = living_slot
            attached_to = (
                room_info[
                    next(
                        rid
                        for rid, info
                        in room_info.items()
                        if info["slot"] == living_slot
                    )
                ]["id"]
            )
        else:
            target_slot = target_info["slot"]

        side = _place_balcony_on_perimeter(
            layout,
            balcony_info["slot"],
            target_slot,
            gap=0.0,
        )

        attachment_records.append({
            "room":
                room_id,

            "attached_to":
                attached_to,

            "type":
                "Balcony",

            "side":
                side,
        })

    # --------------------------------------------------------
    # Dining -> Living shared wall
    # --------------------------------------------------------

    dining_slots = _find_slots(
        room_info,
        "DiningRoom"
    )

    if dining_slots:

        for dining_slot in dining_slots:

            _snap_dining_to_living(
                layout,
                dining_slot,
                living_slot,
            )

    # --------------------------------------------------------
    # Kitchen -> Dining shared wall
    # Kitchen always remains its own region.
    # --------------------------------------------------------

    kitchen_slots = _find_slots(
        room_info,
        "Kitchen"
    )

    if (
        kitchen_slots
        and dining_slots
    ):

        _snap_kitchen_to_dining(
            layout,
            kitchen_slots[0],
            dining_slots[0],
        )

    # --------------------------------------------------------
    # Final boundary clamp
    # --------------------------------------------------------

    active_slots = []

    for slot in range(
        layout.shape[0]
    ):

        if bool(
            room_mask[0, slot]
        ):
            active_slots.append(slot)

            _clamp_room(
                layout,
                slot,
                margin=0.01,
            )

    # --------------------------------------------------------
    # Physical room geometry
    # --------------------------------------------------------

    physical_rooms = {}

    for room_id, info in room_info.items():

        slot = info["slot"]

        if slot not in active_slots:
            continue

        physical_rooms[room_id] = {
            "type":
                info["type"],

            **_physical_geometry(
                layout,
                slot,
                plot,
            ),
        }

    # --------------------------------------------------------
    # Architectural-only spaces
    # --------------------------------------------------------

    architectural_spaces = (
        _place_architectural_spaces(
            architectural_rooms,
            plot,
        )
    )

    # --------------------------------------------------------
    # Boundary audit
    # --------------------------------------------------------

    boundary_failures = []

    for slot in active_slots:

        if not _inside(
            layout[slot]
        ):
            boundary_failures.append(
                slot
            )

    # --------------------------------------------------------
    # Illegal overlap audit
    #
    # This is diagnostic only here because V2.1/V4 may use
    # bbox overlaps during construction. We specifically report
    # Kitchen/Bathroom overlap because that is architecturally
    # important for our application.
    # --------------------------------------------------------

    illegal_overlaps = []

    kitchen_slots = _find_slots(
        room_info,
        "Kitchen"
    )

    bathroom_slots = _find_slots(
        room_info,
        "Bathroom"
    )

    for ks in kitchen_slots:
        kb = _bounds(
            layout,
            ks
        )

        for bs in bathroom_slots:
            bb = _bounds(
                layout,
                bs
            )

            area = _overlap_area(
                kb,
                bb
            )

            if area > 1e-8:
                illegal_overlaps.append({
                    "room_a_slot": ks,
                    "room_b_slot": bs,
                    "types": (
                        "Kitchen",
                        "Bathroom",
                    ),
                    "overlap_area": area,
                })

    success = (
        len(boundary_failures) == 0
        and len(illegal_overlaps) == 0
    )

    return {
        "layout_init":
            planned,

        "room_mask":
            room_mask,

        "slot_to_room":
            slot_to_room,

        "plot":
            plot,

        "plot_profile":
            plot_profile,

        "physical_rooms":
            physical_rooms,

        "architectural_spaces":
            architectural_spaces,

        "attachment_records":
            attachment_records,

        "boundary_failures":
            boundary_failures,

        "illegal_overlaps":
            illegal_overlaps,

        "success":
            success,
    }