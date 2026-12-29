
import math
import torch


EPS = 1e-8


# ============================================================
# HELPERS
# ============================================================

def _id_to_slot(slot_to_room):
    result = {}

    for slot, value in slot_to_room.items():

        if isinstance(value, dict):
            room_id = value.get("id")
        else:
            room_id = value

        if room_id is not None:
            result[room_id] = int(slot)

    return result


def _room_info(house_spec):
    return {
        room["id"]: room
        for room in house_spec["rooms"]
    }


def _clip_center(layout, slot, cx, cy, margin=0.015):

    w = float(layout[slot, 2])
    h = float(layout[slot, 3])

    min_x = w / 2 + margin
    max_x = 1.0 - w / 2 - margin

    min_y = h / 2 + margin
    max_y = 1.0 - h / 2 - margin

    cx = min(max(cx, min_x), max_x)
    cy = min(max(cy, min_y), max_y)

    return cx, cy


def _set_center(layout, slot, cx, cy):

    cx, cy = _clip_center(
        layout,
        slot,
        cx,
        cy
    )

    layout[slot, 0] = cx
    layout[slot, 1] = cy


def _box(layout, slot):

    cx = float(layout[slot, 0])
    cy = float(layout[slot, 1])

    w = float(layout[slot, 2])
    h = float(layout[slot, 3])

    return (
        cx - w/2,
        cy - h/2,
        cx + w/2,
        cy + h/2
    )


def _gap(a, b):

    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b

    dx = max(
        bx1 - ax2,
        ax1 - bx2,
        0.0
    )

    dy = max(
        by1 - ay2,
        ay1 - by2,
        0.0
    )

    return math.hypot(dx, dy)


def _find_type_slots(
    house_spec,
    id_to_slot,
    room_type
):

    result = []

    for room in house_spec["rooms"]:

        if room["type"] == room_type:

            slot = id_to_slot.get(
                room["id"]
            )

            if slot is not None:
                result.append(slot)

    return result


def _find_relationships(
    house_spec,
    relation=None
):

    result = []

    for rel in house_spec.get(
        "relationships", []
    ):

        if (
            relation is None or
            rel.get("relation") == relation
        ):
            result.append(rel)

    return result


# ============================================================
# PLACE ONE ROOM BESIDE ANOTHER
# ============================================================

def _place_beside(
    layout,
    moving_slot,
    anchor_slot,
    side,
    gap=0.008,
    offset=0.0
):

    acx = float(layout[anchor_slot, 0])
    acy = float(layout[anchor_slot, 1])

    aw = float(layout[anchor_slot, 2])
    ah = float(layout[anchor_slot, 3])

    mw = float(layout[moving_slot, 2])
    mh = float(layout[moving_slot, 3])

    if side == "left":

        cx = (
            acx
            - aw/2
            - gap
            - mw/2
        )

        cy = acy + offset

    elif side == "right":

        cx = (
            acx
            + aw/2
            + gap
            + mw/2
        )

        cy = acy + offset

    elif side == "top":

        cx = acx + offset

        cy = (
            acy
            - ah/2
            - gap
            - mh/2
        )

    elif side == "bottom":

        cx = acx + offset

        cy = (
            acy
            + ah/2
            + gap
            + mh/2
        )

    else:
        raise ValueError(side)

    _set_center(
        layout,
        moving_slot,
        cx,
        cy
    )


# ============================================================
# MAIN SEMANTIC INITIALIZER
# ============================================================

