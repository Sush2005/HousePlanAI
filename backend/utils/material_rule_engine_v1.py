
from utils.material_schema_v1 import (
    MATERIAL_CATEGORIES,
    SUPPORTED_ROOM_TYPES,
    validate_material_preferences,
)

from utils.material_knowledge_base_v1 import (
    load_material_knowledge_base,
)


# ============================================================
# 1. CONFIGURATION
# ============================================================

ENGINE_VERSION = "1.0"

SCORING_WEIGHTS = {
    "budget": 25,
    "climate": 25,
    "durability": 20,
    "maintenance": 15,
    "style": 10,
    "sustainability": 5,
}

MAINTENANCE_RANK = {
    "low": 1,
    "medium": 2,
    "high": 3,
}


# ============================================================
# 2. APPLICATION SAFETY FILTERS
# ============================================================

def check_application_suitability(
    material,
    room_type,
    category,
):

    material_id = material["id"]

    # A roof finish cannot replace a roof system.
    if category == "roofing":

        if material_id == "roof_cool_001":

            return False, (
                "Cool roof tiles are a supplementary "
                "roof finish, not a complete roof system."
            )

    # Wet-area flooring safety filter.
    if (
        category == "flooring"
        and room_type in ["Bathroom", "Kitchen"]
    ):

        if material_id != "floor_antiskid_001":

            return False, (
                "Wet-area flooring requires verified "
                "slip resistance."
            )

    # Main entrance door safety filter.
    if (
        category == "door"
        and room_type == "Building"
    ):

        if material_id not in {
            "door_steel_001",
            "door_economy_steel_001",
        }:

            return False, (
                "Main entrance doors require suitable "
                "exterior and security performance."
            )

    return True, None


# ============================================================
# 3. FILTER INDIVIDUAL MATERIAL
# ============================================================

def evaluate_material_eligibility(
    material,
    room_type,
    category,
    preferences,
):

    reasons = []

    if material["category"] != category:

        reasons.append(
            "Material category mismatch."
        )

    if room_type not in material["suitable_rooms"]:

        reasons.append(
            "Material is not listed for this room type."
        )

    if preferences["budget"] not in (
        material["budget_levels"]
    ):

        reasons.append(
            "Material does not match the selected budget."
        )

    climate = preferences["climate"]

    suitable_climates = (
        material["suitable_climates"]
    )

    if climate != "unknown":

        if (
            "all" not in suitable_climates
            and climate not in suitable_climates
        ):

            reasons.append(
                "Material does not match the selected climate."
            )

    suitable, reason = (
        check_application_suitability(
            material,
            room_type,
            category,
        )
    )

    if not suitable:

        reasons.append(reason)

    return {
        "eligible": not reasons,
        "reasons": reasons,
    }


# ============================================================
# 4. FILTER MATERIAL CANDIDATES
# ============================================================

def filter_material_candidates(
    knowledge_base,
    room_type,
    category,
    preferences,
):

    if room_type not in SUPPORTED_ROOM_TYPES:

        raise ValueError(
            f"Unsupported room type: {room_type}"
        )

    if category not in MATERIAL_CATEGORIES:

        raise ValueError(
            f"Unsupported material category: {category}"
        )

    preferences = validate_material_preferences(
        preferences
    )

    eligible = []
    rejected = []

    for material in knowledge_base["materials"]:

        if material["category"] != category:

            continue

        result = evaluate_material_eligibility(
            material,
            room_type,
            category,
            preferences,
        )

        if result["eligible"]:

            eligible.append(material)

        else:

            rejected.append({
                "material_id": material["id"],
                "name": material["name"],
                "reasons": result["reasons"],
            })

    return {
        "room_type": room_type,
        "category": category,
        "eligible_materials": eligible,
        "rejected_materials": rejected,
        "eligible_count": len(eligible),
        "rejected_count": len(rejected),
    }


# ============================================================
# 5. INDIVIDUAL SCORING FUNCTIONS
# ============================================================

def calculate_budget_score(
    material,
    preferences,
):

    if preferences["budget"] in (
        material["budget_levels"]
    ):

        return SCORING_WEIGHTS["budget"]

    return 0


def calculate_climate_score(
    material,
    preferences,
):

    climate = preferences["climate"]

    climates = material["suitable_climates"]

    weight = SCORING_WEIGHTS["climate"]

    # Unknown climate receives a neutral score.
    if climate == "unknown":

        return weight * 0.5

    if "all" in climates:

        return weight

    if climate in climates:

        return weight

    return 0


def calculate_durability_score(material):

    return (
        material["durability"] / 5
    ) * SCORING_WEIGHTS["durability"]


def calculate_maintenance_score(
    material,
    preferences,
):

    preferred_rank = MAINTENANCE_RANK[
        preferences["maintenance"]
    ]

    material_rank = MAINTENANCE_RANK[
        material["maintenance"]
    ]

    weight = SCORING_WEIGHTS["maintenance"]

    # Materials requiring equal or less maintenance
    # than the user accepts receive full points.
    if material_rank <= preferred_rank:

        return weight

    difference = (
        material_rank - preferred_rank
    )

    if difference == 1:

        return weight * 0.5

    return 0


def calculate_style_score(
    material,
    preferences,
):

    styles = material["styles"]

    weight = SCORING_WEIGHTS["style"]

    if (
        "all" in styles
        or preferences["style"] in styles
    ):

        return weight

    return 0


