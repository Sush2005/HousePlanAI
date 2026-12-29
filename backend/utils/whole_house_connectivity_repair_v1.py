from __future__ import annotations

from collections import deque

import torch


EPS = 1e-8


# ============================================================
# BASIC ROOM / GEOMETRY HELPERS
# ============================================================

def _room_map(slot_to_room):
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


def _bounds(layout, slot):
    cx = float(layout[slot, 0])
    cy = float(layout[slot, 1])

    w = float(layout[slot, 2])
    h = float(layout[slot, 3])

    return {
        "cx": cx,
        "cy": cy,
        "w": w,
        "h": h,

        "left": cx - w / 2.0,
        "right": cx + w / 2.0,

        "top": cy - h / 2.0,
        "bottom": cy + h / 2.0,
    }


def _shared_wall(
    a,
    b,
    tolerance=1e-4,
):
    # --------------------------------------------------------
    # Vertical shared wall
    # --------------------------------------------------------

    vertical_touch = (
        abs(
            a["right"]
            - b["left"]
        )
        <= tolerance

        or

        abs(
            b["right"]
            - a["left"]
        )
        <= tolerance
    )

    vertical_overlap = (
        min(
            a["bottom"],
            b["bottom"],
        )
        -
        max(
            a["top"],
            b["top"],
        )
    )

    if (
        vertical_touch
        and
        vertical_overlap > tolerance
    ):
        return True

    # --------------------------------------------------------
    # Horizontal shared wall
    # --------------------------------------------------------

    horizontal_touch = (
        abs(
            a["bottom"]
            - b["top"]
        )
        <= tolerance

        or

        abs(
            b["bottom"]
            - a["top"]
        )
        <= tolerance
    )

    horizontal_overlap = (
        min(
            a["right"],
            b["right"],
        )
        -
        max(
            a["left"],
            b["left"],
        )
    )

    if (
        horizontal_touch
        and
        horizontal_overlap > tolerance
    ):
        return True

    return False


def _overlap_area(a, b):
    overlap_x = max(
        0.0,
        min(
            a["right"],
            b["right"],
        )
        -
        max(
            a["left"],
            b["left"],
        ),
    )

    overlap_y = max(
        0.0,
        min(
            a["bottom"],
            b["bottom"],
        )
        -
        max(
            a["top"],
            b["top"],
        ),
    )

    return (
        overlap_x
        * overlap_y
    )


def _edge_gap(a, b):
    """
    Minimum rectangular edge-to-edge gap.

    0 means the rectangles touch or overlap.
    """

    dx = max(
        a["left"] - b["right"],
        b["left"] - a["right"],
        0.0,
    )

    dy = max(
        a["top"] - b["bottom"],
        b["top"] - a["bottom"],
        0.0,
    )

    return (
        dx ** 2
        + dy ** 2
    ) ** 0.5


# ============================================================
# SHARED-WALL GRAPH
# ============================================================

def _build_graph(
    layout,
    room_map,
    active_ids,
):
    graph = {
        room_id: set()
        for room_id
        in active_ids
    }

    ids = list(active_ids)

    for i in range(len(ids)):

        room_a = ids[i]

        box_a = _bounds(
            layout,
            room_map[
                room_a
            ]["slot"],
        )

        for j in range(
            i + 1,
            len(ids),
        ):
            room_b = ids[j]

            box_b = _bounds(
                layout,
                room_map[
                    room_b
                ]["slot"],
            )

            if _shared_wall(
                box_a,
                box_b,
            ):
                graph[
                    room_a
                ].add(
                    room_b
                )

                graph[
                    room_b
                ].add(
                    room_a
                )

    return graph


def _connected_components(graph):
    components = []
    visited = set()

    for start in graph:

        if start in visited:
            continue

        component = set()

        queue = deque(
            [start]
        )

        while queue:

            node = queue.popleft()

            if node in visited:
                continue

            visited.add(node)

            component.add(node)

            for neighbour in graph[node]:

                if neighbour not in visited:
                    queue.append(
                        neighbour
                    )

        components.append(
            component
        )

    return components


