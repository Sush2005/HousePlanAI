
import torch

EPS = 1e-8


def _id_to_slot(slot_to_room):
    result = {}
    for slot, value in slot_to_room.items():
        slot = int(slot)
        if isinstance(value, dict):
            room_id = value.get("id")
        else:
            room_id = value
        if room_id is not None:
            result[room_id] = slot
    return result


def _slot_to_id(slot_to_room):
    result = {}
    for slot, value in slot_to_room.items():
        slot = int(slot)
        if isinstance(value, dict):
            result[slot] = value.get("id")
        else:
            result[slot] = value
    return result


def _type_map(house_spec):
    return {
        r["id"]: r["type"]
        for r in house_spec["rooms"]
    }


def _slots_of_type(house_spec, id_to_slot, room_type):
    return [
        id_to_slot[r["id"]]
        for r in house_spec["rooms"]
        if r["type"] == room_type
        and r["id"] in id_to_slot
    ]


def _clip(layout, slot, cx, cy, margin=0.01):
    w = float(layout[slot, 2])
    h = float(layout[slot, 3])

    cx = max(
        w/2 + margin,
        min(1.0 - w/2 - margin, cx)
    )

    cy = max(
        h/2 + margin,
        min(1.0 - h/2 - margin, cy)
    )

    return cx, cy


def _set(layout, slot, cx, cy):
    cx, cy = _clip(layout, slot, cx, cy)
    layout[slot, 0] = cx
    layout[slot, 1] = cy


def _box(layout, slot):
    cx = float(layout[slot, 0])
    cy = float(layout[slot, 1])
    w = float(layout[slot, 2])
    h = float(layout[slot, 3])

    return (
        cx-w/2,
        cy-h/2,
        cx+w/2,
        cy+h/2
    )


def _left(layout, moving, anchor, gap=0.001, offset=0.0):
    x1, y1, x2, y2 = _box(layout, anchor)
    w = float(layout[moving, 2])

    _set(
        layout,
        moving,
        x1-gap-w/2,
        float(layout[anchor,1])+offset
    )


def _right(layout, moving, anchor, gap=0.001, offset=0.0):
    x1, y1, x2, y2 = _box(layout, anchor)
    w = float(layout[moving, 2])

    _set(
        layout,
        moving,
        x2+gap+w/2,
        float(layout[anchor,1])+offset
    )


def _top(layout, moving, anchor, gap=0.001, offset=0.0):
    x1, y1, x2, y2 = _box(layout, anchor)
    h = float(layout[moving, 3])

    _set(
        layout,
        moving,
        float(layout[anchor,0])+offset,
        y1-gap-h/2
    )


def _bottom(layout, moving, anchor, gap=0.001, offset=0.0):
    x1, y1, x2, y2 = _box(layout, anchor)
    h = float(layout[moving, 3])

    _set(
        layout,
        moving,
        float(layout[anchor,0])+offset,
        y2+gap+h/2
    )