def calculate_sustainability_score(
    material,
    preferences,
):

    weight = SCORING_WEIGHTS[
        "sustainability"
    ]

    # No preference means no differentiation.
    if not preferences["eco_friendly"]:

        return weight

    if material["eco_friendly"]:

        return weight

    return 0


# ============================================================
# 6. COMPLETE MATERIAL SCORE
# ============================================================

def calculate_material_score(
    material,
    preferences,
):

    preferences = validate_material_preferences(
        preferences
    )

    breakdown = {

        "budget": calculate_budget_score(
            material,
            preferences,
        ),

        "climate": calculate_climate_score(
            material,
            preferences,
        ),

        "durability": calculate_durability_score(
            material
        ),

        "maintenance": calculate_maintenance_score(
            material,
            preferences,
        ),

        "style": calculate_style_score(
            material,
            preferences,
        ),

        "sustainability": (
            calculate_sustainability_score(
                material,
                preferences,
            )
        ),
    }

    breakdown = {
        key: round(value, 2)
        for key, value in breakdown.items()
    }

    total_score = round(
        sum(breakdown.values()),
        2,
    )

    return {
        "total_score": total_score,
        "maximum_score": 100,
        "score_breakdown": breakdown,
    }


# ============================================================
# 7. GENERATE DETERMINISTIC EXPLANATIONS
# ============================================================

def generate_material_explanation(
    material,
    preferences,
):

    reasons = []

    if preferences["budget"] in (
        material["budget_levels"]
    ):

        reasons.append(
            "Matches the selected budget category."
        )

    climate = preferences["climate"]

    if climate == "unknown":

        reasons.append(
            "Climate suitability requires confirmation."
        )

    elif (
        "all" in material["suitable_climates"]
        or climate in material["suitable_climates"]
    ):

        reasons.append(
            "Matches the catalogue's climate classification."
        )

    if material["durability"] >= 4:

        reasons.append(
            "Has a relatively high catalogue durability rating."
        )

    if (
        MAINTENANCE_RANK[material["maintenance"]]
        <= MAINTENANCE_RANK[preferences["maintenance"]]
    ):

        reasons.append(
            "Matches the accepted maintenance level."
        )

    if (
        "all" in material["styles"]
        or preferences["style"] in material["styles"]
    ):

        reasons.append(
            "Matches the selected architectural style."
        )

    if (
        preferences["eco_friendly"]
        and material["eco_friendly"]
    ):

        reasons.append(
            "Has a preliminary sustainability indicator."
        )

    return reasons


# ============================================================
# 8. RANK ELIGIBLE MATERIALS
# ============================================================

def rank_material_candidates(
    candidates,
    preferences,
):

    preferences = validate_material_preferences(
        preferences
    )

    ranked = []

    for material in candidates:

        score = calculate_material_score(
            material,
            preferences,
        )

        ranked.append({

            "material_id": material["id"],

            "name": material["name"],

            "category": material["category"],

            "description": material["description"],

            "score": score["total_score"],

            "score_breakdown": (
                score["score_breakdown"]
            ),

            "durability": material["durability"],

            "maintenance": material["maintenance"],

            "eco_friendly": material["eco_friendly"],

            "advantages": material["advantages"],

            "limitations": material["limitations"],

            "recommendation_reasons": (
                generate_material_explanation(
                    material,
                    preferences,
                )
            ),

            "sources": material.get(
                "sources",
                [],
            ),

            "source_verified": False,
        })

    # Deterministic tie-breaking.
    ranked.sort(
        key=lambda item: (
            -item["score"],
            -item["durability"],
            MAINTENANCE_RANK[item["maintenance"]],
            item["material_id"],
        )
    )

    for index, material in enumerate(
        ranked,
        start=1,
    ):

        material["rank"] = index

    return ranked


# ============================================================
# 9. PUBLIC RECOMMENDATION FUNCTION
# ============================================================

def recommend_materials_for_category(
    room_type,
    category,
    preferences,
    knowledge_base=None,
    top_k=3,
):

    if (
        type(top_k) is not int
        or top_k < 1
    ):

        raise ValueError(
            "top_k must be a positive integer."
        )

    preferences = validate_material_preferences(
        preferences
    )

    if knowledge_base is None:

        knowledge_base = (
            load_material_knowledge_base()
        )

    filtered = filter_material_candidates(
        knowledge_base,
        room_type,
        category,
        preferences,
    )

    ranked = rank_material_candidates(
        filtered["eligible_materials"],
        preferences,
    )

    selected = ranked[:top_k]

    warnings = [
        "Scores are heuristic preference-matching scores.",
        "Material properties require professional verification.",
        "Local availability and prices have not been verified.",
    ]

    if preferences["climate"] == "unknown":

        warnings.append(
            "Climate-specific suitability has not been confirmed."
        )

    if not selected:

        warnings.append(
            "No material matches all mandatory filters "
            "in the current catalogue."
        )

    return {

        "version": ENGINE_VERSION,

        "success": bool(selected),

        "status": (
            "success"
            if selected
            else "no_compatible_material"
        ),

        "room_type": room_type,

        "category": category,

        "preferences": preferences,

        "primary_recommendation": (
            selected[0]
            if selected
            else None
        ),

        "alternatives": selected[1:],

        "ranked_materials": selected,

        "eligible_count": (
            filtered["eligible_count"]
        ),

        "rejected_count": (
            filtered["rejected_count"]
        ),

        "rejected_materials": (
            filtered["rejected_materials"]
        ),

        "warnings": warnings,

        "recommendation_method": "rule_based",

        "external_api_required": False,

        "engineering_verified": False,
    }
