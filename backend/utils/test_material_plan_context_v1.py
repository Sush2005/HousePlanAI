
import json
import argparse

from pathlib import Path

from utils.material_plan_context_v1 import (
    build_material_plan_context,
)

from utils.material_requirement_planner_v1 import (
    build_material_requirements,
)


passed = 0
failed = 0


def check(name, condition):

    global passed, failed

    if condition:

        passed += 1

        print(f"[PASS] {name}")

    else:

        failed += 1

        print(f"[FAIL] {name}")


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--floorplan",
        required=True,
    )

    args = parser.parse_args()

    path = Path(args.floorplan)

    print("=" * 60)
    print("MATERIAL PLAN CONTEXT TEST")
    print("=" * 60)

    context = build_material_plan_context(path)

    requirements = build_material_requirements(
        context
    )

    # --------------------------------------------------------
    # 1. Actual sample floor plan verification
    # --------------------------------------------------------

    check(
        "Plan context generated",
        context["success"],
    )

    check(
        "House type identified",
        context["house_type"] == "2BHK",
    )

    check(
        "Plot area preserved",
        context["plot"]["area_sqft"] == 1200,
    )

    check(
        "Building area preserved",
        context["building"]["area_sqft"] == 580,
    )

    check(
        "Seven rooms extracted",
        context["room_count"] == 7,
    )

    check(
        "Two bedrooms identified",
        context["bedroom_count"] == 2,
    )

    check(
        "Two bathrooms identified",
        context["room_counts"]["Bathroom"] == 2,
    )

    check(
        "No outdoor spaces invented",
        context["outdoor_space_count"] == 0,
    )

    check(
        "Seven doors extracted",
        context["door_count"] == 7,
    )

    check(
        "Six internal doors extracted",
        context["internal_door_count"] == 6,
    )

    check(
        "Main entrance identified",
        context["main_entrance_count"] == 1,
    )

    check(
        "Six window candidates extracted",
        context["window_count"] == 6,
    )

    check(
        "Twenty-two walls extracted",
        context["wall_count"] == 22,
    )

    room_map = {
        room["room_id"]: room
        for room in context["rooms"]
    }

    check(
        "Attached bathroom identified",
        room_map["bathroom_1"]["attached_to"]
        == "master_1",
    )

    check(
        "Living room entrance identified",
        room_map["living_1"]["has_main_entrance"],
    )

    check(
        "Missing bathroom window identified",
        room_map["bathroom_2"]["window_count"] == 0,
    )

    check(
        "Missing ventilation warning generated",
        any(
            "bathroom_2" in warning
            for warning in context["warnings"]
        ),
    )

    check(
        "Construction readiness not overstated",
        context["construction_ready"] is False,
    )

    # --------------------------------------------------------
    # 2. Material requirement verification
    # --------------------------------------------------------

    all_requirements = requirements["requirements"]

    check(
        "Material requirements generated",
        requirements["success"],
    )

    check(
        "Four building requirements generated",
        requirements["building_requirement_count"]
        == 4,
    )

    check(
    "Twenty-four room requirements generated",
    requirements["room_requirement_count"] == 24,
    )

    check(
        "Seven physical door requirements generated",
        requirements["door_requirement_count"]
        == 7,
    )

    check(
    "Thirty-five total requirements generated",
    requirements["total_requirements"] == 35,
    )

    check(
        "Unique material requirement IDs",
        len({
            item["requirement_id"]
            for item in all_requirements
        }) == len(all_requirements),
    )

    check(
        "No nonexistent bathroom window recommended",
        not any(
            item["requirement_id"]
            == "bathroom_2_window"
            for item in all_requirements
        ),
    )

    check(
        "Kitchen countertop requirement generated",
        any(
            item["requirement_id"]
            == "kitchen_1_countertop"
            for item in all_requirements
        ),
    )

    check(
        "No outdoor material requirements invented",
        not any(
            item["category"] == "outdoor_surface"
            for item in all_requirements
        ),
    )

    bathroom_doors = [
        item
        for item in requirements["door_requirements"]
        if item["room_type"] == "Bathroom"
    ]

    check(
        "Wet-area door priority preserved",
        len(bathroom_doors) == 2,
    )

    check(
        "Entrance treated as building-level door",
        any(
            item["room_type"] == "Building"
            and item["context"]["door_type"]
            == "main_entrance"
            for item in requirements["door_requirements"]
        ),
    )

    check(
        "Window recommendations remain conditional",
        all(
            item["context"].get("conditional")
            is True
            for item in all_requirements
            if item["category"] == "window"
        ),
    )

    # --------------------------------------------------------
    # 3. Display extracted information
    # --------------------------------------------------------

    print("\nHOUSE CONTEXT")

    print("House type:", context["house_type"])
    print("Rooms:", context["room_count"])
    print("Doors:", context["door_count"])
    print("Windows:", context["window_count"])

    print("\nMATERIAL REQUIREMENTS")

    for item in all_requirements:

        print(
            f"{item['requirement_id']} "
            f"-> {item['room_type']} "
            f"-> {item['category']}"
        )

    print("\nWARNINGS")

    for warning in context["warnings"]:

        print("-", warning)

    # --------------------------------------------------------
    # 4. Save generated outputs
    # --------------------------------------------------------

    output_directory = (
        path.parent / "material_recommendations"
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    outputs = {
        "material_plan_context.json": context,
        "material_requirements.json": requirements,
    }

    for filename, data in outputs.items():

        output_path = output_directory / filename

        output_path.write_text(
            json.dumps(
                data,
                indent=4,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        print("\nSaved:", output_path)

    # --------------------------------------------------------
    # 5. Final summary
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("FINAL TEST SUMMARY")
    print("=" * 60)

    print("Passed:", passed)
    print("Failed:", failed)
    print("Total:", passed + failed)

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