def _find_component(
    components,
    room_id,
):
    for component in components:

        if room_id in component:
            return component

    return set()


# ============================================================
# COMPONENT GEOMETRY
# ============================================================

def _component_bounds(
    layout,
    room_map,
    component,
):
    boxes = [
        _bounds(
            layout,
            room_map[
                room_id
            ]["slot"],
        )
        for room_id
        in component
    ]

    return {
        "left": min(
            box["left"]
            for box in boxes
        ),

        "right": max(
            box["right"]
            for box in boxes
        ),

        "top": min(
            box["top"]
            for box in boxes
        ),

        "bottom": max(
            box["bottom"]
            for box in boxes
        ),
    }


def _translate_component(
    layout,
    room_map,
    component,
    dx,
    dy,
):
    for room_id in component:

        slot = room_map[
            room_id
        ]["slot"]

        layout[
            slot,
            0
        ] += dx

        layout[
            slot,
            1
        ] += dy


def _save_component_positions(
    layout,
    room_map,
    component,
):
    positions = {}

    for room_id in component:

        slot = room_map[
            room_id
        ]["slot"]

        positions[
            room_id
        ] = (
            float(
                layout[
                    slot,
                    0
                ]
            ),
            float(
                layout[
                    slot,
                    1
                ]
            ),
        )

    return positions


def _restore_component_positions(
    layout,
    room_map,
    positions,
):
    for room_id, (
        cx,
        cy,
    ) in positions.items():

        slot = room_map[
            room_id
        ]["slot"]

        layout[
            slot,
            0
        ] = cx

        layout[
            slot,
            1
        ] = cy


def _component_inside_plot(
    layout,
    room_map,
    component,
    margin=0.01,
):
    bounds = _component_bounds(
        layout,
        room_map,
        component,
    )

    return (
        bounds["left"]
        >= margin - EPS

        and

        bounds["right"]
        <= 1.0 - margin + EPS

        and

        bounds["top"]
        >= margin - EPS

        and

        bounds["bottom"]
        <= 1.0 - margin + EPS
    )


def _component_collision(
    layout,
    room_map,
    moving_component,
    active_ids,
):
    for moving_id in moving_component:

        moving_box = _bounds(
            layout,
            room_map[
                moving_id
            ]["slot"],
        )

        for other_id in active_ids:

            if (
                other_id
                in moving_component
            ):
                continue

            other_box = _bounds(
                layout,
                room_map[
                    other_id
                ]["slot"],
            )

            area = _overlap_area(
                moving_box,
                other_box,
            )

            if area > EPS:
                return True

    return False


# ============================================================
# CANDIDATE TRANSLATIONS
# ============================================================

def _candidate_translations(
    moving_bounds,
    anchor_box,
):
    """
    Generate rigid translations that place the moving
    component against one side of the anchor room.
    """

    moving_width = (
        moving_bounds["right"]
        -
        moving_bounds["left"]
    )

    moving_height = (
        moving_bounds["bottom"]
        -
        moving_bounds["top"]
    )

    moving_cx = (
        moving_bounds["left"]
        +
        moving_bounds["right"]
    ) / 2.0

    moving_cy = (
        moving_bounds["top"]
        +
        moving_bounds["bottom"]
    ) / 2.0

    anchor_cx = anchor_box["cx"]
    anchor_cy = anchor_box["cy"]

    candidates = []

    # ========================================================
    # LEFT OF ANCHOR
    # ========================================================

    target_right = (
        anchor_box["left"]
    )

    dx = (
        target_right
        -
        moving_bounds["right"]
    )

    vertical_targets = [
        anchor_cy,

        anchor_box["top"]
        +
        moving_height / 2.0,

        anchor_box["bottom"]
        -
        moving_height / 2.0,
    ]

    for target_cy in vertical_targets:

        dy = (
            target_cy
            -
            moving_cy
        )

        candidates.append(
            (
                "left",
                dx,
                dy,
            )
        )

    # ========================================================
    # RIGHT OF ANCHOR
    # ========================================================

    target_left = (
        anchor_box["right"]
    )

    dx = (
        target_left
        -
        moving_bounds["left"]
    )

    for target_cy in vertical_targets:

        dy = (
            target_cy
            -
            moving_cy
        )

        candidates.append(
            (
                "right",
                dx,
                dy,
            )
        )

    # ========================================================
    # ABOVE ANCHOR
    # ========================================================

    target_bottom = (
        anchor_box["top"]
    )

    dy = (
        target_bottom
        -
        moving_bounds["bottom"]
    )

    horizontal_targets = [
        anchor_cx,

        anchor_box["left"]
        +
        moving_width / 2.0,

        anchor_box["right"]
        -
        moving_width / 2.0,
    ]

    for target_cx in horizontal_targets:

        dx = (
            target_cx
            -
            moving_cx
        )

        candidates.append(
            (
                "top",
                dx,
                dy,
            )
        )

    # ========================================================
    # BELOW ANCHOR
    # ========================================================

    target_top = (
        anchor_box["bottom"]
    )

    dy = (
        target_top
        -
        moving_bounds["top"]
    )

    for target_cx in horizontal_targets:

        dx = (
            target_cx
            -
            moving_cx
        )

        candidates.append(
            (
                "bottom",
                dx,
                dy,
            )
        )

    return candidates


