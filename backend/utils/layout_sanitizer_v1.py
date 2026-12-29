
import math
import torch


EPS = 1e-8


# ============================================================
# BASIC GEOMETRY
# ============================================================

def _box(layout, i, cx=None, cy=None):

    if cx is None:
        cx = float(layout[i, 0])

    if cy is None:
        cy = float(layout[i, 1])

    w = float(layout[i, 2])
    h = float(layout[i, 3])

    return (
        cx - w / 2.0,
        cy - h / 2.0,
        cx + w / 2.0,
        cy + h / 2.0,
    )


def _overlap_area(a, b):

    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b

    ox = max(
        0.0,
        min(ax2, bx2) - max(ax1, bx1)
    )

    oy = max(
        0.0,
        min(ay2, by2) - max(ay1, by1)
    )

    return ox * oy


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


def _active(mask):

    return [
        i
        for i in range(len(mask))
        if float(mask[i]) > 0.5
    ]


def _inside(layout, i, cx, cy):

    w = float(layout[i, 2])
    h = float(layout[i, 3])

    return (
        cx - w/2 >= -EPS and
        cy - h/2 >= -EPS and
        cx + w/2 <= 1.0 + EPS and
        cy + h/2 <= 1.0 + EPS
    )


# ============================================================
# RELATIONSHIP HELPERS
# ============================================================

def _room_id_from_slot(slot_to_room, slot):

    value = slot_to_room[slot]

    if isinstance(value, dict):
        return value.get("id")

    return value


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


def _relationship_pairs(
    house_spec,
    slot_to_room
):

    mapping = _id_to_slot(
        slot_to_room
    )

    hard = []
    near = []

    for rel in house_spec.get(
        "relationships", []
    ):

        relation = rel.get("relation")

        a = rel.get("room_a")
        b = rel.get("room_b")

        if b is None:
            continue

        if (
            a not in mapping or
            b not in mapping
        ):
            continue

        pair = (
            mapping[a],
            mapping[b]
        )

        if relation in {
            "access",
            "connected"
        }:
            hard.append(pair)

        elif relation == "near":
            near.append(pair)

    return hard, near


# ============================================================
# VALIDATION
# ============================================================

def _overlap_pairs(
    layout,
    mask,
    tolerance=1e-8
):

    rooms = _active(mask)

    failures = []

    for p, i in enumerate(rooms):

        for j in rooms[p+1:]:

            area = _overlap_area(
                _box(layout, i),
                _box(layout, j)
            )

            if area > tolerance:

                failures.append({
                    "pair": (i, j),
                    "area": area
                })

    return failures


def _components(
    layout,
    mask,
    threshold
):

    rooms = _active(mask)

    graph = {
        i: []
        for i in rooms
    }

    for p, i in enumerate(rooms):

        for j in rooms[p+1:]:

            g = _gap(
                _box(layout, i),
                _box(layout, j)
            )

            if g <= threshold:

                graph[i].append(j)
                graph[j].append(i)

    visited = set()
    result = []

    for start in rooms:

        if start in visited:
            continue

        stack = [start]
        visited.add(start)

        component = []

        while stack:

            node = stack.pop()

            component.append(node)

            for nxt in graph[node]:

                if nxt not in visited:

                    visited.add(nxt)
                    stack.append(nxt)

        result.append(
            sorted(component)
        )

    return result


# ============================================================
# CANDIDATE POSITION GENERATOR
# ============================================================

def _candidate_positions(
    layout,
    room_index,
    placed_rooms,
    target_gap,
    original_cx,
    original_cy
):

    w = float(layout[room_index, 2])
    h = float(layout[room_index, 3])

    candidates = []

    # Original position is considered first.
    candidates.append(
        (original_cx, original_cy)
    )

    for j in placed_rooms:

        bx1, by1, bx2, by2 = _box(
            layout,
            j
        )

        bcx = (bx1 + bx2) / 2.0
        bcy = (by1 + by2) / 2.0

        # ----------------------------------------------------
        # Sample along all four sides of already placed room.
        # This avoids forcing center-to-center alignment.
        # ----------------------------------------------------

        samples = 31

        # LEFT / RIGHT
        y_start = by1 - h/2
        y_end   = by2 + h/2

        for k in range(samples):

            t = (
                k / (samples - 1)
                if samples > 1
                else 0.5
            )

            cy = (
                y_start +
                t * (y_end - y_start)
            )

            # left
            cx = (
                bx1 -
                target_gap -
                w/2
            )

            candidates.append(
                (cx, cy)
            )

            # right
            cx = (
                bx2 +
                target_gap +
                w/2
            )

            candidates.append(
                (cx, cy)
            )

        # ABOVE / BELOW
        x_start = bx1 - w/2
        x_end   = bx2 + w/2

        for k in range(samples):

            t = (
                k / (samples - 1)
                if samples > 1
                else 0.5
            )

            cx = (
                x_start +
                t * (x_end - x_start)
            )

            # above
            cy = (
                by1 -
                target_gap -
                h/2
            )

            candidates.append(
                (cx, cy)
            )

            # below
            cy = (
                by2 +
                target_gap +
                h/2
            )

            candidates.append(
                (cx, cy)
            )

    return candidates


