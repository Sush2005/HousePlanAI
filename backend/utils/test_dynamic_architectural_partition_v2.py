"""
HousePlan AI - Dynamic Partition Analysis Tests
"""

import json

from copy import deepcopy
from pathlib import Path

from utils.dynamic_architectural_partition_v2 import (
    analyze_architectural_partition,
)


BACKEND_DIRECTORY = Path(
    __file__
).resolve().parents[1]

GENERATED_DIRECTORY = (
    BACKEND_DIRECTORY / "generated"
)


# ============================================================
# 1. SYNTHETIC GEOMETRY HELPERS
# ============================================================

def make_rectangle(x, y, width, length):

    return {
        "x": x,
        "y": y,
        "width": width,
        "length": length,
    }


def make_room(
    room_id,
    x,
    y,
    width,
    length,
    room_type="LivingRoom",
    outdoor=False,
):

    return {
        "room_id": room_id,

        "room_type": room_type,

        "is_outdoor_space": outdoor,

        "geometry_inches": make_rectangle(
            x, y, width, length
        ),
    }


def make_geometry(rooms):

    return {
        "building_footprint": make_rectangle(
            0, 0, 240, 240
        ),

        "rooms": rooms,
    }


# ============================================================
# 2. TEST EXECUTION
# ============================================================

