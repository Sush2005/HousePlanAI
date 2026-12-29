
from utils.material_knowledge_base_v1 import (
    load_material_knowledge_base,
)

from utils.material_schema_v1 import (
    validate_material_knowledge_base,
)


DOCUMENT_VERSION = "1.0"


# ============================================================
# 1. HUMAN-READABLE LABELS
# ============================================================

ROOM_LABELS = {
    "Building": "Building",
    "LivingRoom": "Living room",
    "MasterRoom": "Master bedroom",
    "CommonRoom": "Common bedroom",
    "Kitchen": "Kitchen",
    "Bathroom": "Bathroom",
    "DiningRoom": "Dining room",
    "PoojaRoom": "Pooja room",
    "Storage": "Storage room",
    "Garden": "Garden",
    "Parking": "Car parking",
}

CATEGORY_LABELS = {
    "wall": "Wall construction",
    "flooring": "Flooring",
    "roofing": "Roofing",
    "door": "Doors",
    "window": "Windows",
    "wall_finish": "Wall finishes",
    "waterproofing": "Waterproofing",
    "countertop": "Kitchen countertops",
    "outdoor_surface": "Outdoor surfaces",
}


# ============================================================
# 2. TEXT FORMATTING
# ============================================================

def format_values(values):

    return ", ".join(
        value.replace("_", " ")
        for value in values
    )


# ============================================================
# 3. CONVERT MATERIAL TO DOCUMENT
# ============================================================

def convert_material_to_document(material):

    room_names = [
        ROOM_LABELS.get(room, room)
        for room in material["suitable_rooms"]
    ]

    climate_text = (
        "All catalogue climate categories"
        if "all" in material["suitable_climates"]
        else format_values(
            material["suitable_climates"]
        )
    )

    style_text = (
        "All architectural styles"
        if "all" in material["styles"]
        else format_values(material["styles"])
    )

    sustainability_text = (
        "Preliminary positive sustainability indicator"
        if material["eco_friendly"]
        else "No positive sustainability indicator recorded"
    )

    sections = [
        f"Material: {material['name']}",

        f"Category: "
        f"{CATEGORY_LABELS[material['category']]}",

        f"Description: {material['description']}",

        f"Suitable rooms: "
        f"{', '.join(room_names)}",

        f"Budget categories: "
        f"{format_values(material['budget_levels'])}",

        f"Climate compatibility: {climate_text}",

        f"Architectural styles: {style_text}",

        f"Catalogue durability rating: "
        f"{material['durability']} out of 5",

        f"Maintenance requirement: "
        f"{material['maintenance']}",

        f"Sustainability: {sustainability_text}",

        f"Advantages: "
        f"{'; '.join(material['advantages'])}",

        f"Limitations: "
        f"{'; '.join(material['limitations'])}",
    ]

    document_text = "\n".join(sections)

    return {
        "id": material["id"],

        "text": document_text,

        "metadata": {
            "material_id": material["id"],
            "name": material["name"],
            "category": material["category"],
            "durability": material["durability"],
            "maintenance": material["maintenance"],
            "eco_friendly": material["eco_friendly"],
            "has_sources": bool(
                material.get("sources")
            ),
            "source_verified": False,
            "document_version": DOCUMENT_VERSION,
        },

        "sources": material.get("sources", []),
    }


# ============================================================
# 4. BUILD ALL MATERIAL DOCUMENTS
# ============================================================

def build_material_documents(knowledge_base=None):

    if knowledge_base is None:

        knowledge_base = (
            load_material_knowledge_base()
        )

    knowledge_base = (
        validate_material_knowledge_base(
            knowledge_base
        )
    )

    documents = [
        convert_material_to_document(material)
        for material in knowledge_base["materials"]
    ]

    return documents


# ============================================================
# 5. RETRIEVE DOCUMENT BY ID
# ============================================================

def get_material_document(documents, material_id):

    for document in documents:

        if document["id"] == material_id:

            return document

    return None


# ============================================================
# 6. BUILD SEMANTIC SEARCH QUERY
# ============================================================

def build_material_search_query(
    room_type,
    category,
    preferences,
):

    room_label = ROOM_LABELS[room_type]

    category_label = CATEGORY_LABELS[category]

    sustainability = (
        "Prefer environmentally responsible materials."
        if preferences["eco_friendly"]
        else "No specific sustainability preference."
    )

    climate = (
        "Climate conditions are unknown."
        if preferences["climate"] == "unknown"
        else (
            f"Climate: "
            f"{preferences['climate'].replace('_', ' ')}."
        )
    )

    return (
        f"Suitable {category_label} materials "
        f"for a residential {room_label}. "
        f"Budget: {preferences['budget']}. "
        f"{climate} "
        f"Architectural style: "
        f"{preferences['style']}. "
        f"Preferred maintenance: "
        f"{preferences['maintenance']}. "
        f"Prefer durable and practical materials. "
        f"{sustainability} "
        f"Consider advantages and limitations."
    )
