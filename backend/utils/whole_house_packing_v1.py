
import torch


# ============================================================
# WHOLE HOUSE PACKING V1
#
# Purpose:
#   Pull disconnected room components together BEFORE V4.
#
# Important:
#   - does NOT change room size
#   - does NOT change room type
#   - does NOT change orientation/type vectors
#   - moves complete connected components together
#   - prevents new room overlaps
#   - keeps rooms inside normalized [0,1] boundary
# ============================================================


def _box(layout, i):
    """Return x1,y1,x2,y2 for room i."""

    cx = float(layout[i, 0])
    cy = float(layout[i, 1])
    w  = float(layout[i, 2])
    h  = float(layout[i, 3])

    return (
        cx - w / 2.0,
        cy - h / 2.0,
        cx + w / 2.0,
        cy + h / 2.0,
    )


def _gap_between_boxes(a, b):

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

    return (dx * dx + dy * dy) ** 0.5


def _strict_overlap(a, b, eps=1e-9):

    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b

    overlap_x = (
        min(ax2, bx2) -
        max(ax1, bx1)
    )

    overlap_y = (
        min(ay2, by2) -
        max(ay1, by1)
    )

    return (
        overlap_x > eps and
        overlap_y > eps
    )


def _active_indices(mask):

    return [
        i
        for i in range(len(mask))
        if float(mask[i]) > 0.5
    ]


def _build_components(
    layout,
    mask,
    connection_threshold
):

    active = _active_indices(mask)

    graph = {
        i: []
        for i in active
    }

    for p, i in enumerate(active):

        bi = _box(layout, i)

        for j in active[p + 1:]:

            bj = _box(layout, j)

            gap = _gap_between_boxes(
                bi,
                bj
            )

            if gap <= connection_threshold:

                graph[i].append(j)
                graph[j].append(i)

    visited = set()
    components = []

    for start in active:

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

        components.append(
            sorted(component)
        )

    return components


def _component_center(layout, component):

    xs = [
        float(layout[i, 0])
        for i in component
    ]

    ys = [
        float(layout[i, 1])
        for i in component
    ]

    return (
        sum(xs) / len(xs),
        sum(ys) / len(ys)
    )


def _translation_inside(
    layout,
    component,
    dx,
    dy
):

    for i in component:

        cx = float(layout[i, 0]) + dx
        cy = float(layout[i, 1]) + dy

        w = float(layout[i, 2])
        h = float(layout[i, 3])

        if cx - w / 2.0 < 0.0:
            return False

        if cx + w / 2.0 > 1.0:
            return False

        if cy - h / 2.0 < 0.0:
            return False

        if cy + h / 2.0 > 1.0:
            return False

    return True


def _translated_box(
    layout,
    i,
    dx,
    dy
):

    cx = float(layout[i, 0]) + dx
    cy = float(layout[i, 1]) + dy

    w = float(layout[i, 2])
    h = float(layout[i, 3])

    return (
        cx - w / 2.0,
        cy - h / 2.0,
        cx + w / 2.0,
        cy + h / 2.0,
    )


def _translation_has_overlap(
    layout,
    moving_component,
    fixed_rooms,
    dx,
    dy
):

    for i in moving_component:

        moved_box = _translated_box(
            layout,
            i,
            dx,
            dy
        )

        for j in fixed_rooms:

            fixed_box = _box(
                layout,
                j
            )

            if _strict_overlap(
                moved_box,
                fixed_box
            ):
                return True

    return False


def _minimum_gap_after_translation(
    layout,
    moving_component,
    fixed_rooms,
    dx,
    dy
):

    best = float("inf")

    for i in moving_component:

        bi = _translated_box(
            layout,
            i,
            dx,
            dy
        )

        for j in fixed_rooms:

            bj = _box(
                layout,
                j
            )

            gap = _gap_between_boxes(
                bi,
                bj
            )

            best = min(
                best,
                gap
            )

    return best


def _candidate_translations(
    layout,
    moving_component,
    fixed_rooms,
    target_gap
):

    candidates = []

    # --------------------------------------------------------
    # Generate translations by aligning a moving room
    # against each side of a fixed room.
    # --------------------------------------------------------

    for i in moving_component:

        mi = _box(layout, i)

        mix1, miy1, mix2, miy2 = mi

        micx = (
            mix1 + mix2
        ) / 2.0

        micy = (
            miy1 + miy2
        ) / 2.0

        for j in fixed_rooms:

            fj = _box(layout, j)

            fjx1, fjy1, fjx2, fjy2 = fj

            fjcx = (
                fjx1 + fjx2
            ) / 2.0

            fjcy = (
                fjy1 + fjy2
            ) / 2.0

            # Moving component to LEFT
            dx = (
                fjx1 -
                target_gap -
                mix2
            )

            dy = (
                fjcy -
                micy
            )

            candidates.append(
                (dx, dy)
            )

            # Moving component to RIGHT
            dx = (
                fjx2 +
                target_gap -
                mix1
            )

            dy = (
                fjcy -
                micy
            )

            candidates.append(
                (dx, dy)
            )

            # Moving component ABOVE
            dx = (
                fjcx -
                micx
            )

            dy = (
                fjy1 -
                target_gap -
                miy2
            )

            candidates.append(
                (dx, dy)
            )

            # Moving component BELOW
            dx = (
                fjcx -
                micx
            )

            dy = (
                fjy2 +
                target_gap -
                miy1
            )

            candidates.append(
                (dx, dy)
            )

    return candidates


