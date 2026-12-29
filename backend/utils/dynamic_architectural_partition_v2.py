"""
HousePlan AI - Dynamic Architectural Partition V2

Step 8A.1:
Exact internal space decomposition and gap analysis.

All calculations use integer-inch geometry.
This module does not modify room coordinates.
"""

from collections import deque


PARTITION_VERSION = "2.0"

DEFAULT_PASSAGE_WIDTH = 36


# ============================================================
# 1. RECTANGLE VALIDATION
# ============================================================

def normalize_rectangle(record):

    geometry = record.get(
        "geometry_inches", record
    )

    rectangle = {}

    for key in ("x", "y", "width", "length"):

        value = geometry[key]

        if type(value) is not int:

            raise ValueError(
                f"{key} must be an integer."
            )

        rectangle[key] = value

    if (
        rectangle["width"] <= 0
        or rectangle["length"] <= 0
    ):

        raise ValueError(
            "Rectangle dimensions must be positive."
        )

    rectangle["x_end"] = (
        rectangle["x"] + rectangle["width"]
    )

    rectangle["y_end"] = (
        rectangle["y"] + rectangle["length"]
    )

    rectangle["area"] = (
        rectangle["width"] * rectangle["length"]
    )

    return rectangle


def contains_rectangle(outer, inner):

    return (
        outer["x"] <= inner["x"]
        and outer["y"] <= inner["y"]
        and outer["x_end"] >= inner["x_end"]
        and outer["y_end"] >= inner["y_end"]
    )


# ============================================================
# 2. PREPARE INTERNAL GEOMETRY
# ============================================================

def prepare_partition_geometry(geometry):

    building = normalize_rectangle(
        geometry["building_footprint"]
    )

    indoor_rooms = []

    outdoor_room_ids = []

    seen_ids = set()

    for room in geometry["rooms"]:

        room_id = room["room_id"]

        if room_id in seen_ids:

            raise ValueError(
                f"Duplicate room: {room_id}"
            )

        seen_ids.add(room_id)

        if room["is_outdoor_space"]:

            outdoor_room_ids.append(room_id)

            continue

        rectangle = normalize_rectangle(room)

        if not contains_rectangle(
            building, rectangle
        ):

            raise ValueError(
                f"Room outside building: {room_id}"
            )

        indoor_rooms.append({
            "room_id": room_id,
            "room_type": room["room_type"],
            **rectangle,
        })

    if not indoor_rooms:

        raise ValueError(
            "No indoor rooms available."
        )

    return {
        "building": building,
        "indoor_rooms": indoor_rooms,
        "outdoor_room_ids": outdoor_room_ids,
    }


# ============================================================
# 3. COLLECT BOUNDARY COORDINATES
# ============================================================

def collect_partition_coordinates(prepared):

    building = prepared["building"]

    x_coordinates = {
        building["x"],
        building["x_end"],
    }

    y_coordinates = {
        building["y"],
        building["y_end"],
    }

    for room in prepared["indoor_rooms"]:

        x_coordinates.update([
            room["x"],
            room["x_end"],
        ])

        y_coordinates.update([
            room["y"],
            room["y_end"],
        ])

    return (
        sorted(x_coordinates),
        sorted(y_coordinates),
    )


# ============================================================
# 4. DECOMPOSE BUILDING INTO EXACT CELLS
# ============================================================

def decompose_internal_space(prepared):

    xs, ys = collect_partition_coordinates(
        prepared
    )

    cells = {}

    for i in range(len(xs) - 1):

        for j in range(len(ys) - 1):

            x = xs[i]
            y = ys[j]

            width = xs[i + 1] - x
            length = ys[j + 1] - y

            rectangle = normalize_rectangle({
                "x": x,
                "y": y,
                "width": width,
                "length": length,
            })

            owners = [
                room["room_id"]
                for room in prepared["indoor_rooms"]
                if contains_rectangle(
                    room, rectangle
                )
            ]

            if len(owners) > 1:

                raise ValueError(
                    f"Overlapping rooms: {owners}"
                )

            cells[(i, j)] = {
                "cell_id": f"cell_{i}_{j}",
                "grid_x": i,
                "grid_y": j,
                **rectangle,
                "occupied": bool(owners),
                "room_id": (
                    owners[0] if owners else None
                ),
            }

    return cells


# ============================================================
# 5. IDENTIFY CONNECTED EMPTY REGIONS
# ============================================================

def get_neighbor_indices(index):

    i, j = index

    return [
        (i - 1, j),
        (i + 1, j),
        (i, j - 1),
        (i, j + 1),
    ]


