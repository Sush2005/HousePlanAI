
import math
import torch


EPS = 1e-8


def box(layout, i, dx=0.0, dy=0.0):

    cx = float(layout[i, 0]) + dx
    cy = float(layout[i, 1]) + dy
    w  = float(layout[i, 2])
    h  = float(layout[i, 3])

    return (
        cx - w/2,
        cy - h/2,
        cx + w/2,
        cy + h/2
    )


def overlap(a, b, eps=EPS):

    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b

    ox = min(ax2, bx2) - max(ax1, bx1)
    oy = min(ay2, by2) - max(ay1, by1)

    return ox > eps and oy > eps


def gap(a, b):

    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b

    dx = max(
        bx1-ax2,
        ax1-bx2,
        0.0
    )

    dy = max(
        by1-ay2,
        ay1-by2,
        0.0
    )

    return math.hypot(dx, dy)


def active_rooms(mask):

    return [
        i for i in range(len(mask))
        if float(mask[i]) > 0.5
    ]


def overlap_pairs(layout, mask):

    active = active_rooms(mask)

    result = set()

    for p, i in enumerate(active):

        for j in active[p+1:]:

            if overlap(
                box(layout, i),
                box(layout, j)
            ):
                result.add(
                    tuple(sorted((i, j)))
                )

    return result


def components(
    layout,
    mask,
    threshold
):

    active = active_rooms(mask)

    graph = {
        i: []
        for i in active
    }

    for p, i in enumerate(active):

        for j in active[p+1:]:

            if gap(
                box(layout, i),
                box(layout, j)
            ) <= threshold:

                graph[i].append(j)
                graph[j].append(i)

    visited = set()
    result = []

    for start in active:

        if start in visited:
            continue

        stack = [start]
        visited.add(start)

        comp = []

        while stack:

            node = stack.pop()
            comp.append(node)

            for nxt in graph[node]:

                if nxt not in visited:

                    visited.add(nxt)
                    stack.append(nxt)

        result.append(
            sorted(comp)
        )

    return result


def inside_boundary(
    layout,
    component,
    dx,
    dy
):

    for i in component:

        x1, y1, x2, y2 = box(
            layout,
            i,
            dx,
            dy
        )

        if (
            x1 < -EPS or
            y1 < -EPS or
            x2 > 1.0 + EPS or
            y2 > 1.0 + EPS
        ):
            return False

    return True


def candidate_moves(
    layout,
    moving,
    fixed,
    target_gap
):

    candidates = []

    for i in moving:

        ax1, ay1, ax2, ay2 = box(
            layout,
            i
        )

        acx = (ax1 + ax2)/2
        acy = (ay1 + ay2)/2

        for j in fixed:

            bx1, by1, bx2, by2 = box(
                layout,
                j
            )

            bcx = (bx1 + bx2)/2
            bcy = (by1 + by2)/2

            # moving component left of fixed room
            candidates.append((
                bx1 - target_gap - ax2,
                bcy - acy
            ))

            # right
            candidates.append((
                bx2 + target_gap - ax1,
                bcy - acy
            ))

            # above
            candidates.append((
                bcx - acx,
                by1 - target_gap - ay2
            ))

            # below
            candidates.append((
                bcx - acx,
                by2 + target_gap - ay1
            ))

    return candidates


def apply_move(
    layout,
    component,
    dx,
    dy
):

    out = layout.clone()

    for i in component:

        out[i, 0] += dx
        out[i, 1] += dy

    return out