def arrange_semantic_layout_v1(
    layout_init,
    room_mask,
    house_spec,
    slot_to_room
):

    """
    Architectural semantic arrangement BEFORE V2.1.

    Keeps:
        width
        height
        orientation
        room type
        padding

    Changes:
        cx, cy only
    """

    if layout_init.ndim == 3:

        if layout_init.shape[0] != 1:
            raise ValueError(
                "Only one generated house is supported."
            )

        layout = layout_init[0].clone()

    elif layout_init.ndim == 2:

        layout = layout_init.clone()

    else:
        raise ValueError(
            "layout_init must be [1,R,14] or [R,14]"
        )


    if room_mask.ndim == 2:
        mask = room_mask[0]
    else:
        mask = room_mask


    id_to_slot = _id_to_slot(
        slot_to_room
    )

    info = _room_info(
        house_spec
    )


    # ========================================================
    # 1. IDENTIFY ROOMS
    # ========================================================

    living_slots = _find_type_slots(
        house_spec,
        id_to_slot,
        "LivingRoom"
    )

    if len(living_slots) != 1:
        raise ValueError(
            "Exactly one LivingRoom is required."
        )

    living = living_slots[0]


    master_slots = _find_type_slots(
        house_spec,
        id_to_slot,
        "MasterRoom"
    )

    common_slots = _find_type_slots(
        house_spec,
        id_to_slot,
        "CommonRoom"
    )

    kitchen_slots = _find_type_slots(
        house_spec,
        id_to_slot,
        "Kitchen"
    )

    bathroom_slots = _find_type_slots(
        house_spec,
        id_to_slot,
        "Bathroom"
    )

    dining_slots = _find_type_slots(
        house_spec,
        id_to_slot,
        "DiningRoom"
    )

    balcony_slots = _find_type_slots(
        house_spec,
        id_to_slot,
        "Balcony"
    )

    storage_slots = _find_type_slots(
        house_spec,
        id_to_slot,
        "Storage"
    )


    # ========================================================
    # 2. LIVING ROOM = CENTRAL HUB
    # ========================================================

    _set_center(
        layout,
        living,
        0.50,
        0.50
    )


    occupied_semantic = {
        living
    }


    # ========================================================
    # 3. MASTER BEDROOM ZONE
    #
    # Place master on LEFT of living.
    # ========================================================

    if master_slots:

        master = master_slots[0]

        _place_beside(
            layout,
            master,
            living,
            "left",
            gap=0.006,
            offset=0.05
        )

        occupied_semantic.add(
            master
        )


    # ========================================================
    # 4. ATTACHED BATHROOM
    #
    # Explicit ACCESS relationship takes priority.
    # Bathroom is positioned beside Master, not inside Kitchen.
    # ========================================================

    attached_bathrooms = set()

    for rel in house_spec.get(
        "relationships", []
    ):

        if rel.get("relation") != "access":
            continue

        room_a = rel.get("room_a")
        room_b = rel.get("room_b")

        if (
            room_a not in id_to_slot or
            room_b not in id_to_slot
        ):
            continue

        slot_a = id_to_slot[room_a]
        slot_b = id_to_slot[room_b]

        type_a = info[room_a]["type"]
        type_b = info[room_b]["type"]

        if (
            type_a == "MasterRoom" and
            type_b == "Bathroom"
        ):

            master = slot_a
            bath = slot_b

        elif (
            type_b == "MasterRoom" and
            type_a == "Bathroom"
        ):

            master = slot_b
            bath = slot_a

        else:
            continue

        # Attached bathroom above master.
        _place_beside(
            layout,
            bath,
            master,
            "top",
            gap=0.004,
            offset=0.0
        )

        attached_bathrooms.add(
            bath
        )

        occupied_semantic.add(
            bath
        )


    # ========================================================
    # 5. COMMON BEDROOMS
    #
    # Distribute on RIGHT and BOTTOM of Living.
    # ========================================================

    common_positions = [
        ("right", -0.10),
        ("bottom", 0.10),
        ("right", 0.15),
        ("bottom", -0.15),
    ]

    for index, slot in enumerate(
        common_slots
    ):

        side, offset = common_positions[
            index % len(common_positions)
        ]

        _place_beside(
            layout,
            slot,
            living,
            side,
            gap=0.006,
            offset=offset
        )

        occupied_semantic.add(
            slot
        )


    # ========================================================
    # 6. KITCHEN
    #
    # Kitchen placed toward lower-left living zone.
    # ========================================================

    if kitchen_slots:

        kitchen = kitchen_slots[0]

        _place_beside(
            layout,
            kitchen,
            living,
            "left",
            gap=0.006,
            offset=-0.16
        )

        occupied_semantic.add(
            kitchen
        )


    # ========================================================
    # 7. DINING
    #
    # If Dining near Kitchen -> directly beside Kitchen.
    # ========================================================

    for dining_index, dining in enumerate(
        dining_slots
    ):

        kitchen_target = None

        dining_id = None

        for rid, slot in id_to_slot.items():
            if slot == dining:
                dining_id = rid
                break

        for rel in house_spec.get(
            "relationships", []
        ):

            if rel.get("relation") != "near":
                continue

            a = rel.get("room_a")
            b = rel.get("room_b")

            if dining_id not in (a, b):
                continue

            other = (
                b if a == dining_id else a
            )

            if (
                other in info and
                info[other]["type"] == "Kitchen"
            ):

                kitchen_target = id_to_slot[
                    other
                ]

                break

        if kitchen_target is None and kitchen_slots:
            kitchen_target = kitchen_slots[0]

        if kitchen_target is not None:

            _place_beside(
                layout,
                dining,
                kitchen_target,
                "top",
                gap=0.006,
                offset=0.04
            )

        else:

            _place_beside(
                layout,
                dining,
                living,
                "top",
                gap=0.006,
                offset=-0.10
            )

        occupied_semantic.add(
            dining
        )


    # ========================================================
    # 8. COMMON BATHROOMS
    #
    # Bathrooms not attached to Master should be near
    # common bedrooms / living circulation.
    # ========================================================

    free_bathrooms = [
        slot
        for slot in bathroom_slots
        if slot not in attached_bathrooms
    ]

    for index, bath in enumerate(
        free_bathrooms
    ):

        if common_slots:

            target = common_slots[
                index % len(common_slots)
            ]

            _place_beside(
                layout,
                bath,
                target,
                "bottom",
                gap=0.004,
                offset=0.0
            )

        else:

            _place_beside(
                layout,
                bath,
                living,
                "right",
                gap=0.004,
                offset=0.12
            )

        occupied_semantic.add(
            bath
        )


    # ========================================================
    # 9. BALCONY
    #
    # Balcony connected directly to Living.
    # ========================================================

    for index, balcony in enumerate(
        balcony_slots
    ):

        _place_beside(
            layout,
            balcony,
            living,
            "top",
            gap=0.004,
            offset=0.14 * index
        )

        occupied_semantic.add(
            balcony
        )


    # ========================================================
    # 10. STORAGE
    # ========================================================

    for index, storage in enumerate(
        storage_slots
    ):

        anchor = (
            kitchen_slots[0]
            if kitchen_slots
            else living
        )

        _place_beside(
            layout,
            storage,
            anchor,
            "bottom",
            gap=0.004,
            offset=0.05 * index
        )

        occupied_semantic.add(
            storage
        )


    # ========================================================
    # 11. OUTPUT VALIDATION
    # ========================================================

    active = [
        i
        for i in range(len(mask))
        if float(mask[i]) > 0.5
    ]

    finite = bool(
        torch.isfinite(
            layout[active]
        ).all()
    )

    boundary_failures = []

    for i in active:

        x1, y1, x2, y2 = _box(
            layout,
            i
        )

        if (
            x1 < -EPS or
            y1 < -EPS or
            x2 > 1.0 + EPS or
            y2 > 1.0 + EPS
        ):
            boundary_failures.append(i)


    # Preserve original batch shape.
    if layout_init.ndim == 3:
        output_layout = layout.unsqueeze(0)
    else:
        output_layout = layout


    return {
        "layout_init":
            output_layout,

        "room_mask":
            room_mask,

        "finite":
            finite,

        "boundary_failures":
            boundary_failures,

        "living_slot":
            living,

        "master_slots":
            master_slots,

        "common_slots":
            common_slots,

        "kitchen_slots":
            kitchen_slots,

        "bathroom_slots":
            bathroom_slots,

        "attached_bathroom_slots":
            sorted(attached_bathrooms),

        "dining_slots":
            dining_slots,

        "balcony_slots":
            balcony_slots,

        "success":
            finite and
            len(boundary_failures) == 0
    }
