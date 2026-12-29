
"""
Multiple Gardens and Outdoor Connectivity Tests
================================================

Stage 4 - Milestone 6 - Step 6.10.3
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
    make_relationship,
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
# 1. BASE RESIDENTIAL CONFIGURATION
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
    ]


def create_base_relationships():

    return [
        make_relationship(
            "connected", "living_1", "master_1"
        ),

        make_relationship(
            "connected", "living_1", "common_1"
        ),

        make_relationship(
            "connected", "living_1", "dining_1"
        ),

        make_relationship(
            "access", "dining_1", "kitchen_1"
        ),
    ]


def create_garden_spec(
    garden_parents,
    include_parking=False,
    extra_relationships=None,
):

    rooms = create_base_rooms()

    relationships = create_base_relationships()

    for index, parent in enumerate(
        garden_parents, start=1
    ):

        garden_id = f"garden_{index}"

        if parent is None:

            rooms.append(
                make_room(garden_id, "Garden")
            )

        else:

            rooms.append(
                make_room(
                    garden_id,
                    "Garden",
                    attached_to=parent,
                )
            )

    if include_parking:

        rooms.append(
            make_room("parking_1", "Parking")
        )

        relationships.append(
            make_relationship(
                "access",
                "living_1",
                "parking_1",
            )
        )

    relationships.extend(
        extra_relationships or []
    )

    return make_spec(
        70,
        90,
        rooms,
        relationships,
    )


# ============================================================
# 2. VALID GARDEN CONFIGURATIONS
# ============================================================

two_private_gardens = create_garden_spec([
    "master_1",
    "living_1",
])


multiple_gardens_one_room = create_garden_spec([
    "master_1",
    "master_1",
])


three_gardens = create_garden_spec([
    "master_1",
    "living_1",
    "dining_1",
])


garden_and_parking = create_garden_spec(
    ["master_1", "living_1"],

    include_parking=True,

    extra_relationships=[
        make_relationship(
            "adjacent_to",
            "garden_2",
            "parking_1",
        ),
    ],
)


connected_gardens = create_garden_spec(
    ["living_1", "living_1"],

    extra_relationships=[
        make_relationship(
            "adjacent_to",
            "garden_1",
            "garden_2",
        ),
    ],
)


independent_garden = create_garden_spec([
    "master_1",
    None,
])


reversed_room_order = deepcopy(three_gardens)

reversed_room_order["rooms"].reverse()

reversed_room_order["relationships"].reverse()


VALID_CASES = [
    (
        "Two gardens attached to different rooms",
        two_private_gardens,
    ),

    (
        "Multiple gardens attached to one room",
        multiple_gardens_one_room,
    ),

    (
        "Three gardens with individual parents",
        three_gardens,
    ),

    (
        "Garden and parking connectivity",
        garden_and_parking,
    ),

    (
        "Outdoor garden adjacency",
        connected_gardens,
    ),

    (
        "Independent garden",
        independent_garden,
    ),

    (
        "Reversed room ordering",
        reversed_room_order,
    ),
]


# ============================================================
# 3. INVALID GARDEN CONFIGURATIONS
# ============================================================

def create_invalid_garden_spec(parent):

    specification = deepcopy(two_private_gardens)

    for room in specification["rooms"]:

        if room["id"] == "garden_1":

            room["attached_to"] = parent

            break

    return specification


INVALID_CASES = [
    (
        "Garden attached to bathroom",
        create_invalid_garden_spec("bathroom_1"),
    ),

    (
        "Garden attached to nonexistent room",
        create_invalid_garden_spec("unknown_room"),
    ),

    (
        "Garden attached to itself",
        create_invalid_garden_spec("garden_1"),
    ),
]


# ============================================================
# 4. INDEPENDENT GEOMETRY HELPERS
# ============================================================

OUTDOOR_TYPES = {
    "Garden",
    "Parking",
}


def get_expected_garden_attachments(raw_spec):

    return {
        room["id"]: room["attached_to"]

        for room in raw_spec["rooms"]

        if room["type"] == "Garden"

        and room.get("attached_to") is not None
    }


def get_exported_garden_attachments(rooms):

    return {
        room_id: room["attached_to"]

        for room_id, room in rooms.items()

        if room["room_type"] == "Garden"

        and room.get("attached_to") is not None
    }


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
# 5. INDEPENDENT BUILDING PERIMETER VERIFICATION
# ============================================================

def verify_garden_perimeter(
    garden,
    parent,
    building,
    minimum_shared_length=36,
):

    garden_rect = get_rectangle(garden)

    parent_rect = get_rectangle(parent)

    gx = garden_rect["x"]
    gy = garden_rect["y"]

    gx_end = gx + garden_rect["width"]
    gy_end = gy + garden_rect["length"]

    px = parent_rect["x"]
    py = parent_rect["y"]

    px_end = px + parent_rect["width"]
    py_end = py + parent_rect["length"]

    bx = building["x"]
    by = building["y"]

    bx_end = bx + building["width"]
    by_end = by + building["length"]

    vertical_overlap = max(
        0,
        min(gy_end, py_end) - max(gy, py),
    )

    horizontal_overlap = max(
        0,
        min(gx_end, px_end) - max(gx, px),
    )

    # Garden on the left building perimeter.

    if (
        gx_end == px == bx

        and vertical_overlap
        >= minimum_shared_length
    ):

        return True

    # Garden on the right building perimeter.

    if (
        gx == px_end == bx_end

        and vertical_overlap
        >= minimum_shared_length
    ):

        return True

    # Garden on the rear building perimeter.

    if (
        gy_end == py == by

        and horizontal_overlap
        >= minimum_shared_length
    ):

        return True

    # Garden on the front building perimeter.

    if (
        gy == py_end == by_end

        and horizontal_overlap
        >= minimum_shared_length
    ):

        return True

    return False


# ============================================================
# 6. TEST EXECUTION
# ============================================================

def main():

    print(
        "\n===== MULTIPLE GARDEN CONNECTIVITY TESTS ====="
    )

    passed = 0

    case_reports = []

    invalid_reports = []

    original_config = deepcopy(TEST_CONFIG)

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 7. VALID CONFIGURATIONS
    # ========================================================

    for case_name, raw_spec in VALID_CASES:

        print(f"\n--- {case_name} ---")

        original_spec = deepcopy(raw_spec)

        expected_attachments = (
            get_expected_garden_attachments(raw_spec)
        )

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
            "Verified geometry available",
            response["geometry_available"],
        )

        rooms = get_exported_rooms(response)

        building = response["geometry"]["building"][
            "geometry_inches"
        ]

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
            "All requested room identities preserved",
            set(rooms) == set(expected_rooms),
        )

        check(
            "All requested room types preserved",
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

        indoor_rooms = {
            room_id: room

            for room_id, room in rooms.items()

            if room["room_type"] not in OUTDOOR_TYPES
        }

        outdoor_rooms = {
            room_id: room

            for room_id, room in rooms.items()

            if room["room_type"] in OUTDOOR_TYPES
        }

        gardens = {
            room_id: room

            for room_id, room in outdoor_rooms.items()

            if room["room_type"] == "Garden"
        }

        expected_garden_ids = {
            room["id"]

            for room in raw_spec["rooms"]

            if room["type"] == "Garden"
        }

        check(
            "Exact garden identities preserved",
            set(gardens) == expected_garden_ids,
        )

        # ====================================================
        # 8. PLOT CONTAINMENT
        # ====================================================

        for room_id, room in rooms.items():

            rectangle = get_rectangle(room)

            check(
                f"{room_id}: positive dimensions",

                rectangle["width"] > 0

                and rectangle["length"] > 0,
            )

            check(
                f"{room_id}: contained within plot",

                rectangle_contains(
                    plot,
                    rectangle,
                ),
            )

        # ====================================================
        # 9. INDOOR CONTAINMENT
        # ====================================================

        for room_id, room in indoor_rooms.items():

            check(
                f"{room_id}: inside building",

                rectangle_contains(
                    building,
                    get_rectangle(room),
                ),
            )

        # ====================================================
        # 10. OUTDOOR EXCLUSION
        # ====================================================

        for room_id, room in outdoor_rooms.items():

            check(
                f"{room_id}: outside building",

                calculate_overlap(
                    building,
                    get_rectangle(room),
                ) == 0,
            )

        # ====================================================
        # 11. GLOBAL NON-OVERLAP
        # ====================================================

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
        # 12. GARDEN ATTACHMENT IDENTITY
        # ====================================================

        exported_attachments = (
            get_exported_garden_attachments(rooms)
        )

        check(
            "Exact garden attachment count preserved",

            len(exported_attachments)
            == len(expected_attachments),
        )

        check(
            "Complete garden attachment mapping preserved",

            exported_attachments
            == expected_attachments,
        )

        contact_pairs = get_contact_pairs(response)

        for garden_id, parent_id in (
            expected_attachments.items()
        ):

            check(
                f"{garden_id}: correct attachment parent",

                gardens[garden_id]["attached_to"]
                == parent_id,
            )

            check(
                f"{garden_id}: parent is indoor",

                parent_id in indoor_rooms,
            )

            check(
                f"{garden_id}: shared boundary verified",

                verify_requested_contact(
                    garden_id,
                    parent_id,
                    rooms,
                    building,
                ),
            )

            check(
                f"{garden_id}: building perimeter verified",

                verify_garden_perimeter(
                    gardens[garden_id],
                    rooms[parent_id],
                    building,
                ),
            )

            check(
                f"{garden_id}: mandatory contact exported",

                tuple(sorted((
                    garden_id,
                    parent_id,
                ))) in contact_pairs,
            )

        # ====================================================
        # 13. INDEPENDENT GARDENS
        # ====================================================

        for garden_id, garden in gardens.items():

            if garden_id not in expected_attachments:

                check(
                    f"{garden_id}: no attachment parent",

                    garden.get("attached_to") is None,
                )

                check(
                    f"{garden_id}: not falsely attached",

                    garden_id not in exported_attachments,
                )

        # ====================================================
        # 14. ORIGINAL CONNECTIVITY REQUIREMENTS
        # ====================================================

        for relationship in raw_spec["relationships"]:

            if relationship["priority"] != "hard":

                continue

            source = relationship["source"]

            target = relationship["target"]

            check(
                (
                    f"{relationship['type']}: "
                    f"{source} -> {target}"
                ),

                verify_requested_contact(
                    source,
                    target,
                    rooms,
                    building,
                ),
            )

            check(
                f"{source} -> {target}: contact exported",

                tuple(sorted((
                    source,
                    target,
                ))) in contact_pairs,
            )

        # ====================================================
        # 15. EXPORTED CONTACT VERIFICATION
        # ====================================================

        contacts = response["connectivity"]["contacts"]

        for contact in contacts:

            check(
                (
                    f"Contact {contact['contact_id']}: "
                    "valid shared geometry"
                ),

                verify_exported_contact(
                    contact,
                    rooms,
                ),
            )

        # ====================================================
        # 16. MANDATORY REQUIREMENT VERIFICATION
        # ====================================================

        expected_mandatory_count = (

            sum(
                relationship["priority"] == "hard"

                for relationship
                in raw_spec["relationships"]
            )

            +

            sum(
                room.get("attached_to") is not None

                for room in raw_spec["rooms"]
            )
        )

        check(
            "Mandatory requirement count correct",

            response["connectivity"][
                "mandatory_requirements"
            ] == expected_mandatory_count,
        )

        check(
            "Mandatory satisfaction is 100 percent",

            response["verification"][
                "mandatory_connectivity_satisfaction"
            ] == 100.0,
        )

        # ====================================================
        # 17. IMPLEMENTATION STATUS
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

        case_reports.append({

            "case": case_name,

            "status": response["status"],

            "solver_status": response["solver"]["status"],

            "total_rooms": len(rooms),

            "indoor_rooms": len(indoor_rooms),

            "outdoor_rooms": len(outdoor_rooms),

            "gardens": len(gardens),

            "garden_attachments": len(
                expected_attachments
            ),

            "garden_attachment_mapping":
                exported_attachments,

            "checked_room_pairs": checked_pairs,

            "unique_contacts": len(contacts),

            "mandatory_requirements":
                expected_mandatory_count,

            "mandatory_satisfaction": response[
                "verification"
            ]["mandatory_connectivity_satisfaction"],

            "execution_statistics": response[
                "diagnostics"
            ].get("execution_statistics"),
        })

    # ========================================================
    # 18. INVALID CONFIGURATIONS
    # ========================================================

    for case_name, raw_spec in INVALID_CASES:

        print(f"\n--- {case_name} ---")

        original_spec = deepcopy(raw_spec)

        response = safely_solve_connectivity_geometry(
            raw_spec,
            config=TEST_CONFIG,
            include_error_details=True,
        )

        check(
            "Invalid garden attachment rejected",

            not response["success"],
        )

        check(
            "Architectural model rejected",

            response["status"]
            == "MODEL_BUILD_REJECTED",
        )

        check(
            "Invalid geometry not exported",

            not response["geometry_available"],
        )

        check(
            "No rejected room geometry",

            response.get("geometry") is None,
        )

        check(
            "Response JSON serializable",

            assert_json_compatible(response),
        )

        check(
            "Original invalid specification unchanged",

            raw_spec == original_spec,
        )

        invalid_reports.append({

            "case": case_name,

            "status": response["status"],

            "correctly_rejected": True,
        })

    # ========================================================
    # 19. ROOM ORDER INDEPENDENCE
    # ========================================================

    print("\n--- Room order independence ---")

    original_report = next(
        report

        for report in case_reports

        if report["case"]
        == "Three gardens with individual parents"
    )

    reversed_report = next(
        report

        for report in case_reports

        if report["case"]
        == "Reversed room ordering"
    )

    check(
        "Garden attachment mapping preserved",

        original_report["garden_attachment_mapping"]

        == reversed_report["garden_attachment_mapping"],
    )

    check(
        "Garden count preserved",

        original_report["gardens"]

        == reversed_report["gardens"],
    )

    check(
        "Unique contact count preserved",

        original_report["unique_contacts"]

        == reversed_report["unique_contacts"],
    )

    check(
        "Mandatory satisfaction preserved",

        original_report["mandatory_satisfaction"]

        == reversed_report["mandatory_satisfaction"],
    )

    # ========================================================
    # 20. FINAL COVERAGE
    # ========================================================

    print("\n--- Final garden coverage ---")

    check(
        "All seven valid configurations passed",

        len(case_reports) == 7,
    )

    check(
        "All three invalid configurations rejected",

        len(invalid_reports) == 3,
    )

    check(
        "All mandatory requirements satisfied",

        all(
            report["mandatory_satisfaction"] == 100.0

            for report in case_reports
        ),
    )

    check(
        "Original solver configuration unchanged",

        TEST_CONFIG == original_config,
    )

    # ========================================================
    # 21. REPORT GENERATION
    # ========================================================

    summary = {

        "version": "1.0",

        "stage": "multiple_gardens",

        "success": True,

        "valid_configurations": len(case_reports),

        "invalid_configurations_rejected":
            len(invalid_reports),

        "total_room_instances": sum(
            report["total_rooms"]
            for report in case_reports
        ),

        "total_garden_instances": sum(
            report["gardens"]
            for report in case_reports
        ),

        "total_outdoor_instances": sum(
            report["outdoor_rooms"]
            for report in case_reports
        ),

        "total_verified_garden_attachments": sum(
            report["garden_attachments"]
            for report in case_reports
        ),

        "total_checked_room_pairs": sum(
            report["checked_room_pairs"]
            for report in case_reports
        ),

        "total_unique_contacts": sum(
            report["unique_contacts"]
            for report in case_reports
        ),

        "total_mandatory_requirements": sum(
            report["mandatory_requirements"]
            for report in case_reports
        ),

        "average_mandatory_satisfaction": 100.0,

        "outdoor_exclusion_verified": True,

        "garden_perimeter_verified": True,

        "room_order_independence_verified": True,

        "doors_verified": False,

        "circulation_verified": False,

        "architectural_plan_complete": False,

        "tests_passed": passed,

        "case_reports": case_reports,

        "invalid_reports": invalid_reports,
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
        / "multiple_gardens_report_v1.json"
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

    print("\n===== MULTIPLE GARDEN SUMMARY =====")

    print(json.dumps(summary, indent=4))

    print("\nReport saved to:", report_path)

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll multiple garden connectivity tests passed!"
    )


if __name__ == "__main__":

    main()