# ============================================================
# COMPONENT TOUCH CHECK
# ============================================================

def _component_touches_main(
    layout,
    room_map,
    moving_component,
    main_component,
):
    for moving_id in moving_component:

        moving_box = _bounds(
            layout,
            room_map[
                moving_id
            ]["slot"],
        )

        for main_id in main_component:

            main_box = _bounds(
                layout,
                room_map[
                    main_id
                ]["slot"],
            )

            if _shared_wall(
                moving_box,
                main_box,
            ):
                return (
                    True,
                    moving_id,
                    main_id,
                )

    return (
        False,
        None,
        None,
    )


# ============================================================
# PROTECTED RELATIONSHIP HELPERS
# ============================================================

def _protected_anchors_for_component(
    moving_component,
    main_component,
    protected_relationships,
):
    """
    Find protected relationship partners that are already
    inside the Living/main component.

    Example:

        moving = {kitchen_1}
        main contains dining_1
        dining_1 near kitchen_1

    Result:

        dining_1 becomes the protected anchor for kitchen_1.
    """

    moving_component = set(
        moving_component
    )

    main_component = set(
        main_component
    )

    anchors = []

    for rel in protected_relationships:

        room_a = rel["room_a"]
        room_b = rel["room_b"]
        relation = rel["relation"]

        if (
            room_a in moving_component
            and
            room_b in main_component
        ):
            anchors.append({
                "moving_room": room_a,
                "anchor_room": room_b,
                "relation": relation,
            })

        elif (
            room_b in moving_component
            and
            room_a in main_component
        ):
            anchors.append({
                "moving_room": room_b,
                "anchor_room": room_a,
                "relation": relation,
            })

    return anchors


def _protected_relationships_satisfied(
    layout,
    room_map,
    moving_component,
    main_component,
    protected_relationships,
    near_threshold=0.12,
):
    """
    Validate all protected relationships crossing from the
    moving component into the main component.

    access / connected:
        require shared wall.

    near:
        require edge gap <= near_threshold.
    """

    moving_component = set(
        moving_component
    )

    main_component = set(
        main_component
    )

    checks = []

    for rel in protected_relationships:

        room_a = rel["room_a"]
        room_b = rel["room_b"]
        relation = rel["relation"]

        crossing = (
            (
                room_a in moving_component
                and
                room_b in main_component
            )
            or
            (
                room_b in moving_component
                and
                room_a in main_component
            )
        )

        if not crossing:
            continue

        box_a = _bounds(
            layout,
            room_map[
                room_a
            ]["slot"],
        )

        box_b = _bounds(
            layout,
            room_map[
                room_b
            ]["slot"],
        )

        if relation in {
            "access",
            "connected",
            "attached_to",
        }:
            passed = _shared_wall(
                box_a,
                box_b,
            )

        elif relation == "near":
            passed = (
                _edge_gap(
                    box_a,
                    box_b,
                )
                <= near_threshold
            )

        else:
            passed = True

        checks.append({
            "room_a": room_a,
            "room_b": room_b,
            "relation": relation,
            "passed": passed,
        })

    return (
        all(
            check["passed"]
            for check in checks
        )
        if checks
        else True
    )


