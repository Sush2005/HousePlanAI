
import math
import matplotlib.pyplot as plt

from matplotlib.patches import (
    Rectangle,
    Arc,
    Patch,
)


ROOM_TYPES = [
    "LivingRoom",
    "MasterRoom",
    "Kitchen",
    "Bathroom",
    "CommonRoom",
    "Balcony",
    "DiningRoom",
    "Storage",
]


ROOM_DISPLAY_NAMES = {
    "LivingRoom": "LIVING ROOM",
    "MasterRoom": "MASTER ROOM",
    "Kitchen": "KITCHEN",
    "Bathroom": "BATHROOM",
    "CommonRoom": "COMMON ROOM",
    "Balcony": "BALCONY",
    "DiningRoom": "DINING ROOM",
    "Storage": "STORAGE",
}


ROOM_COLORS = {
    "LivingRoom": "#EEE8AA",
    "CommonRoom": "#FFD84A",
    "MasterRoom": "#FFB743",
    "Kitchen": "#EF9999",
    "Bathroom": "#B9DBE8",
    "Balcony": "#9CB56A",
    "DiningRoom": "#DA70D6",
    "Storage": "#DDA0DD",
}


# ============================================================
# ROOM TYPE
# ============================================================

def _get_room_type(
    final_layout,
    owner,
):

    owner = int(owner)

    row = final_layout[owner]

    type_vector = row[6:14]

    type_index = int(
        type_vector.argmax().item()
    )

    return ROOM_TYPES[type_index]


# ============================================================
# ROOM LABEL POSITION
# ============================================================

def _room_label_position(
    cells,
):

    total_area = 0.0
    weighted_x = 0.0
    weighted_y = 0.0

    for cell in cells:

        x1, y1, x2, y2 = map(
            float,
            cell
        )

        width = x2 - x1
        height = y2 - y1

        area = width * height

        if area <= 0:
            continue

        cx = (x1 + x2) / 2.0
        cy = (y1 + y2) / 2.0

        total_area += area
        weighted_x += cx * area
        weighted_y += cy * area

    if total_area <= 0:
        return None

    return (
        weighted_x / total_area,
        weighted_y / total_area,
    )


# ============================================================
# WALL DRAWING
# ============================================================

def _draw_wall_rectangle(
    ax,
    rect,
    zorder=20,
):

    x1 = float(rect["x1"])
    y1 = float(rect["y1"])
    x2 = float(rect["x2"])
    y2 = float(rect["y2"])

    ax.add_patch(
        Rectangle(
            (x1, y1),
            x2 - x1,
            y2 - y1,
            facecolor="black",
            edgecolor="black",
            linewidth=0,
            zorder=zorder,
        )
    )


# ============================================================
# SWING ARC
# ============================================================

def _draw_swing_arc(
    ax,
    hinge_x,
    hinge_y,
    radius,
    closed_angle,
    open_angle,
    linewidth,
    zorder,
):

    a1 = math.degrees(
        float(closed_angle)
    )

    a2 = math.degrees(
        float(open_angle)
    )

    difference = (
        (a2 - a1 + 180.0)
        % 360.0
        - 180.0
    )

    if difference >= 0:

        theta1 = a1
        theta2 = a1 + difference

    else:

        theta1 = a1 + difference
        theta2 = a1

    arc = Arc(
        (
            float(hinge_x),
            float(hinge_y),
        ),
        width=2.0 * float(radius),
        height=2.0 * float(radius),
        angle=0,
        theta1=theta1,
        theta2=theta2,
        linewidth=linewidth,
        color="black",
        zorder=zorder,
    )

    ax.add_patch(arc)


# ============================================================
# INTERIOR DOORS
# ============================================================

def _draw_interior_symbol(
    ax,
    symbol,
):

    kind = symbol.get(
        "kind",
        "swing_door",
    )

    # --------------------------------------------------------
    # OPEN PASSAGE
    #
    # The physical gap is already present in the wall.
    # Nothing should be drawn over it.
    # --------------------------------------------------------

    if kind == "open_passage":
        return

    hx = float(
        symbol["hinge_x"]
    )

    hy = float(
        symbol["hinge_y"]
    )

    lx = float(
        symbol["leaf_x"]
    )

    ly = float(
        symbol["leaf_y"]
    )

    radius = float(
        symbol["radius"]
    )

    # Door leaf
    ax.plot(
        [hx, lx],
        [hy, ly],
        color="black",
        linewidth=1.15,
        solid_capstyle="round",
        zorder=41,
    )

    # Swing arc
    _draw_swing_arc(
        ax=ax,
        hinge_x=hx,
        hinge_y=hy,
        radius=radius,
        closed_angle=symbol[
            "closed_angle"
        ],
        open_angle=symbol[
            "open_angle"
        ],
        linewidth=0.75,
        zorder=40,
    )


