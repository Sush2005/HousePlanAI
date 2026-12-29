
import json

from pathlib import Path
from collections import Counter

from utils.material_schema_v1 import (
    MATERIAL_CATEGORIES,
    validate_material_knowledge_base,
)


# ============================================================
# 1. CONFIGURATION
# ============================================================

BACKEND_DIRECTORY = (
    Path(__file__).resolve().parents[1]
)

DEFAULT_KNOWLEDGE_BASE_PATH = (
    BACKEND_DIRECTORY
    / "configs"
    / "material_knowledge_base.json"
)


# ============================================================
# 2. LOAD AND VALIDATE KNOWLEDGE BASE
# ============================================================

def load_material_knowledge_base(
    file_path=None,
):

    path = (
        Path(file_path)
        if file_path is not None
        else DEFAULT_KNOWLEDGE_BASE_PATH
    )

    if not path.is_file():

        raise FileNotFoundError(
            f"Material knowledge base not found: {path}"
        )

    raw_data = json.loads(
        path.read_text(encoding="utf-8")
    )

    return validate_material_knowledge_base(
        raw_data
    )


# ============================================================
# 3. RETRIEVE ALL MATERIALS
# ============================================================

def get_all_materials(knowledge_base):

    return knowledge_base["materials"]


# ============================================================
# 4. RETRIEVE MATERIALS BY CATEGORY
# ============================================================

def get_materials_by_category(
    knowledge_base,
    category,
):

    if category not in MATERIAL_CATEGORIES:

        raise ValueError(
            f"Unsupported material category: "
            f"{category}"
        )

    return [

        material

        for material in knowledge_base["materials"]

        if material["category"] == category

    ]


# ============================================================
# 5. RETRIEVE MATERIALS BY ROOM TYPE
# ============================================================

def get_materials_by_room(
    knowledge_base,
    room_type,
):

    return [

        material

        for material in knowledge_base["materials"]

        if room_type in material["suitable_rooms"]

    ]


# ============================================================
# 6. RETRIEVE MATERIAL BY ID
# ============================================================

def get_material_by_id(
    knowledge_base,
    material_id,
):

    for material in knowledge_base["materials"]:

        if material["id"] == material_id:

            return material

    return None


# ============================================================
# 7. KNOWLEDGE BASE SUMMARY
# ============================================================

def summarize_material_knowledge_base(
    knowledge_base,
):

    materials = knowledge_base["materials"]

    category_counts = Counter(

        material["category"]

        for material in materials

    )

    room_counts = Counter(

        room_type

        for material in materials

        for room_type in material["suitable_rooms"]

    )

    missing_categories = [

        category

        for category in MATERIAL_CATEGORIES

        if category not in category_counts

    ]

    return {

        "version": knowledge_base["version"],

        "total_materials": len(materials),

        "total_categories": len(category_counts),

        "category_counts": dict(category_counts),

        "room_coverage": dict(room_counts),

        "missing_categories": missing_categories,

        "materials_with_sources": sum(

            bool(material.get("sources"))

            for material in materials

        ),

        "all_categories_available": (
            len(missing_categories) == 0
        ),
    }