# ============================================================
# CANDIDATE VALIDATION
# ============================================================

def _candidate_has_overlap(
    layout,
    room_index,
    cx,
    cy,
    placed_rooms
):

    candidate_box = _box(
        layout,
        room_index,
        cx,
        cy
    )

    for j in placed_rooms:

        area = _overlap_area(
            candidate_box,
            _box(layout, j)
        )

        if area > 1e-8:
            return True

    return False


def _min_gap_to_placed(
    layout,
    room_index,
    cx,
    cy,
    placed_rooms
):

    candidate_box = _box(
        layout,
        room_index,
        cx,
        cy
    )

    return min(
        _gap(
            candidate_box,
            _box(layout, j)
        )
        for j in placed_rooms
    )


def _relationship_penalty(
    layout,
    room_index,
    cx,
    cy,
    placed_rooms,
    hard_pairs,
    near_pairs
):

    candidate_box = _box(
        layout,
        room_index,
        cx,
        cy
    )

    hard_penalty = 0.0
    near_penalty = 0.0

    for a, b in hard_pairs:

        if room_index == a:
            other = b

        elif room_index == b:
            other = a

        else:
            continue

        if other not in placed_rooms:
            continue

        g = _gap(
            candidate_box,
            _box(layout, other)
        )

        # Strongly prefer hard relationships
        # to be directly touching/nearly touching.
        hard_penalty += (
            max(0.0, g - 0.002)
            * 1000.0
        )

    for a, b in near_pairs:

        if room_index == a:
            other = b

        elif room_index == b:
            other = a

        else:
            continue

        if other not in placed_rooms:
            continue

        g = _gap(
            candidate_box,
            _box(layout, other)
        )

        near_penalty += (
            max(0.0, g - 0.06)
            * 50.0
        )

    return (
        hard_penalty +
        near_penalty
    )


# ============================================================
# ROOM PLACEMENT ORDER
# ============================================================

def _placement_order(
    layout,
    mask,
    house_spec,
    slot_to_room
):

    active_rooms = _active(mask)

    id_map = _id_to_slot(
        slot_to_room
    )

    # Start with LivingRoom.
    living = None

    for room in house_spec.get(
        "rooms", []
    ):

        if room.get("type") == "LivingRoom":

            living = id_map.get(
                room.get("id")
            )

            break

    if living is None:
        living = active_rooms[0]

    order = [living]

    remaining = [
        i
        for i in active_rooms
        if i != living
    ]

    hard_pairs, near_pairs = (
        _relationship_pairs(
            house_spec,
            slot_to_room
        )
    )

    # --------------------------------------------------------
    # Greedy semantic order:
    # Prefer rooms related to already placed rooms.
    # Otherwise choose larger rooms first.
    # --------------------------------------------------------

    while remaining:

        best = None
        best_key = None

        for i in remaining:

            hard_connected = 0
            near_connected = 0

            for a, b in hard_pairs:

                if (
                    i == a and b in order
                ) or (
                    i == b and a in order
                ):
                    hard_connected += 1

            for a, b in near_pairs:

                if (
                    i == a and b in order
                ) or (
                    i == b and a in order
                ):
                    near_connected += 1

            area = (
                float(layout[i, 2])
                * float(layout[i, 3])
            )

            # smaller tuple is preferred
            key = (
                -hard_connected,
                -near_connected,
                -area,
                i
            )

            if (
                best_key is None or
                key < best_key
            ):
                best_key = key
                best = i

        order.append(best)
        remaining.remove(best)

    return order


# ============================================================
# MAIN SANITIZER
# ============================================================

