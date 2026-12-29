
import json

from copy import deepcopy

from pydantic import ValidationError

from utils.material_schema_v1 import (
    validate_material_preferences,
    validate_material_record,
    validate_material_knowledge_base,
)

from utils.material_knowledge_base_v1 import (
    load_material_knowledge_base,
    get_all_materials,
    get_materials_by_category,
    get_materials_by_room,
    get_material_by_id,
    summarize_material_knowledge_base,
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


def expect_validation_error(
    name,
    function,
    data,
):

    try:

        function(data)

    except ValidationError:

        check(name, True)

    else:

        check(name, False)


def main():

    print("=" * 60)
    print("MATERIAL KNOWLEDGE BASE V1 TEST")
    print("=" * 60)

    # --------------------------------------------------------
    # 1. Knowledge base loading
    # --------------------------------------------------------

    kb = load_material_knowledge_base()

    materials = get_all_materials(kb)

    summary = summarize_material_knowledge_base(kb)

    check(
        "Knowledge base loaded",
        isinstance(kb, dict),
    )

    check(
        "Correct version",
        kb["version"] == "1.0",
    )

    check(
    "Expanded material catalogue available",
    len(materials) >= 45,
    )

    check(
        "All nine categories available",
        summary["all_categories_available"],
    )

    check(
        "No missing categories",
        not summary["missing_categories"],
    )

    # --------------------------------------------------------
    # 2. Material retrieval
    # --------------------------------------------------------

    walls = get_materials_by_category(
        kb,
        "wall",
    )

    check(
    "Wall material retrieval",
    len(walls) >= 5,
    )

    kitchen_materials = get_materials_by_room(
        kb,
        "Kitchen",
    )

    check(
        "Kitchen material retrieval",
        len(kitchen_materials) > 0,
    )

    bathroom_materials = get_materials_by_room(
        kb,
        "Bathroom",
    )

    check(
        "Bathroom material retrieval",
        len(bathroom_materials) > 0,
    )

    garden_materials = get_materials_by_room(
        kb,
        "Garden",
    )

    check(
        "Garden material retrieval",
        len(garden_materials) > 0,
    )

    material = get_material_by_id(
        kb,
        "wall_aac_001",
    )

    check(
        "Material ID lookup",
        material is not None
        and material["name"] == "AAC Blocks",
    )

    check(
        "Unknown material ID",
        get_material_by_id(
            kb,
            "invalid_material",
        ) is None,
    )

    # --------------------------------------------------------
    # 3. Valid user preferences
    # --------------------------------------------------------

    preferences = validate_material_preferences({

        "location": "Chennai",
        "budget": "Standard",
        "climate": "Hot and humid".replace(
            " and ",
            " ",
        ),
        "style": "Modern",
        "maintenance": "Low",
        "eco_friendly": True,
    })

    check(
        "Valid preferences accepted",
        preferences["location"] == "Chennai",
    )

    check(
        "Budget normalized",
        preferences["budget"] == "standard",
    )

    check(
        "Climate normalized",
        preferences["climate"] == "hot_humid",
    )

    check(
        "Style normalized",
        preferences["style"] == "modern",
    )

    check(
        "Maintenance normalized",
        preferences["maintenance"] == "low",
    )

    check(
        "Eco-friendly preference preserved",
        preferences["eco_friendly"] is True,
    )

    defaults = validate_material_preferences({
        "location": "Madurai",
    })

    check(
        "Default preferences applied",
        defaults["budget"] == "standard"
        and defaults["climate"] == "unknown",
    )

    # --------------------------------------------------------
    # 4. Invalid user preferences
    # --------------------------------------------------------

    expect_validation_error(
        "Invalid budget rejected",
        validate_material_preferences,
        {
            "location": "Chennai",
            "budget": "luxury",
        },
    )

    expect_validation_error(
        "Invalid climate rejected",
        validate_material_preferences,
        {
            "location": "Chennai",
            "climate": "invalid",
        },
    )

    expect_validation_error(
        "Empty location rejected",
        validate_material_preferences,
        {
            "location": "",
        },
    )

    expect_validation_error(
        "Unknown preference field rejected",
        validate_material_preferences,
        {
            "location": "Chennai",
            "cost_estimation": True,
        },
    )

    expect_validation_error(
        "Invalid boolean rejected",
        validate_material_preferences,
        {
            "location": "Chennai",
            "eco_friendly": "yes",
        },
    )

    # --------------------------------------------------------
    # 5. Invalid material records
    # --------------------------------------------------------

    invalid_material = deepcopy(materials[0])

    invalid_material["durability"] = 10

    expect_validation_error(
        "Invalid durability rejected",
        validate_material_record,
        invalid_material,
    )

    invalid_material = deepcopy(materials[0])

    invalid_material["category"] = "unknown"

    expect_validation_error(
        "Invalid material category rejected",
        validate_material_record,
        invalid_material,
    )

    invalid_material = deepcopy(materials[0])

    invalid_material["suitable_rooms"] = [
        "Balcony"
    ]

    expect_validation_error(
        "Unsupported room type rejected",
        validate_material_record,
        invalid_material,
    )

    invalid_material = deepcopy(materials[0])

    invalid_material["budget_levels"] = []

    expect_validation_error(
        "Empty budget list rejected",
        validate_material_record,
        invalid_material,
    )

    invalid_material = deepcopy(materials[0])

    invalid_material["advantages"] = [""]

    expect_validation_error(
        "Empty advantage rejected",
        validate_material_record,
        invalid_material,
    )

    duplicate_kb = deepcopy(kb)

    duplicate_kb["materials"].append(
        deepcopy(materials[0])
    )

    expect_validation_error(
        "Duplicate material IDs rejected",
        validate_material_knowledge_base,
        duplicate_kb,
    )

    # --------------------------------------------------------
    # 6. Summary
    # --------------------------------------------------------

    print("\nKNOWLEDGE BASE SUMMARY")

    print(
        json.dumps(
            summary,
            indent=4,
        )
    )

    print("\n" + "=" * 60)
    print("FINAL TEST SUMMARY")
    print("=" * 60)

    print("Passed:", passed)
    print("Failed:", failed)
    print("Total:", passed + failed)

    if failed:

        raise SystemExit(1)


    # --------------------------------------------------------
    # Additional material coverage tests
    # --------------------------------------------------------

    required_coverage = {

        "Building": [
            "wall",
            "roofing",
            "door",
            "wall_finish",
            "waterproofing",
        ],

        "LivingRoom": [
            "flooring",
            "window",
            "wall_finish",
        ],

        "MasterRoom": [
            "flooring",
            "door",
            "window",
            "wall_finish",
        ],

        "CommonRoom": [
            "flooring",
            "door",
            "window",
            "wall_finish",
        ],

        "Kitchen": [
            "flooring",
            "door",
            "window",
            "wall_finish",
            "countertop",
            "waterproofing",
        ],

        "Bathroom": [
            "flooring",
            "door",
            "window",
            "wall_finish",
            "waterproofing",
        ],

        "DiningRoom": [
            "flooring",
            "window",
            "wall_finish",
        ],

        "PoojaRoom": [
            "flooring",
            "wall_finish",
        ],

        "Storage": [
            "flooring",
            "door",
            "wall_finish",
        ],

        "Garden": [
            "outdoor_surface",
        ],

        "Parking": [
            "outdoor_surface",
        ],
    }

    for room_type, categories in required_coverage.items():

        room_materials = get_materials_by_room(
            kb,
            room_type,
        )

        available_categories = {
            material["category"]
            for material in room_materials
        }

        for category in categories:

            check(
                f"{room_type}: {category} coverage",
                category in available_categories,
            )

    # Every material category should have alternatives.

    for category in summary["category_counts"]:

        category_materials = get_materials_by_category(
            kb,
            category,
        )

        check(
            f"{category}: multiple alternatives",
            len(category_materials) >= 2,
        )

    # Verify overall budget coverage.

    for budget in [
        "economy",
        "standard",
        "premium",
    ]:

        budget_materials = [

            material

            for material in materials

            if budget in material["budget_levels"]

        ]

        check(
            f"{budget}: material availability",
            len(budget_materials) > 0,
        )
    


if __name__ == "__main__":

    main()