def arrange_semantic_layout_v2(
    layout_init,
    room_mask,
    house_spec,
    slot_to_room,
    gap=0.001
):

    # --------------------------------------------------------
    # Shape handling
    # --------------------------------------------------------

    if layout_init.ndim == 3:
        layout = layout_init[0].clone()
    else:
        layout = layout_init.clone()

    if room_mask.ndim == 2:
        mask = room_mask[0]
    else:
        mask = room_mask

    id_to_slot = _id_to_slot(slot_to_room)
    slot_to_id = _slot_to_id(slot_to_room)
    type_map = _type_map(house_spec)

    # --------------------------------------------------------
    # Find room slots
    # --------------------------------------------------------

    living = _slots_of_type(
        house_spec,
        id_to_slot,
        "LivingRoom"
    )

    master = _slots_of_type(
        house_spec,
        id_to_slot,
        "MasterRoom"
    )

    commons = _slots_of_type(
        house_spec,
        id_to_slot,
        "CommonRoom"
    )

    kitchens = _slots_of_type(
        house_spec,
        id_to_slot,
        "Kitchen"
    )

    bathrooms = _slots_of_type(
        house_spec,
        id_to_slot,
        "Bathroom"
    )

    dining = _slots_of_type(
        house_spec,
        id_to_slot,
        "DiningRoom"
    )

    balconies = _slots_of_type(
        house_spec,
        id_to_slot,
        "Balcony"
    )

    storage = _slots_of_type(
        house_spec,
        id_to_slot,
        "Storage"
    )

    if len(living) != 1:
        raise ValueError(
            "Exactly one LivingRoom required."
        )

    living = living[0]

    # ========================================================
    # 1. LIVING = CENTRAL CORE
    # ========================================================

    _set(
        layout,
        living,
        0.50,
        0.46
    )

    # ========================================================
    # 2. MASTER = LEFT SIDE
    # ========================================================

    if master:
        _left(
            layout,
            master[0],
            living,
            gap,
            -0.08
        )

    # ========================================================
    # 3. ATTACHED BATHROOM
    # ========================================================

    attached = set()

    for rel in house_spec.get("relationships", []):

        if rel.get("relation") != "access":
            continue

        a_id = rel.get("room_a")
        b_id = rel.get("room_b")

        if (
            a_id not in id_to_slot or
            b_id not in id_to_slot
        ):
            continue

        a = id_to_slot[a_id]
        b = id_to_slot[b_id]

        ta = type_map.get(a_id)
        tb = type_map.get(b_id)

        if ta == "MasterRoom" and tb == "Bathroom":
            m = a
            bath = b

        elif tb == "MasterRoom" and ta == "Bathroom":
            m = b
            bath = a

        else:
            continue

        # Bathroom directly below Master.
        _bottom(
            layout,
            bath,
            m,
            gap,
            0.0
        )

        attached.add(bath)

    # ========================================================
    # 4. COMMON BEDROOMS = RIGHT SIDE
    # ========================================================

    if len(commons) >= 1:
        _right(
            layout,
            commons[0],
            living,
            gap,
            -0.11
        )

    if len(commons) >= 2:
        _right(
            layout,
            commons[1],
            living,
            gap,
            0.13
        )

    # Additional common rooms if any
    for index, room in enumerate(commons[2:]):
        _top(
            layout,
            room,
            living,
            gap,
            0.10 + index*0.06
        )

    # ========================================================
    # 5. KITCHEN = SEPARATE LOWER-LEFT ROOM
    # ========================================================

    if kitchens:
        kitchen = kitchens[0]

        _left(
            layout,
            kitchen,
            living,
            gap,
            0.15
        )

    # ========================================================
    # 6. DINING = BESIDE KITCHEN / LIVING
    # ========================================================

    if dining:

        # Dining below living but shifted toward kitchen.
        _bottom(
            layout,
            dining[0],
            living,
            gap,
            -0.10
        )

    # ========================================================
    # 7. COMMON BATHROOM
    # ========================================================

    common_baths = [
        b
        for b in bathrooms
        if b not in attached
    ]

    for index, bath in enumerate(common_baths):

        if commons:
            target = commons[
                min(index, len(commons)-1)
            ]

            # Bathroom beside the common-bedroom zone.
            _bottom(
                layout,
                bath,
                target,
                gap,
                0.0
            )

        else:
            _right(
                layout,
                bath,
                living,
                gap,
                0.15
            )

    # ========================================================
    # 8. BALCONY = OUTER EDGE
    # ========================================================

    for index, balcony in enumerate(balconies):

        # Balcony always outside the living core.
        _bottom(
            layout,
            balcony,
            living,
            gap,
            0.12 + index*0.08
        )

    # ========================================================
    # 9. STORAGE
    # ========================================================

    for index, store in enumerate(storage):

        anchor = (
            kitchens[0]
            if kitchens
            else living
        )

        _bottom(
            layout,
            store,
            anchor,
            gap,
            index*0.04
        )

    # --------------------------------------------------------
    # Validation
    # --------------------------------------------------------

    active = [
        i for i in range(len(mask))
        if float(mask[i]) > 0.5
    ]

    finite = bool(
        torch.isfinite(
            layout[active]
        ).all()
    )

    boundary_failures = []

    for i in active:

        x1,y1,x2,y2 = _box(
            layout,
            i
        )

        if (
            x1 < -EPS or
            y1 < -EPS or
            x2 > 1.0+EPS or
            y2 > 1.0+EPS
        ):
            boundary_failures.append(i)

    if layout_init.ndim == 3:
        output = layout.unsqueeze(0)
    else:
        output = layout

    return {
        "layout_init": output,
        "room_mask": room_mask,
        "living_slot": living,
        "master_slots": master,
        "common_slots": commons,
        "kitchen_slots": kitchens,
        "bathroom_slots": bathrooms,
        "attached_bathroom_slots":
            sorted(attached),
        "common_bathroom_slots":
            common_baths,
        "dining_slots": dining,
        "balcony_slots": balconies,
        "finite": finite,
        "boundary_failures":
            boundary_failures,
        "success":
            finite and
            len(boundary_failures) == 0
    }