# ============================================================
# MAIN ENTRANCE
# ============================================================

def _draw_main_entrance(
    ax,
    entrance,
):

    hx = float(
        entrance["hinge_x"]
    )

    hy = float(
        entrance["hinge_y"]
    )

    lx = float(
        entrance["leaf_x"]
    )

    ly = float(
        entrance["leaf_y"]
    )

    radius = float(
        entrance["radius"]
    )

    # Slightly stronger leaf than interior doors.
    ax.plot(
        [hx, lx],
        [hy, ly],
        color="black",
        linewidth=1.65,
        solid_capstyle="round",
        zorder=51,
    )

    _draw_swing_arc(
        ax=ax,
        hinge_x=hx,
        hinge_y=hy,
        radius=radius,
        closed_angle=entrance[
            "closed_angle"
        ],
        open_angle=entrance[
            "open_angle"
        ],
        linewidth=1.0,
        zorder=50,
    )


# ============================================================
# GEOMETRY BOUNDS
# ============================================================

def _collect_bounds(
    v4_geometry,
    adaptive_geometry,
    final_wall_geometry,
):

    xs = []
    ys = []

    # --------------------------------------------------------
    # V4 room cells
    # --------------------------------------------------------

    for cells in (
        v4_geometry[
            "room_cells"
        ].values()
    ):

        for cell in cells:

            x1, y1, x2, y2 = map(
                float,
                cell
            )

            xs.extend(
                [x1, x2]
            )

            ys.extend(
                [y1, y2]
            )

    # --------------------------------------------------------
    # Adaptive attachments
    # --------------------------------------------------------

    for attachment in (
        adaptive_geometry.get(
            "attachments",
            []
        )
    ):

        for rect in attachment[
            "rectangles"
        ]:

            x1, y1, x2, y2 = map(
                float,
                rect
            )

            xs.extend(
                [x1, x2]
            )

            ys.extend(
                [y1, y2]
            )

    # --------------------------------------------------------
    # Final thick walls
    # --------------------------------------------------------

    for key in [
        "outer_rectangles",
        "void_rectangles",
        "internal_rectangles",
    ]:

        for rect in (
            final_wall_geometry.get(
                key,
                []
            )
        ):

            xs.extend(
                [
                    float(rect["x1"]),
                    float(rect["x2"]),
                ]
            )

            ys.extend(
                [
                    float(rect["y1"]),
                    float(rect["y2"]),
                ]
            )

    if not xs or not ys:

        return (
            0.0,
            1.0,
            0.0,
            1.0,
        )

    return (
        min(xs),
        max(xs),
        min(ys),
        max(ys),
    )


# ============================================================
# MAIN FINAL RENDERER
# ============================================================