# ============================================================
# TRY TO ATTACH ONE COMPONENT
# ============================================================

def _attach_component(
    layout,
    room_map,
    moving_component,
    main_component,
    active_ids,
    protected_relationships=None,
    preferred_anchor_ids=None,
    near_threshold=0.12,
):
    """
    Move a complete component as one rigid body.

    V1.2:
    If a disconnected component has a protected relationship
    with a room already in the main Living component, that
    semantic partner is tried as the anchor first.

    Example:

        dining_1 --near--> kitchen_1

    If kitchen_1 is disconnected while dining_1 is already
    connected, kitchen_1 is attached around dining_1 instead
    of an unrelated Living/Balcony/CommonRoom.

    Width, height, orientation and room type are unchanged.
    """

    moving_component = set(
        moving_component
    )

    main_component = set(
        main_component
    )

    protected_relationships = (
        protected_relationships
        or []
    )

    preferred_anchor_ids = (
        preferred_anchor_ids
        or []
    )

    original_positions = (
        _save_component_positions(
            layout,
            room_map,
            moving_component,
        )
    )

    moving_bounds = (
        _component_bounds(
            layout,
            room_map,
            moving_component,
        )
    )

    valid_candidates = []

    # --------------------------------------------------------
    # Anchor order:
    # 1. semantic/protected anchors
    # 2. every other room in main component
    # --------------------------------------------------------

    preferred = [
        room_id
        for room_id
        in preferred_anchor_ids
        if room_id in main_component
    ]

    fallback = [
        room_id
        for room_id
        in main_component
        if room_id not in preferred
    ]

    anchor_order = (
        preferred
        +
        fallback
    )

    for anchor_id in anchor_order:

        anchor_slot = room_map[
            anchor_id
        ]["slot"]

        anchor_box = _bounds(
            layout,
            anchor_slot,
        )

        translations = (
            _candidate_translations(
                moving_bounds,
                anchor_box,
            )
        )

        for (
            side,
            dx,
            dy,
        ) in translations:

            _restore_component_positions(
                layout,
                room_map,
                original_positions,
            )

            _translate_component(
                layout,
                room_map,
                moving_component,
                dx,
                dy,
            )

            # -----------------------------------------------
            # Must stay inside plot.
            # -----------------------------------------------

            if not _component_inside_plot(
                layout,
                room_map,
                moving_component,
                margin=0.01,
            ):
                continue

            # -----------------------------------------------
            # Must not overlap existing rooms.
            # -----------------------------------------------

            if _component_collision(
                layout,
                room_map,
                moving_component,
                active_ids,
            ):
                continue

            # -----------------------------------------------
            # Must connect to the main house.
            # -----------------------------------------------

            (
                touched,
                moving_room,
                main_room,
            ) = _component_touches_main(
                layout,
                room_map,
                moving_component,
                main_component,
            )

            if not touched:
                continue

            # -----------------------------------------------
            # IMPORTANT:
            # Protected relationships crossing into the main
            # component must remain satisfied.
            # -----------------------------------------------

            protected_ok = (
                _protected_relationships_satisfied(
                    layout,
                    room_map,
                    moving_component,
                    main_component,
                    protected_relationships,
                    near_threshold=
                        near_threshold,
                )
            )

            if not protected_ok:
                continue

            movement = (
                abs(dx)
                +
                abs(dy)
            )

            preferred_anchor = (
                anchor_id
                in preferred
            )

            valid_candidates.append({
                "movement":
                    movement,

                "dx":
                    dx,

                "dy":
                    dy,

                "side":
                    side,

                "anchor":
                    anchor_id,

                "moving_room":
                    moving_room,

                "main_room":
                    main_room,

                "preferred_anchor":
                    preferred_anchor,
            })

    # --------------------------------------------------------
    # Restore before selecting best candidate.
    # --------------------------------------------------------

    _restore_component_positions(
        layout,
        room_map,
        original_positions,
    )

    if not valid_candidates:

        return {
            "success":
                False,

            "reason":
                "no collision-free shared-wall "
                "attachment satisfying protected "
                "relationships found",
        }

    # --------------------------------------------------------
    # Preferred semantic anchor always wins when a valid
    # candidate exists there.
    #
    # Then choose minimum movement.
    # --------------------------------------------------------

    valid_candidates.sort(
        key=lambda item: (
            0
            if item[
                "preferred_anchor"
            ]
            else 1,

            item[
                "movement"
            ],
        )
    )

    best = (
        valid_candidates[0]
    )

    _translate_component(
        layout,
        room_map,
        moving_component,
        best["dx"],
        best["dy"],
    )

    return {
        "success":
            True,

        "dx":
            best["dx"],

        "dy":
            best["dy"],

        "side":
            best["side"],

        "anchor":
            best["anchor"],

        "moving_room":
            best["moving_room"],

        "main_room":
            best["main_room"],

        "movement":
            best["movement"],

        "preferred_anchor":
            best[
                "preferred_anchor"
            ],
    }