def find_connected_empty_regions(cells):

    remaining = {
        index
        for index, cell in cells.items()
        if not cell["occupied"]
    }

    regions = []

    while remaining:

        start = min(remaining)

        remaining.remove(start)

        queue = deque([start])

        region_indices = []

        while queue:

            current = queue.popleft()

            region_indices.append(current)

            for neighbor in get_neighbor_indices(
                current
            ):

                if neighbor in remaining:

                    remaining.remove(neighbor)

                    queue.append(neighbor)

        regions.append(
            sorted(region_indices)
        )

    return regions


# ============================================================
# 6. MEASURE SHARED BOUNDARIES
# ============================================================

def calculate_shared_edge_length(first, second):

    shared_length = 0

    if (
        first["x_end"] == second["x"]
        or second["x_end"] == first["x"]
    ):

        shared_length += max(
            0,
            min(
                first["y_end"],
                second["y_end"],
            )
            - max(
                first["y"],
                second["y"],
            ),
        )

    if (
        first["y_end"] == second["y"]
        or second["y_end"] == first["y"]
    ):

        shared_length += max(
            0,
            min(
                first["x_end"],
                second["x_end"],
            )
            - max(
                first["x"],
                second["x"],
            ),
        )

    return shared_length


# ============================================================
# 7. ANALYZE RECTANGULAR RUNS
# ============================================================

def calculate_region_runs(region_indices, cells):

    horizontal_runs = []
    vertical_runs = []

    region_set = set(region_indices)

    for i, j in region_indices:

        # Start of a horizontal empty run.

        if (i - 1, j) not in region_set:

            end = i

            while (end + 1, j) in region_set:

                end += 1

            horizontal_runs.append(
                cells[(end, j)]["x_end"]
                - cells[(i, j)]["x"]
            )

        # Start of a vertical empty run.

        if (i, j - 1) not in region_set:

            end = j

            while (i, end + 1) in region_set:

                end += 1

            vertical_runs.append(
                cells[(i, end)]["y_end"]
                - cells[(i, j)]["y"]
            )

    return {
        "minimum_horizontal_run": min(
            horizontal_runs
        ),
        "maximum_horizontal_run": max(
            horizontal_runs
        ),
        "minimum_vertical_run": min(
            vertical_runs
        ),
        "maximum_vertical_run": max(
            vertical_runs
        ),
    }


# ============================================================
# 8. ANALYZE INDIVIDUAL EMPTY REGIONS
# ============================================================

def analyze_empty_region(
    region_id,
    region_indices,
    cells,
    building,
    minimum_passage_width,
):

    region_cells = [
        cells[index]
        for index in region_indices
    ]

    area = sum(
        cell["area"]
        for cell in region_cells
    )

    x = min(
        cell["x"] for cell in region_cells
    )

    y = min(
        cell["y"] for cell in region_cells
    )

    x_end = max(
        cell["x_end"] for cell in region_cells
    )

    y_end = max(
        cell["y_end"] for cell in region_cells
    )

    bounding_rectangle = normalize_rectangle({
        "x": x,
        "y": y,
        "width": x_end - x,
        "length": y_end - y,
    })

    neighboring_rooms = {}

    exterior_sides = set()

    for index in region_indices:

        cell = cells[index]

        for neighbor in get_neighbor_indices(
            index
        ):

            other = cells.get(neighbor)

            if other and other["occupied"]:

                room_id = other["room_id"]

                shared_edge = (
                    calculate_shared_edge_length(
                        cell, other
                    )
                )

                neighboring_rooms[room_id] = (
                    neighboring_rooms.get(
                        room_id, 0
                    ) + shared_edge
                )

        if cell["x"] == building["x"]:

            exterior_sides.add("left")

        if cell["x_end"] == building["x_end"]:

            exterior_sides.add("right")

        if cell["y"] == building["y"]:

            exterior_sides.add("rear")

        if cell["y_end"] == building["y_end"]:

            exterior_sides.add("front")

    runs = calculate_region_runs(
        region_indices,
        cells,
    )

    is_rectangular = (
        area == bounding_rectangle["area"]
    )

    # Preliminary geometric classification only.
    # Actual passage usability requires later
    # connectivity and door verification.

    if (
        runs["maximum_horizontal_run"]
        < minimum_passage_width
        or runs["maximum_vertical_run"]
        < minimum_passage_width
    ):

        classification = "narrow_gap_candidate"

    elif (
        len(neighboring_rooms) >= 2
    ):

        classification = (
            "circulation_or_refinement_candidate"
        )

    else:

        classification = (
            "unallocated_space_candidate"
        )

    return {
        "region_id": region_id,
        "area_square_inches": area,
        "area_sqft": area / 144,

        "cell_count": len(region_cells),

        "is_rectangular": is_rectangular,

        "bounding_rectangle": bounding_rectangle,

        "bounding_fill_ratio": (
            area / bounding_rectangle["area"]
        ),

        "neighboring_rooms": [
            {
                "room_id": room_id,
                "shared_boundary_inches": length,
            }
            for room_id, length
            in sorted(neighboring_rooms.items())
        ],

        "touches_building_boundary": bool(
            exterior_sides
        ),

        "exterior_sides": sorted(exterior_sides),

        "run_analysis": runs,

        "classification": classification,

        "circulation_verified": False,

        "cells": region_cells,
    }


