
import torch
import math


def _box_edges(g):
    cx, cy, w, h = [float(x) for x in g]

    return (
        cx - w / 2.0,
        cy - h / 2.0,
        cx + w / 2.0,
        cy + h / 2.0,
    )


def _rect_gap_vector(a, b):
    """
    Return:
        Euclidean gap,
        x gap,
        y gap

    Signed direction is from rectangle A toward rectangle B.
    """

    ax1, ay1, ax2, ay2 = _box_edges(a)
    bx1, by1, bx2, by2 = _box_edges(b)

    if ax2 < bx1:
        dx = bx1 - ax2
    elif bx2 < ax1:
        dx = bx2 - ax1
    else:
        dx = 0.0

    if ay2 < by1:
        dy = by1 - ay2
    elif by2 < ay1:
        dy = by2 - ay1
    else:
        dy = 0.0

    return math.sqrt(dx * dx + dy * dy), dx, dy


def _components(layout, mask, threshold=0.02):

    ids = torch.where(
        mask.bool()
    )[0].tolist()

    graph = {
        i: set()
        for i in ids
    }

    for p in range(len(ids)):
        for q in range(p + 1, len(ids)):

            i = ids[p]
            j = ids[q]

            gap, _, _ = _rect_gap_vector(
                layout[i, 0:4],
                layout[j, 0:4]
            )

            if gap <= threshold + 1e-6:
                graph[i].add(j)
                graph[j].add(i)

    visited = set()
    comps = []

    for start in ids:

        if start in visited:
            continue

        stack = [start]
        visited.add(start)

        comp = []

        while stack:

            cur = stack.pop()
            comp.append(cur)

            for nxt in graph[cur]:

                if nxt not in visited:
                    visited.add(nxt)
                    stack.append(nxt)

        comps.append(
            sorted(comp)
        )

    comps.sort(
        key=len,
        reverse=True
    )

    return comps


def _component_bounds(
    layout,
    component
):

    x1s = []
    y1s = []
    x2s = []
    y2s = []

    for idx in component:

        x1, y1, x2, y2 = (
            _box_edges(
                layout[idx, 0:4]
            )
        )

        x1s.append(x1)
        y1s.append(y1)
        x2s.append(x2)
        y2s.append(y2)

    return (
        min(x1s),
        min(y1s),
        max(x2s),
        max(y2s),
    )


def _translation_limits(
    layout,
    component
):
    """
    Maximum legal component translation while
    keeping every rectangle inside [0,1].
    """

    x1, y1, x2, y2 = (
        _component_bounds(
            layout,
            component
        )
    )

    return (
        -x1,       # min dx
        1.0 - x2, # max dx
        -y1,       # min dy
        1.0 - y2, # max dy
    )


def connect_room_components(
    layout,
    room_mask,
    threshold=0.02,
    max_iterations=20,
):
    """
    Conservatively connect detached room components.

    Strategy
    --------
    1. Detect components using rectangle gap <= threshold.
    2. Keep the largest component fixed.
    3. Find the detached component with the closest
       room pair to the main component.
    4. Translate the WHOLE detached component toward
       that pair.
    5. Move only enough to reduce the pair gap to
       approximately threshold.
    6. Respect canvas boundaries.
    7. Repeat.

    Does NOT use:
        ground truth,
        Structural V1,
        reference adjacency,
        reference polygons.

    Semantics and room sizes are unchanged.
    """

    squeeze = False

    if layout.ndim == 2:
        layout = layout.unsqueeze(0)
        room_mask = room_mask.unsqueeze(0)
        squeeze = True

    result = layout.clone()

    batch_info = []


    for b in range(
        result.shape[0]
    ):

        house = result[b]
        mask = room_mask[b]

        initial_components = _components(
            house,
            mask,
            threshold
        )

        moves = []


        for _ in range(
            max_iterations
        ):

            comps = _components(
                house,
                mask,
                threshold
            )

            if len(comps) <= 1:
                break

            main = comps[0]

            best = None


            # Find nearest detached component
            # and nearest room pair.
            for comp in comps[1:]:

                for i in comp:

                    for j in main:

                        gap, _, _ = (
                            _rect_gap_vector(
                                house[i, 0:4],
                                house[j, 0:4]
                            )
                        )

                        if (
                            best is None
                            or gap < best["gap"]
                        ):

                            best = {
                                "component": comp,
                                "moving_room": i,
                                "main_room": j,
                                "gap": gap,
                            }


            if best is None:
                break


            comp = best["component"]
            i = best["moving_room"]
            j = best["main_room"]

            moving = house[i, 0:4]
            target = house[j, 0:4]


            # Direction between room centers.
            vx = float(
                target[0] - moving[0]
            )

            vy = float(
                target[1] - moving[1]
            )

            norm = math.sqrt(
                vx * vx + vy * vy
            )

            if norm <= 1e-12:
                break

            ux = vx / norm
            uy = vy / norm


            # Only close the amount exceeding
            # the allowed threshold.
            target_gap = max(
                0.0,
                threshold - 0.001
            )

            required = max(
                0.0,
                best["gap"] - target_gap
            )


            dx = ux * required
            dy = uy * required


            # Keep the whole component inside canvas.
            (
                min_dx,
                max_dx,
                min_dy,
                max_dy,
            ) = _translation_limits(
                house,
                comp
            )

            dx = max(
                min_dx,
                min(max_dx, dx)
            )

            dy = max(
                min_dy,
                min(max_dy, dy)
            )


            # No useful movement possible.
            if (
                abs(dx) < 1e-8
                and
                abs(dy) < 1e-8
            ):
                break


            for room_idx in comp:

                house[
                    room_idx,
                    0
                ] += dx

                house[
                    room_idx,
                    1
                ] += dy


            moves.append(
                {
                    "component":
                        list(comp),

                    "toward_room":
                        int(j),

                    "dx":
                        float(dx),

                    "dy":
                        float(dy),

                    "original_gap":
                        float(
                            best["gap"]
                        ),
                }
            )


        final_components = _components(
            house,
            mask,
            threshold
        )


        batch_info.append(
            {
                "initial_components":
                    initial_components,

                "final_components":
                    final_components,

                "moves":
                    moves,
            }
        )


    if squeeze:
        result = result.squeeze(0)

    return result, batch_info