def render_final_architectural_plan_v1(
    final_layout,
    room_mask,
    v4_geometry,
    adaptive_geometry,
    final_wall_geometry,
    door_symbols,
    main_entrance,
    title="GENERATED FLOOR PLAN",
    figsize=(9, 9),
    show_legend=False,
    show_title=True,
):

    fig, ax = plt.subplots(
        figsize=figsize
    )

    fig.patch.set_facecolor(
        "white"
    )

    ax.set_facecolor(
        "white"
    )


    # ========================================================
    # 1. ROOM REGIONS
    # ========================================================

    for owner, cells in (
        v4_geometry[
            "room_cells"
        ].items()
    ):

        room_type = _get_room_type(
            final_layout,
            owner,
        )

        room_color = ROOM_COLORS[
            room_type
        ]

        for cell in cells:

            x1, y1, x2, y2 = map(
                float,
                cell
            )

            ax.add_patch(
                Rectangle(
                    (x1, y1),
                    x2 - x1,
                    y2 - y1,
                    facecolor=room_color,
                    edgecolor="none",
                    linewidth=0,
                    zorder=1,
                )
            )


    # ========================================================
    # 2. ADAPTIVE ATTACHMENTS
    #
    # Rendered using owner_a's room color.
    # This is presentation only and does not alter geometry.
    # ========================================================

    for attachment in (
        adaptive_geometry.get(
            "attachments",
            []
        )
    ):

        owner_a = int(
            attachment[
                "owner_a"
            ]
        )

        room_type = _get_room_type(
            final_layout,
            owner_a,
        )

        room_color = ROOM_COLORS[
            room_type
        ]

        for rect in attachment[
            "rectangles"
        ]:

            x1, y1, x2, y2 = map(
                float,
                rect
            )

            ax.add_patch(
                Rectangle(
                    (x1, y1),
                    x2 - x1,
                    y2 - y1,
                    facecolor=room_color,
                    edgecolor="none",
                    linewidth=0,
                    zorder=2,
                )
            )


    # ========================================================
    # 3. FINAL WALLS
    # ========================================================

    for rect in (
        final_wall_geometry[
            "outer_rectangles"
        ]
    ):

        _draw_wall_rectangle(
            ax,
            rect,
            zorder=20,
        )


    for rect in (
        final_wall_geometry[
            "void_rectangles"
        ]
    ):

        _draw_wall_rectangle(
            ax,
            rect,
            zorder=21,
        )


    for rect in (
        final_wall_geometry[
            "internal_rectangles"
        ]
    ):

        _draw_wall_rectangle(
            ax,
            rect,
            zorder=22,
        )


    # ========================================================
    # 4. INTERIOR DOORS
    # ========================================================

    for symbol in door_symbols:

        _draw_interior_symbol(
            ax,
            symbol,
        )


    # ========================================================
    # 5. MAIN ENTRANCE
    # ========================================================

    _draw_main_entrance(
        ax,
        main_entrance,
    )


    # ========================================================
    # 6. ROOM LABELS
    # ========================================================

    for owner, cells in (
        v4_geometry[
            "room_cells"
        ].items()
    ):

        if not cells:
            continue

        position = (
            _room_label_position(
                cells
            )
        )

        if position is None:
            continue

        cx, cy = position

        room_type = _get_room_type(
            final_layout,
            owner,
        )

        display_name = (
            ROOM_DISPLAY_NAMES[
                room_type
            ]
        )

        # ----------------------------------------------------
        # Scale label according to room area.
        # ----------------------------------------------------

        room_area = 0.0

        for cell in cells:

            x1, y1, x2, y2 = map(
                float,
                cell
            )

            room_area += (
                (x2 - x1)
                *
                (y2 - y1)
            )

        if room_area < 0.008:

            font_size = 6.0

        elif room_area < 0.020:

            font_size = 7.0

        elif room_area < 0.050:

            font_size = 8.0

        else:

            font_size = 9.0


        ax.text(
            cx,
            cy,
            display_name,
            horizontalalignment="center",
            verticalalignment="center",
            fontsize=font_size,
            fontweight="medium",
            color="black",
            zorder=60,
        )


    # ========================================================
    # 7. AUTOMATIC CROPPING
    # ========================================================

    (
        min_x,
        max_x,
        min_y,
        max_y,
    ) = _collect_bounds(
        v4_geometry,
        adaptive_geometry,
        final_wall_geometry,
    )


    width = max(
        max_x - min_x,
        0.05,
    )

    height = max(
        max_y - min_y,
        0.05,
    )


    padding = (
        max(
            width,
            height,
        )
        *
        0.07
    )


    ax.set_xlim(
        min_x - padding,
        max_x + padding,
    )


    # Image-style Y direction retained so the plan
    # matches all previous validated visualizations.
    ax.set_ylim(
        max_y + padding,
        min_y - padding,
    )


    # ========================================================
    # 8. TITLE
    # ========================================================

    if show_title:

        ax.set_title(
            title,
            fontsize=14,
            fontweight="bold",
            pad=18,
        )


    # ========================================================
    # 9. OPTIONAL LEGEND
    # ========================================================

    if show_legend:

        present_types = []

        for owner in (
            v4_geometry[
                "room_cells"
            ].keys()
        ):

            room_type = _get_room_type(
                final_layout,
                owner,
            )

            if (
                room_type
                not in
                present_types
            ):

                present_types.append(
                    room_type
                )


        legend_handles = []

        for room_type in (
            ROOM_TYPES
        ):

            if (
                room_type
                not in
                present_types
            ):

                continue

            legend_handles.append(
                Patch(
                    facecolor=ROOM_COLORS[
                        room_type
                    ],
                    edgecolor="black",
                    label=ROOM_DISPLAY_NAMES[
                        room_type
                    ],
                )
            )


        if legend_handles:

            ax.legend(
                handles=legend_handles,
                loc="upper left",
                bbox_to_anchor=(
                    1.01,
                    1.0,
                ),
                frameon=False,
                fontsize=8,
            )


    # ========================================================
    # 10. FINAL PRESENTATION SETTINGS
    # ========================================================

    ax.set_aspect(
        "equal",
        adjustable="box",
    )

    ax.axis(
        "off"
    )

    plt.tight_layout()

    return (
        fig,
        ax,
    )