# ============================================================
# 9. ROOM PROPORTION ANALYSIS
# ============================================================

def analyze_room_proportions(indoor_rooms):

    total_area = sum(
        room["area"]
        for room in indoor_rooms
    )

    results = []

    for room in indoor_rooms:

        width = room["width"]

        length = room["length"]

        aspect_ratio = (
            max(width, length)
            / min(width, length)
        )

        results.append({
            "room_id": room["room_id"],

            "room_type": room["room_type"],

            "width_ft": width / 12,

            "length_ft": length / 12,

            "area_sqft": room["area"] / 144,

            "aspect_ratio": aspect_ratio,

            "indoor_area_share_percentage": (
                room["area"] / total_area * 100
            ),
        })

    return results


# ============================================================
# 10. MAIN PARTITION ANALYSIS
# ============================================================

def analyze_architectural_partition(
    geometry,
    minimum_passage_width=DEFAULT_PASSAGE_WIDTH,
):

    if (
        type(minimum_passage_width) is not int
        or minimum_passage_width <= 0
    ):

        raise ValueError(
            "Passage width must be a positive integer."
        )

    prepared = prepare_partition_geometry(
        geometry
    )

    cells = decompose_internal_space(
        prepared
    )

    region_indices = find_connected_empty_regions(
        cells
    )

    regions = [
        analyze_empty_region(
            region_id=f"gap_{index + 1}",
            region_indices=indices,
            cells=cells,
            building=prepared["building"],
            minimum_passage_width=(
                minimum_passage_width
            ),
        )
        for index, indices
        in enumerate(region_indices)
    ]

    building_area = prepared[
        "building"
    ]["area"]

    occupied_area = sum(
        cell["area"]
        for cell in cells.values()
        if cell["occupied"]
    )

    unallocated_area = sum(
        region["area_square_inches"]
        for region in regions
    )

    expected_occupied_area = sum(
        room["area"]
        for room in prepared["indoor_rooms"]
    )

    area_conserved = (
        occupied_area + unallocated_area
        == building_area
        and occupied_area
        == expected_occupied_area
    )

    if not area_conserved:

        raise ValueError(
            "Partition area conservation failed."
        )

    return {
        "version": PARTITION_VERSION,

        "success": True,

        "geometry_modified": False,

        "unit": "inch",

        "building": prepared["building"],

        "indoor_room_count": len(
            prepared["indoor_rooms"]
        ),

        "outdoor_room_ids": prepared[
            "outdoor_room_ids"
        ],

        "cell_count": len(cells),

        "occupied_cell_count": sum(
            cell["occupied"]
            for cell in cells.values()
        ),

        "empty_cell_count": sum(
            not cell["occupied"]
            for cell in cells.values()
        ),

        "unallocated_region_count": len(regions),

        "regions": regions,

        "area_summary": {
            "building_area_sqft": (
                building_area / 144
            ),

            "occupied_area_sqft": (
                occupied_area / 144
            ),

            "unallocated_area_sqft": (
                unallocated_area / 144
            ),

            "building_utilization_percentage": (
                occupied_area / building_area * 100
            ),

            "unallocated_percentage": (
                unallocated_area
                / building_area * 100
            ),

            "area_conservation_verified": (
                area_conserved
            ),
        },

        "room_proportions": (
            analyze_room_proportions(
                prepared["indoor_rooms"]
            )
        ),

        "has_unallocated_space": (
            unallocated_area > 0
        ),

        "gap_free_geometry": (
            unallocated_area == 0
        ),

        "minimum_passage_width_inches": (
            minimum_passage_width
        ),

        "circulation_verified": False,

        "architectural_usability_verified": False,

        "warnings": [
            "Gap classifications are preliminary.",

            "A gap-free layout does not guarantee "
            "room accessibility.",

            "Passage width is a configurable "
            "design heuristic, not building-code "
            "certification.",
        ],
    }