# ============================================================
# MAIN PUBLIC FUNCTION
# ============================================================

def repair_whole_house_connectivity_v1(
    final_geometry,
    room_mask,
    slot_to_room,
    complete_spec=None,
    max_iterations=12,
):
    """
    Repair whole-house shared-wall connectivity.

    V1.2 BEHAVIOUR
    ----------------

    Explicit user relationships are protected:

        near
        access
        connected

    attached_to relationships are also protected.

    Two cases are handled:

    CASE A
    ------
    Both protected rooms are outside the main Living
    component.

    Example:

        MasterRoom + attached Bathroom

    They move together as a rigid component.

    CASE B
    ------
    One protected room is already in the main Living
    component.

    Example:

        DiningRoom already connected
        Kitchen disconnected
        DiningRoom --near--> Kitchen

    We do NOT move DiningRoom.

    Instead, DiningRoom becomes the protected anchor for
    Kitchen. Kitchen is attached to the house around Dining
    while preserving the requested near relationship.

    This prevents connectivity repair from destroying
    user-requested semantic relationships.
    """

    # ========================================================
    # INPUT VALIDATION
    # ========================================================

    if final_geometry.ndim != 3:

        raise ValueError(
            "final_geometry must have "
            "shape [B, N, 14]"
        )

    if final_geometry.shape[0] != 1:

        raise ValueError(
            "V1 currently expects "
            "batch size 1"
        )

    if room_mask.ndim != 2:

        raise ValueError(
            "room_mask must have "
            "shape [B, N]"
        )

    if room_mask.shape[0] != 1:

        raise ValueError(
            "V1 currently expects "
            "room_mask batch size 1"
        )

    repaired = (
        final_geometry.clone()
    )

    layout = (
        repaired[0]
    )

    room_map = (
        _room_map(
            slot_to_room
        )
    )

    # ========================================================
    # ACTIVE ROOMS
    # ========================================================

    active_ids = []

    for (
        room_id,
        info,
    ) in room_map.items():

        slot = info[
            "slot"
        ]

        if bool(
            room_mask[
                0,
                slot
            ]
        ):
            active_ids.append(
                room_id
            )

    active_ids = list(
        active_ids
    )

    # ========================================================
    # FIND LIVING ROOM
    # ========================================================

    living_ids = [
        room_id

        for (
            room_id,
            info,
        ) in room_map.items()

        if (
            info.get("type")
            == "LivingRoom"

            and

            room_id
            in active_ids
        )
    ]

    if len(living_ids) != 1:

        return {
            "final_geometry":
                repaired,

            "success":
                False,

            "records":
                [],

            "failures": [
                {
                    "reason":
                        "exactly one active "
                        "LivingRoom required"
                }
            ],

            "components_before":
                [],

            "components_after":
                [],

            "disconnected_rooms":
                active_ids,

            "protected_relationships":
                [],

            "shared_wall_graph":
                {},
        }

    living_id = (
        living_ids[0]
    )

    # ========================================================
    # PROTECTED USER RELATIONSHIPS
    # ========================================================

    protected_relationships = []

    if complete_spec is not None:

        for relation_record in (
            complete_spec.get(
                "relationships",
                []
            )
        ):
            relation = (
                relation_record.get(
                    "relation"
                )
            )

            room_a = (
                relation_record.get(
                    "room_a"
                )
            )

            room_b = (
                relation_record.get(
                    "room_b"
                )
            )

            if room_a is None:
                continue

            if room_b is None:
                continue

            if (
                room_a
                not in active_ids
            ):
                continue

            if (
                room_b
                not in active_ids
            ):
                continue

            if relation in {
                "near",
                "access",
                "connected",
            }:
                protected_relationships.append({
                    "room_a":
                        room_a,

                    "room_b":
                        room_b,

                    "relation":
                        relation,
                })

    # --------------------------------------------------------
    # attached_to relationships are also protected.
    # --------------------------------------------------------

    for (
        room_id,
        info,
    ) in room_map.items():

        if room_id not in active_ids:
            continue

        attached_to = (
            info.get(
                "attached_to"
            )
        )

        if (
            attached_to is not None
            and
            attached_to in active_ids
        ):
            duplicate = any(
                {
                    rel["room_a"],
                    rel["room_b"],
                }
                ==
                {
                    room_id,
                    attached_to,
                }

                for rel
                in protected_relationships
            )

            if not duplicate:

                protected_relationships.append({
                    "room_a":
                        room_id,

                    "room_b":
                        attached_to,

                    "relation":
                        "attached_to",
                })

    # ========================================================
    # PROTECTED COMPONENT EXPANSION
    # ========================================================

    def expand_protected_component(
        component
    ):
        expanded = set(
            component
        )

        changed = True

        while changed:

            changed = False

            for rel in (
                protected_relationships
            ):
                room_a = (
                    rel["room_a"]
                )

                room_b = (
                    rel["room_b"]
                )

                if (
                    room_a in expanded
                    and
                    room_b not in expanded
                ):
                    expanded.add(
                        room_b
                    )

                    changed = True

                elif (
                    room_b in expanded
                    and
                    room_a not in expanded
                ):
                    expanded.add(
                        room_a
                    )

                    changed = True

        return expanded

    # ========================================================
    # INITIAL GRAPH
    # ========================================================

    initial_graph = (
        _build_graph(
            layout,
            room_map,
            active_ids,
        )
    )

    initial_components = (
        _connected_components(
            initial_graph
        )
    )

    components_before = [
        sorted(
            list(
                component
            )
        )

        for component
        in initial_components
    ]

    records = []
    failures = []

    # ========================================================
    # ITERATIVE REPAIR
    # ========================================================

    for iteration in range(
        max_iterations
    ):
        graph = (
            _build_graph(
                layout,
                room_map,
                active_ids,
            )
        )

        components = (
            _connected_components(
                graph
            )
        )

        main_component = (
            _find_component(
                components,
                living_id,
            )
        )

        disconnected = [
            component

            for component
            in components

            if component
            != main_component
        ]

        # ----------------------------------------------------
        # Everything connected.
        # ----------------------------------------------------

        if not disconnected:
            break

        # ----------------------------------------------------
        # Smaller components first.
        # ----------------------------------------------------

        disconnected.sort(
            key=lambda component:
                len(component)
        )

        attached_any = False

        # ====================================================
        # TRY EACH DISCONNECTED COMPONENT
        # ====================================================

        for component in disconnected:

            original_component = set(
                component
            )

            protected_component = (
                expand_protected_component(
                    original_component
                )
            )

            protected_main_rooms = (
                protected_component
                &
                main_component
            )

            # =================================================
            # CASE B:
            # Protected partner already belongs to main house.
            # Keep main house fixed and use partner as anchor.
            # =================================================

            if protected_main_rooms:

                moving_component = (
                    original_component
                )

                protected_expansion = (
                    set()
                )

                expansion_skipped = True

                protected_anchor_records = (
                    _protected_anchors_for_component(
                        moving_component,
                        main_component,
                        protected_relationships,
                    )
                )

                preferred_anchor_ids = []

                for item in (
                    protected_anchor_records
                ):
                    anchor_room = (
                        item[
                            "anchor_room"
                        ]
                    )

                    if (
                        anchor_room
                        not in preferred_anchor_ids
                    ):
                        preferred_anchor_ids.append(
                            anchor_room
                        )

            # =================================================
            # CASE A:
            # Protected rooms are all outside main house.
            # Move them together.
            # =================================================

            else:

                moving_component = (
                    protected_component
                )

                protected_expansion = (
                    moving_component
                    -
                    original_component
                )

                expansion_skipped = False

                protected_anchor_records = []

                preferred_anchor_ids = []

            # ------------------------------------------------
            # Try rigid component attachment.
            # ------------------------------------------------

            result = (
                _attach_component(
                    layout=
                        layout,

                    room_map=
                        room_map,

                    moving_component=
                        moving_component,

                    main_component=
                        main_component,

                    active_ids=
                        active_ids,

                    protected_relationships=
                        protected_relationships,

                    preferred_anchor_ids=
                        preferred_anchor_ids,

                    near_threshold=0.12,
                )
            )

            if not result[
                "success"
            ]:
                continue

            records.append({
                "iteration":
                    iteration + 1,

                "original_component":
                    sorted(
                        list(
                            original_component
                        )
                    ),

                "component":
                    sorted(
                        list(
                            moving_component
                        )
                    ),

                "protected_expansion":
                    sorted(
                        list(
                            protected_expansion
                        )
                    ),

                "expansion_skipped":
                    expansion_skipped,

                "protected_anchors":
                    protected_anchor_records,

                "preferred_anchor_used":
                    result.get(
                        "preferred_anchor",
                        False,
                    ),

                "attached_via":
                    result[
                        "moving_room"
                    ],

                "to":
                    result[
                        "main_room"
                    ],

                "anchor":
                    result[
                        "anchor"
                    ],

                "side":
                    result[
                        "side"
                    ],

                "dx":
                    result[
                        "dx"
                    ],

                "dy":
                    result[
                        "dy"
                    ],

                "movement":
                    result[
                        "movement"
                    ],
            })

            attached_any = True

            # Rebuild graph after each successful movement.
            break

        # ====================================================
        # NOTHING COULD BE ATTACHED
        # ====================================================

        if not attached_any:

            failures.append({
                "iteration":
                    iteration + 1,

                "reason":
                    "unable to attach any "
                    "remaining disconnected component "
                    "without breaking protected "
                    "relationships",

                "remaining_components":
                    [
                        sorted(
                            list(
                                component
                            )
                        )

                        for component
                        in disconnected
                    ],
            })

            break

    # ========================================================
    # FINAL GRAPH
    # ========================================================

    final_graph = (
        _build_graph(
            layout,
            room_map,
            active_ids,
        )
    )

    final_components = (
        _connected_components(
            final_graph
        )
    )

    components_after = [
        sorted(
            list(
                component
            )
        )

        for component
        in final_components
    ]

    main_component = (
        _find_component(
            final_components,
            living_id,
        )
    )

    disconnected_rooms = [
        room_id

        for room_id
        in active_ids

        if room_id
        not in main_component
    ]

    success = (
        len(
            disconnected_rooms
        )
        == 0
    )

    if not success:

        failures.append({
            "reason":
                "whole-house connectivity "
                "not fully repaired",

            "disconnected_rooms":
                disconnected_rooms,
        })

    # ========================================================
    # RETURN
    # ========================================================

    return {
        "final_geometry":
            repaired,

        "success":
            success,

        "records":
            records,

        "failures":
            failures,

        "components_before":
            components_before,

        "components_after":
            components_after,

        "disconnected_rooms":
            disconnected_rooms,

        "protected_relationships":
            protected_relationships,

        "shared_wall_graph":
            {
                room_id:
                    sorted(
                        list(
                            neighbours
                        )
                    )

                for (
                    room_id,
                    neighbours,
                ) in final_graph.items()
            },
    }