def _find_best_translation(
    layout,
    moving_component,
    fixed_rooms,
    target_gap
):

    candidates = _candidate_translations(
        layout,
        moving_component,
        fixed_rooms,
        target_gap
    )

    valid = []

    for dx, dy in candidates:

        if not _translation_inside(
            layout,
            moving_component,
            dx,
            dy
        ):
            continue

        if _translation_has_overlap(
            layout,
            moving_component,
            fixed_rooms,
            dx,
            dy
        ):
            continue

        resulting_gap = (
            _minimum_gap_after_translation(
                layout,
                moving_component,
                fixed_rooms,
                dx,
                dy
            )
        )

        # Candidate must actually attach
        # to the already packed house.
        if resulting_gap > (
            target_gap + 1e-6
        ):
            continue

        distance = (
            dx * dx +
            dy * dy
        ) ** 0.5

        valid.append(
            (
                distance,
                resulting_gap,
                abs(dx) + abs(dy),
                dx,
                dy
            )
        )

    if not valid:
        return None

    valid.sort()

    _, resulting_gap, _, dx, dy = valid[0]

    return {
        "dx": dx,
        "dy": dy,
        "resulting_gap": resulting_gap
    }


def pack_whole_house_v1(
    final_layout,
    room_mask,
    target_gap=0.004,
    connection_threshold=0.020001,
    max_passes=20
):

    """
    Pack disconnected room components into one compact house.

    final_layout:
        single house tensor [max_rooms, 14]

    room_mask:
        single house tensor [max_rooms]

    Returns dictionary containing packed layout and diagnostics.
    """

    if final_layout.ndim != 2:
        raise ValueError(
            "final_layout must have shape "
            "[max_rooms, 14]."
        )

    if room_mask.ndim != 1:
        raise ValueError(
            "room_mask must have shape "
            "[max_rooms]."
        )

    packed = final_layout.clone()

    initial_components = _build_components(
        packed,
        room_mask,
        connection_threshold
    )

    moves = []

    # Already one connected house.
    if len(initial_components) <= 1:

        return {
            "final_layout": packed,
            "moves": moves,
            "initial_component_count":
                len(initial_components),
            "final_component_count":
                len(initial_components),
            "success": True
        }

    for pass_index in range(max_passes):

        components = _build_components(
            packed,
            room_mask,
            connection_threshold
        )

        if len(components) <= 1:
            break

        # ----------------------------------------------------
        # MAIN COMPONENT:
        # Prefer the component containing LivingRoom slot
        # if slot 0 is active. In your canonical generated
        # specs LivingRoom is slot 0.
        # Otherwise choose largest component.
        # ----------------------------------------------------

        main_component = None

        if (
            len(room_mask) > 0 and
            float(room_mask[0]) > 0.5
        ):

            for component in components:

                if 0 in component:

                    main_component = component
                    break

        if main_component is None:

            main_component = max(
                components,
                key=lambda c: len(c)
            )

        fixed_rooms = list(
            main_component
        )

        other_components = [
            c for c in components
            if c != main_component
        ]

        # Closest components first.
        main_center = _component_center(
            packed,
            main_component
        )

        def component_distance(comp):

            cc = _component_center(
                packed,
                comp
            )

            return (
                (cc[0] - main_center[0]) ** 2 +
                (cc[1] - main_center[1]) ** 2
            ) ** 0.5

        other_components.sort(
            key=component_distance
        )

        moved_something = False

        for component in other_components:

            result = _find_best_translation(
                packed,
                component,
                fixed_rooms,
                target_gap
            )

            if result is None:
                continue

            dx = result["dx"]
            dy = result["dy"]

            before = {
                i: (
                    float(packed[i, 0]),
                    float(packed[i, 1])
                )
                for i in component
            }

            for i in component:

                packed[i, 0] += dx
                packed[i, 1] += dy

            after = {
                i: (
                    float(packed[i, 0]),
                    float(packed[i, 1])
                )
                for i in component
            }

            moves.append({
                "pass": pass_index + 1,
                "component": list(component),
                "dx": dx,
                "dy": dy,
                "before": before,
                "after": after
            })

            moved_something = True

            # Recompute components after each successful move.
            break

        if not moved_something:
            break

    final_components = _build_components(
        packed,
        room_mask,
        connection_threshold
    )

    # --------------------------------------------------------
    # Final safety checks
    # --------------------------------------------------------

    active = _active_indices(
        room_mask
    )

    boundary_failures = []

    for i in active:

        x1, y1, x2, y2 = _box(
            packed,
            i
        )

        if (
            x1 < -1e-8 or
            y1 < -1e-8 or
            x2 > 1.0 + 1e-8 or
            y2 > 1.0 + 1e-8
        ):
            boundary_failures.append(i)

    overlap_failures = []

    for p, i in enumerate(active):

        for j in active[p + 1:]:

            if _strict_overlap(
                _box(packed, i),
                _box(packed, j)
            ):
                overlap_failures.append(
                    (i, j)
                )

    success = (
        len(final_components) == 1 and
        len(boundary_failures) == 0 and
        len(overlap_failures) == 0
    )

    return {
        "final_layout": packed,
        "moves": moves,
        "initial_component_count":
            len(initial_components),
        "final_component_count":
            len(final_components),
        "boundary_failures":
            boundary_failures,
        "overlap_failures":
            overlap_failures,
        "success": success
    }