def sanitize_layout_v1(
    final_layout,
    room_mask,
    house_spec,
    slot_to_room,
    target_gap=0.001,
    visual_threshold=0.002
):

    if final_layout.ndim != 2:

        raise ValueError(
            "final_layout must have shape "
            "[max_rooms, 14]"
        )

    if room_mask.ndim != 1:

        raise ValueError(
            "room_mask must have shape "
            "[max_rooms]"
        )

    original = final_layout.clone()

    sanitized = final_layout.clone()

    hard_pairs, near_pairs = (
        _relationship_pairs(
            house_spec,
            slot_to_room
        )
    )

    order = _placement_order(
        sanitized,
        room_mask,
        house_spec,
        slot_to_room
    )

    placed = []

    moves = []

    # --------------------------------------------------------
    # Place LivingRoom first at its model position.
    # --------------------------------------------------------

    anchor = order[0]

    placed.append(anchor)

    # --------------------------------------------------------
    # Place every other room around existing footprint.
    # --------------------------------------------------------

    for room_index in order[1:]:

        original_cx = float(
            original[room_index, 0]
        )

        original_cy = float(
            original[room_index, 1]
        )

        candidates = _candidate_positions(
            sanitized,
            room_index,
            placed,
            target_gap,
            original_cx,
            original_cy
        )

        valid = []

        for cx, cy in candidates:

            if not _inside(
                sanitized,
                room_index,
                cx,
                cy
            ):
                continue

            if _candidate_has_overlap(
                sanitized,
                room_index,
                cx,
                cy,
                placed
            ):
                continue

            min_gap = _min_gap_to_placed(
                sanitized,
                room_index,
                cx,
                cy,
                placed
            )

            # Must attach to the current house.
            if min_gap > (
                target_gap + 1e-6
            ):
                continue

            movement = math.hypot(
                cx - original_cx,
                cy - original_cy
            )

            relation_penalty = (
                _relationship_penalty(
                    sanitized,
                    room_index,
                    cx,
                    cy,
                    placed,
                    hard_pairs,
                    near_pairs
                )
            )

            # Compactness relative to LivingRoom.
            living_cx = float(
                sanitized[anchor, 0]
            )

            living_cy = float(
                sanitized[anchor, 1]
            )

            compactness = math.hypot(
                cx - living_cx,
                cy - living_cy
            )

            score = (
                relation_penalty
                + movement
                + 0.10 * compactness
            )

            valid.append(
                (
                    score,
                    movement,
                    compactness,
                    cx,
                    cy
                )
            )

        if not valid:

            return {
                "final_layout":
                    original,
                "success":
                    False,
                "reason":
                    f"No safe placement found "
                    f"for room {room_index}",
                "failed_room":
                    room_index,
                "moves":
                    moves,
                "order":
                    order
            }

        valid.sort()

        _, _, _, best_cx, best_cy = (
            valid[0]
        )

        old_cx = float(
            sanitized[room_index, 0]
        )

        old_cy = float(
            sanitized[room_index, 1]
        )

        sanitized[
            room_index, 0
        ] = best_cx

        sanitized[
            room_index, 1
        ] = best_cy

        moves.append({
            "room":
                room_index,
            "from":
                (old_cx, old_cy),
            "to":
                (best_cx, best_cy),
            "distance":
                math.hypot(
                    best_cx - old_cx,
                    best_cy - old_cy
                )
        })

        placed.append(
            room_index
        )

    # ========================================================
    # FINAL VALIDATION
    # ========================================================

    overlaps = _overlap_pairs(
        sanitized,
        room_mask
    )

    comps = _components(
        sanitized,
        room_mask,
        visual_threshold
    )

    boundary_failures = []

    for i in _active(room_mask):

        cx = float(
            sanitized[i, 0]
        )

        cy = float(
            sanitized[i, 1]
        )

        if not _inside(
            sanitized,
            i,
            cx,
            cy
        ):
            boundary_failures.append(i)

    # Hard relationship validation
    hard_failures = []

    for a, b in hard_pairs:

        g = _gap(
            _box(sanitized, a),
            _box(sanitized, b)
        )

        if g > 0.002001:

            hard_failures.append({
                "pair":
                    (a, b),
                "gap":
                    g
            })

    success = (
        len(overlaps) == 0
        and len(comps) == 1
        and len(boundary_failures) == 0
        and len(hard_failures) == 0
    )

    return {
        "final_layout":
            sanitized,
        "success":
            success,
        "moves":
            moves,
        "order":
            order,
        "overlap_failures":
            overlaps,
        "component_count":
            len(comps),
        "components":
            comps,
        "boundary_failures":
            boundary_failures,
        "hard_relationship_failures":
            hard_failures
    }
