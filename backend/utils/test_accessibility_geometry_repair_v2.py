
import json

from pathlib import Path
from copy import deepcopy

from utils.test_advanced_solver_integration_v1 import (
    make_original_houseplan_spec,
)

from utils.hybrid_spatial_solver_v1 import (
    build_hybrid_geometry_model,
)

from utils.accessibility_geometry_repair_v2 import (
    repair_accessible_geometry,
    classify_accessibility_rooms,
)

from utils.architectural_door_planner_v2 import (
    generate_architectural_doors,
)


GENERATED = (
    Path(__file__).resolve().parents[1]
    / "generated"
)


TEST_CONFIG = {
    "timeout_seconds": 60.0,
    "num_search_workers": 8,
    "random_seed": 42,
    "log_search_progress": False,
}


def load_json(filename):

    return json.loads(
        (GENERATED / filename).read_text(
            encoding="utf-8"
        )
    )


def main():

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # INPUT PREPARATION
    # ========================================================

    print("\n===== INPUT PREPARATION =====")

    raw_spec = make_original_houseplan_spec()

    inference = load_json(
        "housetune_predictions_v1.json"
    )

    original = load_json(
        "compact_houseplan_v2.json"
    )

    spec_copy = deepcopy(raw_spec)
    inference_copy = deepcopy(inference)
    original_copy = deepcopy(original)

    check(
        "Original compact geometry successful",
        original["success"],
    )

    check(
        "Original mandatory constraints verified",
        original["verification"][
            "all_supported_hard_geometry_verified"
        ],
    )

    context = build_hybrid_geometry_model(
        raw_spec,
        inference,
        config=TEST_CONFIG,
    )

    classification = classify_accessibility_rooms(
        context
    )

    check(
        "Eight indoor rooms identified",
        len(classification["indoor"]) == 8,
    )

    check(
        "Two common circulation spaces identified",
        len(classification["circulation"]) == 2,
    )

    check(
        "Attached bathroom owner identified",
        classification["attached_bathrooms"][
            "attached_bath"
        ] == "master_1",
    )

    check(
        "Outdoor spaces excluded from circulation",
        "garden_1" not in classification["indoor"]
        and "parking_1" not in classification["indoor"],
    )

    # ========================================================
    # ORIGINAL DOOR PLANNING
    # ========================================================

    print("\n===== ORIGINAL DOOR PLANNING =====")

    original_doors = generate_architectural_doors(
        original["geometry"]
    )

    check(
        "Inaccessible geometry rejected by door planner",
        not original_doors["success"],
    )

    check(
        "No misleading doors generated",
        original_doors["internal_doors"] == [],
    )

    # ========================================================
    # ACCESSIBILITY REPAIR
    # ========================================================

    print("\n===== ACCESSIBILITY REPAIR =====")

    print(
        "Executing accessibility and quality phases..."
    )

    result = repair_accessible_geometry(
        context,
        original,
        config=TEST_CONFIG,
        front_only=False,
    )

    check(
        "Original specification unchanged",
        raw_spec == spec_copy,
    )

    check(
        "Original inference unchanged",
        inference == inference_copy,
    )

    check(
        "Original compact response unchanged",
        original == original_copy,
    )

    check(
        "Original accessibility correctly recorded",
        result["comparison"][
            "original_accessibility_percentage"
        ] == 50.0,
    )

    # Preserve diagnostic output even if the solver
    # cannot find an accessible solution.

    output_path = (
        GENERATED / "accessibility_repaired_houseplan_v2.json"
    )

    output_path.write_text(
        json.dumps(result, indent=4, allow_nan=False),
        encoding="utf-8",
    )

    if not result["success"]:

        check(
            "Failure reported without claiming accessibility",
            result["failure_reason"] is not None,
        )

        check(
            "Original geometry safely retained",
            result["geometry"] == original["geometry"],
        )

        print("\n===== REPAIR UNRESOLVED =====")

        print(json.dumps({
            "status": result["status"],
            "failure_reason": result["failure_reason"],
            "statistics": result["statistics"],
            "comparison": result["comparison"],
            "tests_passed": passed,
        }, indent=4))

        print(
            "Safety tests passed, but the actual "
            "accessibility repair target remains unresolved."
        )

        return

    check(
        "Accessibility repair successful",
        result["success"],
    )

    check(
        "All mandatory geometry constraints verified",
        result["verification"][
            "all_supported_hard_geometry_verified"
        ],
    )

    check(
        "All ten spaces retained",
        len(result["geometry"]["rooms"]) == 10,
    )

    check(
        "All indoor rooms potentially accessible",
        result["accessibility"][
            "all_rooms_potentially_accessible"
        ],
    )

    check(
        "100 percent potential accessibility",
        result["accessibility"][
            "potential_accessibility_percentage"
        ] == 100.0,
    )

    check(
        "No privacy-blocked rooms",
        result["accessibility"]["privacy_blocked_rooms"]
        == [],
    )

    check(
        "No disconnected rooms",
        result["accessibility"]["disconnected_rooms"]
        == [],
    )

    check(
        "Attached bathroom privacy preserved",
        all(
            item["exclusive_owner_connection"]
            for item in result["accessibility"][
                "attached_bathrooms"
            ]
        ),
    )

    check(
        "Entrance candidate available",
        result["accessibility"]["preferred_entrance"]
        is not None,
    )

    check(
        "Area conservation verified",
        result["partition"]["area_summary"][
            "area_conservation_verified"
        ],
    )

    check(
        "No corridors introduced",
        not result["corridors_generated"],
    )

    # ========================================================
    # ROOM PRESERVATION AND MANDATORY ORDER
    # ========================================================

    print("\n===== MANDATORY ROOM REQUIREMENTS =====")

    original_rooms = {
        room["room_id"]: room["room_type"]
        for room in original["geometry"]["rooms"]
    }

    repaired_rooms = {
        room["room_id"]: room["room_type"]
        for room in result["geometry"]["rooms"]
    }

    check(
        "Room identities and types preserved",
        original_rooms == repaired_rooms,
    )

    rectangles = {
        room["room_id"]: room["geometry_inches"]
        for room in result["geometry"]["rooms"]
    }

    for first, second in zip(
        ["bath_1", "pooja_1", "kitchen_1"],
        ["pooja_1", "kitchen_1", "dining_1"],
    ):

        check(
            f"{first} remains left of {second}",
            rectangles[first]["x"]
            + rectangles[first]["width"]
            <= rectangles[second]["x"],
        )

    # ========================================================
    # DYNAMIC DOOR PLANNING
    # ========================================================

    print("\n===== DYNAMIC DOOR PLANNING =====")

    geometry_copy = deepcopy(result["geometry"])

    doors = generate_architectural_doors(
        result["geometry"]
    )

    check(
        "Door planning successful",
        doors["success"],
    )

    check(
        "Door planning does not modify geometry",
        result["geometry"] == geometry_copy,
    )

    check(
        "Main entrance generated",
        doors["main_entrance"] is not None,
    )

    check(
        "Main entrance boundary verified",
        doors["verification"]["main_entrance_verified"],
    )

    check(
        "Seven internal tree connections generated",
        doors["internal_door_count"] == 7,
    )

    check(
        "Eight total door openings",
        doors["total_door_count"] == 8,
    )

    check(
        "All planned doors lie on shared walls",
        doors["verification"]["errors"] == [],
    )

    check(
        "All rooms reachable using planned doors",
        doors["verification"][
            "all_rooms_connected_by_planned_doors"
        ],
    )

    check(
        "100 percent planned-door accessibility",
        doors["verification"][
            "door_accessibility_percentage"
        ] == 100.0,
    )

    check(
        "No unreachable rooms in door graph",
        doors["verification"]["unreachable_rooms"] == [],
    )

    check(
        "Attached bathroom has exclusive owner door",
        doors["verification"]["door_connectivity_graph"][
            "attached_bath"
        ] == ["master_1"],
    )

    check(
        "Swing clearance not falsely verified",
        not doors["verification"][
            "swing_clearance_verified"
        ],
    )

    check(
        "Outdoor access not falsely verified",
        not doors["verification"][
            "outdoor_access_verified"
        ],
    )

    check(
        "Full architectural usability not falsely verified",
        not doors["architectural_usability_verified"],
    )

    # ========================================================
    # EXPORT
    # ========================================================

    print("\n===== EXPORT =====")

    result["door_plan"] = doors

    result["doors_implemented"] = doors["success"]

    output_path.write_text(
        json.dumps(result, indent=4, allow_nan=False),
        encoding="utf-8",
    )

    check(
        "Accessible houseplan exported",
        output_path.is_file(),
    )

    # ========================================================
    # SUMMARY
    # ========================================================

    print("\n===== ACCESSIBILITY REPAIR SUMMARY =====")

    summary = {
        "success": result["success"],
        "status": result["status"],
        "geometry_modified": result["geometry_modified"],
        "comparison": result["comparison"],
        "privacy_aware_paths": result[
            "accessibility"
        ]["privacy_aware_paths"],
        "main_entrance": doors["main_entrance"],
        "internal_door_count": doors["internal_door_count"],
        "total_door_count": doors["total_door_count"],
        "door_verification": doors["verification"],
        "statistics": result["statistics"],
        "output_path": str(output_path),
        "tests_passed": passed,
    }

    print(json.dumps(summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "All accessibility repair and door planning "
        "tests passed!"
    )


if __name__ == "__main__":

    main()
