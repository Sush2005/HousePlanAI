
import json
import shutil

from pathlib import Path

from utils.material_schema_v1 import (
    validate_material_knowledge_base,
)

from utils.material_knowledge_base_v1 import (
    load_material_knowledge_base,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

KNOWLEDGE_BASE_PATH = (
    BACKEND_DIR
    / "configs"
    / "material_knowledge_base.json"
)

BACKUP_PATH = (
    BACKEND_DIR
    / "configs"
    / "material_knowledge_base_pre_refinement.json"
)


# ============================================================
# 1. ADDITIONAL MATERIAL RECORDS
# ============================================================

ADDITIONAL_MATERIALS = [

    {
        "id": "door_economy_steel_001",

        "name": "Economy Steel Entrance Door",

        "category": "door",

        "description": (
            "A basic steel exterior door assembly "
            "considered as an economical residential "
            "entrance option, subject to product-level "
            "security and weather resistance verification."
        ),

        "suitable_rooms": [
            "Building"
        ],

        "budget_levels": [
            "economy"
        ],

        "suitable_climates": [
            "all"
        ],

        "styles": [
            "all"
        ],

        "durability": 4,

        "maintenance": "medium",

        "eco_friendly": False,

        "advantages": [
            "Potential economical entrance option.",
            "Steel construction can provide durability.",
            "Protective coatings can reduce corrosion.",
        ],

        "limitations": [
            "Verify security performance of the complete door assembly.",
            "Protective coating and corrosion resistance must suit local climate.",
            "Verify frame, hinges, locking hardware and installation.",
            "Actual affordability and local availability are unverified.",
        ],

        "sources": [],
    },

    {
        "id": "door_aluminium_bathroom_001",

        "name": "Aluminium-Framed Bathroom Door",

        "category": "door",

        "description": (
            "An aluminium-framed interior door with "
            "a moisture-resistant infill panel, intended "
            "for bathroom applications."
        ),

        "suitable_rooms": [
            "Bathroom"
        ],

        "budget_levels": [
            "standard",
            "premium",
        ],

        "suitable_climates": [
            "all"
        ],

        "styles": [
            "modern",
            "minimalist",
            "contemporary",
        ],

        "durability": 4,

        "maintenance": "low",

        "eco_friendly": False,

        "advantages": [
            "Suitable candidate for moisture-prone interiors.",
            "Generally straightforward surface cleaning.",
            "Available in different panel and frame configurations.",
        ],

        "limitations": [
            "Verify corrosion resistance of frame and hardware.",
            "Ensure adequate bathroom privacy.",
            "Any glazing must meet applicable safety requirements.",
            "Verify panel moisture resistance and installation details.",
        ],

        "sources": [],
    },

    {
        "id": "door_premium_laminate_001",

        "name": "Premium Laminate-Finished Door",

        "category": "door",

        "description": (
            "An interior door assembly with a laminate "
            "surface and suitable moisture-resistant "
            "core, considered for premium kitchen "
            "and other interior applications."
        ),

        "suitable_rooms": [
            "Kitchen",
            "MasterRoom",
            "CommonRoom",
            "DiningRoom",
            "LivingRoom",
            "Storage",
        ],

        "budget_levels": [
            "premium"
        ],

        "suitable_climates": [
            "all"
        ],

        "styles": [
            "modern",
            "minimalist",
            "contemporary",
        ],

        "durability": 4,

        "maintenance": "low",

        "eco_friendly": False,

        "advantages": [
            "Potentially easy-to-clean finished surface.",
            "Wide range of decorative finishes.",
            "Suitable candidate for coordinated interior design.",
        ],

        "limitations": [
            "Verify moisture resistance of the complete door assembly.",
            "Protect exposed edges and joints from water.",
            "Verify heat exposure and applicable fire requirements.",
            "Not automatically suitable for exterior or security applications.",
        ],

        "sources": [],
    },

]


# ============================================================
# 2. UPDATE KNOWLEDGE BASE
# ============================================================

def refine_knowledge_base():

    knowledge_base = load_material_knowledge_base()

    existing_ids = {

        material["id"]

        for material in knowledge_base["materials"]

    }

    original_count = len(
        knowledge_base["materials"]
    )

    added = []

    for material in ADDITIONAL_MATERIALS:

        if material["id"] in existing_ids:

            print(
                "[ALREADY EXISTS]",
                material["name"],
            )

            continue

        knowledge_base["materials"].append(
            material
        )

        existing_ids.add(
            material["id"]
        )

        added.append(
            material["name"]
        )

    # Validate before modifying the existing file.

    validated = validate_material_knowledge_base(
        knowledge_base
    )

    if not added:

        print("\nNo new materials required.")

        return validated

    # Preserve original knowledge base.

    if not BACKUP_PATH.exists():

        shutil.copy2(
            KNOWLEDGE_BASE_PATH,
            BACKUP_PATH,
        )

        print("Backup saved:", BACKUP_PATH)

    # Write temporary file first.

    temporary_path = (
        KNOWLEDGE_BASE_PATH.with_suffix(".tmp")
    )

    temporary_path.write_text(

        json.dumps(
            validated,
            indent=4,
            ensure_ascii=False,
        ),

        encoding="utf-8",

    )

    temporary_path.replace(
        KNOWLEDGE_BASE_PATH
    )

    print("\n" + "=" * 60)
    print("KNOWLEDGE BASE REFINEMENT")
    print("=" * 60)

    for name in added:

        print("[ADDED]", name)

    print("\nOriginal materials:", original_count)

    print("New materials:", len(added))

    print(
        "Total materials:",
        len(validated["materials"]),
    )

    print("Schema validation: PASSED")

    print("Knowledge base:", KNOWLEDGE_BASE_PATH)

    return validated


if __name__ == "__main__":

    refine_knowledge_base()