def find_best_move(
    layout,
    mask,
    moving,
    fixed,
    baseline_overlaps,
    target_gap
):

    candidates = candidate_moves(
        layout,
        moving,
        fixed,
        target_gap
    )

    valid = []

    for dx, dy in candidates:

        if not inside_boundary(
            layout,
            moving,
            dx,
            dy
        ):
            continue

        trial = apply_move(
            layout,
            moving,
            dx,
            dy
        )

        # ----------------------------------------
        # KEY FIX:
        # Existing overlap pairs are allowed.
        # New overlap pairs are forbidden.
        # ----------------------------------------

        trial_overlaps = overlap_pairs(
            trial,
            mask
        )

        new_overlaps = (
            trial_overlaps -
            baseline_overlaps
        )

        if new_overlaps:
            continue

        # Must physically approach fixed component.
        min_gap = min(
            gap(
                box(trial, i),
                box(trial, j)
            )
            for i in moving
            for j in fixed
        )

        if min_gap > target_gap + 1e-6:
            continue

        movement = math.hypot(
            dx,
            dy
        )

        valid.append(
            (
                movement,
                min_gap,
                abs(dx)+abs(dy),
                dx,
                dy
            )
        )

    if not valid:
        return None

    valid.sort()

    _, final_gap, _, dx, dy = valid[0]

    return {
        "dx": dx,
        "dy": dy,
        "gap": final_gap
    }


def pack_whole_house_v2(
    final_layout,
    room_mask,
    target_gap=0.001,
    visual_threshold=0.002,
    max_passes=30
):

    if final_layout.ndim != 2:
        raise ValueError(
            "Expected final_layout [rooms,14]"
        )

    if room_mask.ndim != 1:
        raise ValueError(
            "Expected room_mask [rooms]"
        )

    packed = final_layout.clone()

    # ------------------------------------------------
    # Preserve the ORIGINAL overlap state.
    # ------------------------------------------------

    original_overlaps = overlap_pairs(
        packed,
        room_mask
    )

    initial_components = components(
        packed,
        room_mask,
        visual_threshold
    )

    moves = []

    for pass_id in range(max_passes):

        comps = components(
            packed,
            room_mask,
            visual_threshold
        )

        if len(comps) <= 1:
            break

        # --------------------------------------------
        # Anchor component:
        # use LivingRoom component.
        # Canonical generated specs place Living at 0.
        # --------------------------------------------

        main = None

        for comp in comps:

            if 0 in comp:
                main = comp
                break

        if main is None:

            main = max(
                comps,
                key=len
            )

        others = [
            c for c in comps
            if c != main
        ]

        # Closest component first
        def component_distance(comp):

            best = float("inf")

            for i in comp:
                for j in main:

                    best = min(
                        best,
                        gap(
                            box(packed, i),
                            box(packed, j)
                        )
                    )

            return best

        others.sort(
            key=component_distance
        )

        changed = False

        for moving in others:

            result = find_best_move(
                packed,
                room_mask,
                moving,
                main,
                original_overlaps,
                target_gap
            )

            if result is None:
                continue

            dx = result["dx"]
            dy = result["dy"]

            packed = apply_move(
                packed,
                moving,
                dx,
                dy
            )

            moves.append({
                "pass": pass_id + 1,
                "rooms": list(moving),
                "dx": dx,
                "dy": dy,
                "distance":
                    math.hypot(dx,dy)
            })

            changed = True

            # recompute topology
            break

        if not changed:
            break

    final_components = components(
        packed,
        room_mask,
        visual_threshold
    )

    final_overlaps = overlap_pairs(
        packed,
        room_mask
    )

    new_overlaps = (
        final_overlaps -
        original_overlaps
    )

    # Boundary validation
    boundary_failures = []

    for i in active_rooms(room_mask):

        x1,y1,x2,y2 = box(
            packed,
            i
        )

        if (
            x1 < -EPS or
            y1 < -EPS or
            x2 > 1.0 + EPS or
            y2 > 1.0 + EPS
        ):
            boundary_failures.append(i)

    success = (
        len(final_components) == 1
        and len(new_overlaps) == 0
        and len(boundary_failures) == 0
    )

    return {
        "final_layout": packed,
        "initial_component_count":
            len(initial_components),
        "final_component_count":
            len(final_components),
        "moves": moves,
        "original_overlap_pairs":
            sorted(original_overlaps),
        "final_overlap_pairs":
            sorted(final_overlaps),
        "new_overlap_pairs":
            sorted(new_overlaps),
        "boundary_failures":
            boundary_failures,
        "success":
            success
    }