def main():

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    def check_rejected(name, geometry):

        try:

            analyze_architectural_partition(
                geometry
            )

        except ValueError:

            check(name, True)

        else:

            check(name, False)

    # ========================================================
    # 3. ACTUAL HYBRID GEOMETRY
    # ========================================================

    print("\n===== ACTUAL HYBRID GEOMETRY =====")

    hybrid = json.loads(
        (
            GENERATED_DIRECTORY
            / "hybrid_houseplan_v1.json"
        ).read_text(encoding="utf-8")
    )

    geometry = hybrid["geometry"]

    original = deepcopy(geometry)

    report = analyze_architectural_partition(
        geometry
    )

    check(
        "Partition analysis successful",
        report["success"],
    )

    check(
        "Original geometry unchanged",
        geometry == original,
    )

    check(
        "Eight indoor rooms retained",
        report["indoor_room_count"] == 8,
    )

    check(
        "Outdoor spaces excluded",
        set(report["outdoor_room_ids"])
        == {"garden_1", "parking_1"},
    )

    check(
        "Unallocated spaces detected",
        report["has_unallocated_space"],
    )

    check(
        "Area conservation verified",
        report["area_summary"][
            "area_conservation_verified"
        ],
    )

    expected_gap = geometry["area_summary"][
        "unallocated_building_area_sqft"
    ]

    actual_gap = report["area_summary"][
        "unallocated_area_sqft"
    ]

    check(
        "Unallocated area matches solver output",
        abs(expected_gap - actual_gap) < 0.000001,
    )

    check(
        "Region areas match total unallocated area",
        abs(
            sum(
                region["area_sqft"]
                for region in report["regions"]
            )
            - actual_gap
        ) < 0.000001,
    )

    check(
        "Every region has positive area",
        all(
            region["area_sqft"] > 0
            for region in report["regions"]
        ),
    )

    check(
        "Room proportions evaluated",
        len(report["room_proportions"]) == 8,
    )

    check(
        "Circulation not falsely verified",
        not report["circulation_verified"],
    )

    # ========================================================
    # 4. ZERO-GAP GEOMETRY
    # ========================================================

    print("\n===== ZERO-GAP GEOMETRY =====")

    compact = make_geometry([
        make_room(
            "living_1",
            0, 0, 120, 240
        ),

        make_room(
            "kitchen_1",
            120, 0, 120, 120,
            "Kitchen",
        ),

        make_room(
            "bedroom_1",
            120, 120, 120, 120,
            "CommonRoom",
        ),
    ])

    compact_original = deepcopy(compact)

    compact_report = (
        analyze_architectural_partition(compact)
    )

    check(
        "Compact geometry accepted",
        compact_report["success"],
    )

    check(
        "Zero unallocated regions",
        compact_report[
            "unallocated_region_count"
        ] == 0,
    )

    check(
        "Zero unallocated area",
        compact_report["area_summary"][
            "unallocated_area_sqft"
        ] == 0,
    )

    check(
        "Gap-free geometry recognized",
        compact_report["gap_free_geometry"],
    )

    check(
        "100 percent geometric utilization",
        compact_report["area_summary"][
            "building_utilization_percentage"
        ] == 100,
    )

    check(
        "Compact geometry preserved",
        compact == compact_original,
    )

    check(
        "Gap-free does not imply accessibility",
        not compact_report[
            "architectural_usability_verified"
        ],
    )

    # ========================================================
    # 5. NARROW GAP
    # ========================================================

    print("\n===== NARROW GAP =====")

    narrow = make_geometry([
        make_room(
            "room_1",
            0, 0, 100, 240
        ),

        make_room(
            "room_2",
            112, 0, 128, 240
        ),
    ])

    narrow_report = (
        analyze_architectural_partition(narrow)
    )

    check(
        "Single narrow region detected",
        narrow_report[
            "unallocated_region_count"
        ] == 1,
    )

    region = narrow_report["regions"][0]

    check(
        "Narrow gap classified",
        region["classification"]
        == "narrow_gap_candidate",
    )

    check(
        "Exact narrow gap area",
        region["area_sqft"] == 20,
    )

    check(
        "Both neighboring rooms detected",
        len(region["neighboring_rooms"]) == 2,
    )

    check(
        "Exact shared boundary lengths",
        all(
            neighbor["shared_boundary_inches"]
            == 240
            for neighbor
            in region["neighboring_rooms"]
        ),
    )

    # ========================================================
    # 6. MULTIPLE SEPARATE GAPS
    # ========================================================

    print("\n===== SEPARATE GAPS =====")

    separate = make_geometry([
        make_room(
            "room_1",
            0, 0, 80, 240
        ),

        make_room(
            "room_2",
            80, 100, 160, 40
        ),
    ])

    separate_report = (
        analyze_architectural_partition(separate)
    )

    check(
        "Two independent regions detected",
        separate_report[
            "unallocated_region_count"
        ] == 2,
    )

    check(
        "Separate gap area conserved",
        separate_report["area_summary"][
            "area_conservation_verified"
        ],
    )

    # ========================================================
    # 7. IRREGULAR CONNECTED REGION
    # ========================================================

    print("\n===== IRREGULAR REGION =====")

    irregular = make_geometry([
        make_room(
            "room_1",
            0, 0, 120, 120
        ),
    ])

    irregular_report = (
        analyze_architectural_partition(irregular)
    )

    check(
        "One connected irregular region",
        irregular_report[
            "unallocated_region_count"
        ] == 1,
    )

    check(
        "Irregular shape recognized",
        not irregular_report["regions"][0][
            "is_rectangular"
        ],
    )

    check(
        "Irregular area calculated exactly",
        irregular_report["regions"][0][
            "area_sqft"
        ] == 300,
    )

    # ========================================================
    # 8. CORNER CONTACT IS NOT CONNECTIVITY
    # ========================================================

    print("\n===== CORNER CONTACT =====")

    corner = make_geometry([
        make_room(
            "room_1",
            0, 0, 120, 120
        ),

        make_room(
            "room_2",
            120, 120, 120, 120
        ),
    ])

    corner_report = (
        analyze_architectural_partition(corner)
    )

    check(
        "Corner-touching gaps remain separate",
        corner_report[
            "unallocated_region_count"
        ] == 2,
    )

    # ========================================================
    # 9. INVALID GEOMETRY
    # ========================================================

    print("\n===== INVALID GEOMETRY =====")

    check_rejected(
        "Overlapping rooms rejected",
        make_geometry([
            make_room(
                "room_1",
                0, 0, 150, 240
            ),

            make_room(
                "room_2",
                100, 0, 140, 240
            ),
        ]),
    )

    check_rejected(
        "Room outside building rejected",
        make_geometry([
            make_room(
                "room_1",
                0, 0, 250, 240
            ),
        ]),
    )

    check_rejected(
        "Zero room width rejected",
        make_geometry([
            make_room(
                "room_1",
                0, 0, 0, 240
            ),
        ]),
    )

    check_rejected(
        "Duplicate room IDs rejected",
        make_geometry([
            make_room(
                "room_1",
                0, 0, 120, 240
            ),

            make_room(
                "room_1",
                120, 0, 120, 240
            ),
        ]),
    )

    # ========================================================
    # 10. EXPORT ACTUAL PARTITION REPORT
    # ========================================================

    print("\n===== EXPORT =====")

    output_path = (
        GENERATED_DIRECTORY
        / "architectural_partition_analysis_v2.json"
    )

    output_path.write_text(
        json.dumps(
            report,
            indent=4,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    check(
        "Partition report exported",
        output_path.is_file(),
    )

    # ========================================================
    # 11. DISPLAY ACTUAL REGION ANALYSIS
    # ========================================================

    print("\n===== ACTUAL HYBRID GAP ANALYSIS =====")

    print(json.dumps(
        report["area_summary"],
        indent=4,
    ))

    print(
        "\nTotal decomposition cells:",
        report["cell_count"],
    )

    print(
        "Empty cells:",
        report["empty_cell_count"],
    )

    print(
        "Unallocated regions:",
        report["unallocated_region_count"],
    )

    for region in report["regions"]:

        print(
            "\nRegion:",
            region["region_id"],
        )

        print(
            "Area (sqft):",
            round(region["area_sqft"], 4),
        )

        print(
            "Classification:",
            region["classification"],
        )

        print(
            "Rectangular:",
            region["is_rectangular"],
        )

        print(
            "Neighboring rooms:",
            [
                room["room_id"]
                for room
                in region["neighboring_rooms"]
            ],
        )

        print(
            "Exterior sides:",
            region["exterior_sides"],
        )

    print("\n===== ROOM PROPORTIONS =====")

    for room in report["room_proportions"]:

        print(
            room["room_id"],
            "| Area:",
            round(room["area_sqft"], 2),
            "| Aspect ratio:",
            round(room["aspect_ratio"], 2),
            "| Indoor area share:",
            round(
                room["indoor_area_share_percentage"],
                2,
            ),
            "%",
        )

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll dynamic partition analysis "
        "tests passed!"
    )


if __name__ == "__main__":

    main()