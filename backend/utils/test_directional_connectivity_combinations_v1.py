
"""
Complex Directional-Connectivity Combination Tests
===================================================

Stage 4 - Milestone 6 - Step 6.10.4
"""

import json

from copy import deepcopy
from pathlib import Path
from itertools import combinations

from utils.spatial_constraint_solver_v1 import (
    safely_solve_connectivity_geometry,
)

from utils.test_diverse_connectivity_configurations_v1 import (
    TEST_CONFIG,
    make_room,
    make_spec,
    verify_requested_contact,
)

from utils.test_connectivity_end_to_end_v1 import (
    get_exported_rooms,
    get_rectangle,
    calculate_overlap,
    rectangle_contains,
    verify_exported_contact,
    assert_json_compatible,
)


# ============================================================
# 1. RELATIONSHIP HELPER
# ============================================================

def relationship(
    relationship_type,
    source,
    target=None,
    location=None,
):

    record = {
        "type": relationship_type,
        "source": source,
        "priority": "hard",
    }

    if target is not None:
        record["target"] = target

    if location is not None:
        record["location"] = location

    return record


# ============================================================
# 2. BASE ROOM CONFIGURATION
# ============================================================

def create_base_rooms():

    return [
        make_room("living_1", "LivingRoom", "large"),
        make_room("master_1", "MasterRoom"),
        make_room("common_1", "CommonRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("dining_1", "DiningRoom"),

        make_room(
            "bathroom_1",
            "Bathroom",
            attached_to="master_1",
        ),

        make_room(
            "garden_1",
            "Garden",
            attached_to="master_1",
        ),

        make_room("parking_1", "Parking"),
    ]


def create_spec(relationships):

    return make_spec(
        80,
        100,
        create_base_rooms(),
        relationships,
    )


# ============================================================
# 3. INDIVIDUAL COMBINATION CASES
# ============================================================

kitchen_dining = create_spec([

    relationship(
        "left_of", "kitchen_1", "dining_1"
    ),

    relationship(
        "access", "dining_1", "kitchen_1"
    ),
])


master_living = create_spec([

    relationship(
        "behind", "master_1", "living_1"
    ),

    relationship(
        "connected", "master_1", "living_1"
    ),
])


bathroom_attachment = create_spec([

    relationship(
        "right_of", "bathroom_1", "master_1"
    ),
])


garden_attachment = create_spec([

    relationship(
        "behind", "garden_1", "master_1"
    ),
])


front_parking = create_spec([

    relationship(
        "located_in",
        "parking_1",
        location="front",
    ),

    relationship(
        "in_front_of", "parking_1", "living_1"
    ),

    relationship(
        "access", "living_1", "parking_1"
    ),
])


central_living = create_spec([

    relationship(
        "central", "living_1"
    ),

    relationship(
        "connected", "living_1", "master_1"
    ),

    relationship(
        "connected", "living_1", "common_1"
    ),

    relationship(
        "connected", "living_1", "dining_1"
    ),
])


# ============================================================
# 4. COMPLEX COMBINED CONFIGURATION
# ============================================================

complex_house = create_spec([

    relationship(
        "left_of", "kitchen_1", "dining_1"
    ),

    relationship(
        "access", "dining_1", "kitchen_1"
    ),

    relationship(
        "behind", "master_1", "living_1"
    ),

    relationship(
        "connected", "living_1", "master_1"
    ),

    relationship(
        "right_of", "bathroom_1", "master_1"
    ),

    relationship(
        "behind", "garden_1", "master_1"
    ),

    relationship(
        "left_of", "common_1", "living_1"
    ),

    relationship(
        "connected", "living_1", "common_1"
    ),

    relationship(
        "located_in",
        "parking_1",
        location="front",
    ),

    relationship(
        "in_front_of", "parking_1", "living_1"
    ),

    relationship(
        "access", "living_1", "parking_1"
    ),

    relationship(
        "connected", "living_1", "dining_1"
    ),
])


reversed_house = deepcopy(complex_house)

reversed_house["rooms"].reverse()

reversed_house["relationships"].reverse()


VALID_CASES = [
    ("Kitchen left of dining with access", kitchen_dining),

    ("Master behind living with connection", master_living),

    ("Bathroom right of attached master", bathroom_attachment),

    ("Garden behind attached master", garden_attachment),

    ("Front parking with living access", front_parking),

    ("Central living with connections", central_living),

    ("Complex combined house", complex_house),

    ("Reversed complex house", reversed_house),
]


# ============================================================
# 5. INDEPENDENT DIRECTIONAL VERIFICATION
# ============================================================

DIRECTIONAL_TYPES = {
    "left_of",
    "right_of",
    "behind",
    "in_front_of",
    "located_in",
    "central",
}

CONNECTIVITY_TYPES = {
    "adjacent_to",
    "connected",
    "access",
}

OUTDOOR_TYPES = {
    "Garden",
    "Parking",
}


def verify_directional_relationship(
    record,
    rooms,
    building,
    plot,
):

    relationship_type = record["type"]

    source = get_rectangle(
        rooms[record["source"]]
    )

    sx = source["x"]
    sy = source["y"]

    sx_end = sx + source["width"]
    sy_end = sy + source["length"]

    # Twice the center coordinates.
    # Avoid floating-point calculations.

    center_x2 = 2 * sx + source["width"]
    center_y2 = 2 * sy + source["length"]

    # --------------------------------------------------------
    # Binary directional relationships
    # --------------------------------------------------------

    if relationship_type in {
        "left_of",
        "right_of",
        "behind",
        "in_front_of",
    }:

        target = get_rectangle(
            rooms[record["target"]]
        )

        tx = target["x"]
        ty = target["y"]

        tx_end = tx + target["width"]
        ty_end = ty + target["length"]

        if relationship_type == "left_of":
            return sx_end <= tx

        if relationship_type == "right_of":
            return sx >= tx_end

        if relationship_type == "behind":
            return sy_end <= ty

        if relationship_type == "in_front_of":
            return sy >= ty_end

    # --------------------------------------------------------
    # Plot-based regional relationships
    # --------------------------------------------------------

    if relationship_type == "located_in":

        location = record["location"]

        width = plot["width"]
        length = plot["length"]

        left = 3 * center_x2 <= 2 * width

        right = 3 * center_x2 >= 4 * width

        rear = 3 * center_y2 <= 2 * length

        front = 3 * center_y2 >= 4 * length

        center = (
            2 * width
            <= 3 * center_x2
            <= 4 * width

            and

            2 * length
            <= 3 * center_y2
            <= 4 * length
        )

        regions = {
            "left": left,
            "right": right,
            "rear": rear,
            "front": front,
            "center": center,

            "front_left": front and left,
            "front_right": front and right,

            "rear_left": rear and left,
            "rear_right": rear and right,
        }

        if location not in regions:

            raise ValueError(
                f"Unsupported test region: {location}"
            )

        return regions[location]

    # --------------------------------------------------------
    # Central relationship
    # --------------------------------------------------------

    if relationship_type == "central":

        source_type = rooms[
            record["source"]
        ]["room_type"]

        reference = (
            plot
            if source_type in OUTDOOR_TYPES
            else building
        )

        rx = reference["x"]
        ry = reference["y"]

        width = reference["width"]
        length = reference["length"]

        horizontal = (
            6 * rx + 2 * width
            <= 3 * center_x2
            <= 6 * rx + 4 * width
        )

        vertical = (
            6 * ry + 2 * length
            <= 3 * center_y2
            <= 6 * ry + 4 * length
        )

        return horizontal and vertical

    raise ValueError(
        f"Unsupported directional type: {relationship_type}"
    )


# ============================================================
# 6. INDEPENDENT CONTACT PAIR HELPER
# ============================================================

def get_contact_pairs(response):

    return {
        tuple(sorted((
            contact["source"],
            contact["target"],
        )))

        for contact in response[
            "connectivity"
        ]["contacts"]
    }


# ============================================================
# 7. TEST EXECUTION
# ============================================================

def main():

    print(
        "\n===== DIRECTIONAL-CONNECTIVITY TESTS ====="
    )

    passed = 0

    case_reports = []

    original_config = deepcopy(TEST_CONFIG)

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    for case_name, raw_spec in VALID_CASES:

        print(f"\n--- {case_name} ---")

        original_spec = deepcopy(raw_spec)

        response = safely_solve_connectivity_geometry(
            raw_spec,
            config=TEST_CONFIG,
            include_error_details=True,
        )

        if not response["success"]:

            print(json.dumps(response, indent=4))

        check(
            "Pipeline successful",
            response["success"],
        )

        check(
            "Application status SUCCESS",
            response["status"] == "SUCCESS",
        )

        check(
            "Feasible mathematical solution",

            response["solver"]["status"]
            in {"OPTIMAL", "FEASIBLE"},
        )

        check(
            "Geometry available",
            response["geometry_available"],
        )

        rooms = get_exported_rooms(response)

        building = response["geometry"][
            "building"
        ]["geometry_inches"]

        plot = {
            "x": 0,
            "y": 0,

            "width": response["geometry"][
                "plot"
            ]["width"],

            "length": response["geometry"][
                "plot"
            ]["length"],
        }

        expected_rooms = {
            room["id"]: room["type"]

            for room in raw_spec["rooms"]
        }

        check(
            "All room identities preserved",

            set(rooms) == set(expected_rooms),
        )

        check(
            "All room types preserved",

            all(
                rooms[room_id]["room_type"] == room_type

                for room_id, room_type
                in expected_rooms.items()
            ),
        )

        check(
            "Building contained within plot",

            rectangle_contains(plot, building),
        )

        # ====================================================
        # 8. FUNDAMENTAL GEOMETRY
        # ====================================================

        for room_id, room in rooms.items():

            rectangle = get_rectangle(room)

            check(
                f"{room_id}: positive dimensions",

                rectangle["width"] > 0

                and rectangle["length"] > 0,
            )

            check(
                f"{room_id}: plot containment",

                rectangle_contains(plot, rectangle),
            )

            if room["room_type"] in OUTDOOR_TYPES:

                check(
                    f"{room_id}: outdoor exclusion",

                    calculate_overlap(
                        building,
                        rectangle,
                    ) == 0,
                )

            else:

                check(
                    f"{room_id}: indoor containment",

                    rectangle_contains(
                        building,
                        rectangle,
                    ),
                )

        checked_pairs = 0

        for room_a, room_b in combinations(
            rooms.values(), 2
        ):

            check(
                (
                    f"{room_a['room_id']} and "
                    f"{room_b['room_id']}: no overlap"
                ),

                calculate_overlap(
                    get_rectangle(room_a),
                    get_rectangle(room_b),
                ) == 0,
            )

            checked_pairs += 1

        # ====================================================
        # 9. DIRECTIONAL AND CONNECTIVITY REQUIREMENTS
        # ====================================================

        directional_count = 0

        connectivity_count = 0

        contact_pairs = get_contact_pairs(response)

        for record in raw_spec["relationships"]:

            relationship_type = record["type"]

            source = record["source"]

            target = record.get("target")

            if relationship_type in DIRECTIONAL_TYPES:

                check(
                    (
                        f"Directional: {source} "
                        f"{relationship_type} "
                        f"{target or record.get('location', '')}"
                    ),

                    verify_directional_relationship(
                        record,
                        rooms,
                        building,
                        plot,
                    ),
                )

                directional_count += 1

            elif relationship_type in CONNECTIVITY_TYPES:

                check(
                    (
                        f"Connectivity: {source} "
                        f"{relationship_type} {target}"
                    ),

                    verify_requested_contact(
                        source,
                        target,
                        rooms,
                        building,
                    ),
                )

                check(
                    f"{source} -> {target}: exported contact",

                    tuple(sorted((
                        source,
                        target,
                    ))) in contact_pairs,
                )

                connectivity_count += 1

            else:

                raise ValueError(
                    f"Unexpected relationship: {record}"
                )

        # ====================================================
        # 10. ATTACHMENT VERIFICATION
        # ====================================================

        expected_attachments = {
            room["id"]: room["attached_to"]

            for room in raw_spec["rooms"]

            if room.get("attached_to") is not None
        }

        exported_attachments = {
            room_id: room["attached_to"]

            for room_id, room in rooms.items()

            if room.get("attached_to") is not None
        }

        check(
            "Exact attachment mapping preserved",

            expected_attachments == exported_attachments,
        )

        for source, target in expected_attachments.items():

            check(
                f"{source}: correct attachment parent",

                rooms[source]["attached_to"] == target,
            )

            check(
                f"{source}: attachment boundary satisfied",

                verify_requested_contact(
                    source,
                    target,
                    rooms,
                    building,
                ),
            )

            check(
                f"{source}: attachment contact exported",

                tuple(sorted((
                    source,
                    target,
                ))) in contact_pairs,
            )

        # ====================================================
        # 11. ALL EXPORTED CONTACTS
        # ====================================================

        contacts = response[
            "connectivity"
        ]["contacts"]

        for contact in contacts:

            check(
                (
                    f"Contact {contact['contact_id']}: "
                    "valid shared boundary"
                ),

                verify_exported_contact(
                    contact,
                    rooms,
                ),
            )

        # ====================================================
        # 12. MANDATORY REQUIREMENT COUNTS
        # ====================================================

        expected_mandatory_connectivity = (
            connectivity_count
            + len(expected_attachments)
        )

        check(
            "Mandatory connectivity count correct",

            response["connectivity"][
                "mandatory_requirements"
            ] == expected_mandatory_connectivity,
        )

        check(
            "Mandatory connectivity satisfaction 100%",

            response["verification"][
                "mandatory_connectivity_satisfaction"
            ] == 100.0,
        )

        check(
            "All explicit relationships evaluated",

            directional_count + connectivity_count

            == len(raw_spec["relationships"]),
        )

        # ====================================================
        # 13. IMPLEMENTATION STATUS
        # ====================================================

        check(
            "Doors not falsely verified",

            not response["implementation_status"][
                "doors_verified"
            ],
        )

        check(
            "Circulation not falsely verified",

            not response["implementation_status"][
                "circulation_verified"
            ],
        )

        check(
            "Architectural plan not falsely complete",

            not response["implementation_status"][
                "architectural_plan_complete"
            ],
        )

        check(
            "Response JSON serializable",

            assert_json_compatible(response),
        )

        check(
            "Original specification unchanged",

            raw_spec == original_spec,
        )

        # ====================================================
        # 14. CASE REPORT
        # ====================================================

        case_reports.append({

            "case": case_name,

            "status": response["status"],

            "solver_status": response["solver"]["status"],

            "total_rooms": len(rooms),

            "directional_requirements":
                directional_count,

            "explicit_connectivity_requirements":
                connectivity_count,

            "attachments":
                len(expected_attachments),

            "attachment_mapping":
                exported_attachments,

            "mandatory_connectivity_requirements":
                expected_mandatory_connectivity,

            "total_mandatory_spatial_requirements": (
                directional_count
                + expected_mandatory_connectivity
            ),

            "unique_contacts": len(contacts),

            "checked_room_pairs": checked_pairs,

            "directional_satisfaction": 100.0,

            "mandatory_connectivity_satisfaction":
                response["verification"][
                    "mandatory_connectivity_satisfaction"
                ],

            "execution_statistics": response[
                "diagnostics"
            ].get("execution_statistics"),
        })

    # ========================================================
    # 15. ROOM ORDER INDEPENDENCE
    # ========================================================

    print("\n--- Room order independence ---")

    original = next(
        report for report in case_reports

        if report["case"] == "Complex combined house"
    )

    reversed_report = next(
        report for report in case_reports

        if report["case"] == "Reversed complex house"
    )

    comparison_keys = [

        "total_rooms",

        "directional_requirements",

        "explicit_connectivity_requirements",

        "attachments",

        "attachment_mapping",

        "mandatory_connectivity_requirements",

        "total_mandatory_spatial_requirements",

        "unique_contacts",

        "directional_satisfaction",

        "mandatory_connectivity_satisfaction",
    ]

    for key in comparison_keys:

        check(
            f"Room order independence: {key}",

            original[key] == reversed_report[key],
        )

    # ========================================================
    # 16. FINAL COVERAGE
    # ========================================================

    print("\n--- Final combined coverage ---")

    check(
        "All eight configurations passed",

        len(case_reports) == 8,
    )

    check(
        "All directional requirements satisfied",

        all(
            report["directional_satisfaction"] == 100.0

            for report in case_reports
        ),
    )

    check(
        "All mandatory connectivity requirements satisfied",

        all(
            report["mandatory_connectivity_satisfaction"]
            == 100.0

            for report in case_reports
        ),
    )

    check(
        "Original solver configuration unchanged",

        TEST_CONFIG == original_config,
    )

    # ========================================================
    # 17. REPORT GENERATION
    # ========================================================

    summary = {

        "version": "1.0",

        "stage": "directional_connectivity_combinations",

        "success": True,

        "valid_configurations": len(case_reports),

        "total_room_instances": sum(
            report["total_rooms"]
            for report in case_reports
        ),

        "total_directional_requirements": sum(
            report["directional_requirements"]
            for report in case_reports
        ),

        "total_explicit_connectivity_requirements": sum(
            report["explicit_connectivity_requirements"]
            for report in case_reports
        ),

        "total_verified_attachments": sum(
            report["attachments"]
            for report in case_reports
        ),

        "total_mandatory_connectivity_requirements": sum(
            report["mandatory_connectivity_requirements"]
            for report in case_reports
        ),

        "total_mandatory_spatial_requirements": sum(
            report["total_mandatory_spatial_requirements"]
            for report in case_reports
        ),

        "total_unique_contacts": sum(
            report["unique_contacts"]
            for report in case_reports
        ),

        "total_checked_room_pairs": sum(
            report["checked_room_pairs"]
            for report in case_reports
        ),

        "average_directional_satisfaction": 100.0,

        "average_mandatory_connectivity_satisfaction": 100.0,

        "combined_constraints_verified": True,

        "room_order_independence_verified": True,

        "doors_verified": False,

        "circulation_verified": False,

        "architectural_plan_complete": False,

        "tests_passed": passed,

        "case_reports": case_reports,
    }

    report_directory = (
        Path(__file__).resolve().parents[1]
        / "generated"
    )

    report_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path = (
        report_directory
        / "directional_connectivity_combinations_report_v1.json"
    )

    with report_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            summary,
            file,
            indent=4,
            allow_nan=False,
        )

    print("\n===== COMBINED CONSTRAINT SUMMARY =====")

    print(json.dumps(summary, indent=4))

    print("\nReport saved to:", report_path)

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll directional-connectivity "
        "combination tests passed!"
    )


if __name__ == "__main__":

    main()
