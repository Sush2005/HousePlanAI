
import json

from pathlib import Path
from collections import Counter

from utils.material_schema_v1 import (
    validate_material_knowledge_base,
)

from utils.material_knowledge_base_v1 import (
    load_material_knowledge_base,
    DEFAULT_KNOWLEDGE_BASE_PATH,
    summarize_material_knowledge_base,
)


# ============================================================
# 1. COMMON CONSTANTS
# ============================================================

ALL_BUDGETS = ["economy", "standard", "premium"]

ALL_CLIMATES = ["all"]

ALL_STYLES = ["all"]

DRY_ROOMS = [
    "LivingRoom",
    "MasterRoom",
    "CommonRoom",
    "DiningRoom",
    "PoojaRoom",
    "Storage",
]

INDOOR_ROOMS = DRY_ROOMS + [
    "Kitchen",
    "Bathroom",
]

WINDOW_ROOMS = [
    "LivingRoom",
    "MasterRoom",
    "CommonRoom",
    "DiningRoom",
    "Kitchen",
    "Bathroom",
]


# ============================================================
# 2. MATERIAL RECORD BUILDER
# ============================================================

def make_material(
    material_id,
    name,
    category,
    description,
    rooms,
    budgets,
    durability,
    maintenance,
    advantages,
    limitations,
    climates=None,
    styles=None,
    eco_friendly=False,
):

    return {
        "id": material_id,
        "name": name,
        "category": category,
        "description": description,
        "suitable_rooms": rooms,
        "budget_levels": budgets,
        "suitable_climates": climates or ALL_CLIMATES,
        "styles": styles or ALL_STYLES,
        "durability": durability,
        "maintenance": maintenance,
        "eco_friendly": eco_friendly,
        "advantages": advantages,
        "limitations": limitations,
        "sources": [],
    }


# ============================================================
# 3. WALL MATERIALS
# ============================================================

def build_wall_materials():

    return [

        make_material(
            "wall_red_brick_001",
            "Red Clay Bricks",
            "wall",
            "Traditional fired clay masonry units used in residential walls.",
            ["Building"],
            ["economy", "standard"],
            4,
            "low",
            [
                "Widely used construction material",
                "Good durability",
                "Suitable for traditional construction",
            ],
            [
                "Relatively heavy",
                "Firing consumes energy",
                "Quality varies by manufacturer",
            ],
        ),

        make_material(
            "wall_fly_ash_001",
            "Fly Ash Bricks",
            "wall",
            "Manufactured masonry bricks containing fly ash and suitable binding materials.",
            ["Building"],
            ["economy", "standard"],
            4,
            "low",
            [
                "Can utilize industrial by-products",
                "Uniform dimensions",
                "Potentially reduced mortar consumption",
            ],
            [
                "Requires quality-controlled manufacturing",
                "Availability varies by region",
                "Strength must be verified",
            ],
            eco_friendly=True,
        ),

        make_material(
            "wall_concrete_block_001",
            "Concrete Blocks",
            "wall",
            "Solid or hollow concrete masonry blocks for appropriately designed walls.",
            ["Building"],
            ["economy", "standard"],
            4,
            "low",
            [
                "Available in multiple sizes",
                "Efficient masonry installation",
                "Good durability when correctly specified",
            ],
            [
                "Thermal performance depends on block design",
                "Requires appropriate moisture protection",
            ],
        ),

        make_material(
            "wall_cseb_001",
            "Compressed Stabilized Earth Blocks",
            "wall",
            "Compressed soil blocks stabilized using suitable binding materials.",
            ["Building"],
            ["standard", "premium"],
            3,
            "medium",
            [
                "Potential use of local soil",
                "Potential reduction in embodied energy",
                "Natural architectural appearance",
            ],
            [
                "Requires suitable soil and quality testing",
                "Needs careful moisture protection",
                "Requires experienced construction professionals",
            ],
            climates=["hot_dry", "moderate"],
            styles=["traditional", "contemporary"],
            eco_friendly=True,
        ),
    ]


# ============================================================
# 4. FLOORING MATERIALS
# ============================================================

def build_flooring_materials():

    return [

        make_material(
            "floor_ceramic_001",
            "Ceramic Floor Tiles",
            "flooring",
            "Affordable ceramic tiles manufactured for residential floor applications.",
            DRY_ROOMS + ["Kitchen"],
            ["economy", "standard"],
            3,
            "low",
            ["Affordable options", "Easy cleaning"],
            [
                "May chip under heavy impact",
                "Wet-area use requires suitable slip resistance",
            ],
        ),

        make_material(
            "floor_antiskid_001",
            "Slip-Resistant Floor Tiles",
            "flooring",
            "Textured floor tiles intended for wet areas with appropriate slip-resistance ratings.",
            ["Bathroom", "Kitchen"],
            ALL_BUDGETS,
            4,
            "low",
            [
                "Improved grip when appropriately rated",
                "Suitable for wet-area flooring",
            ],
            [
                "Texture may require additional cleaning",
                "Product slip-resistance rating must be verified",
            ],
        ),

        make_material(
            "floor_granite_001",
            "Granite Flooring",
            "flooring",
            "Natural stone flooring suitable for residential interiors.",
            DRY_ROOMS + ["Kitchen"],
            ["standard", "premium"],
            5,
            "medium",
            ["High durability", "Natural stone appearance"],
            [
                "Heavy material",
                "Polished surfaces may be slippery",
                "May require sealing",
            ],
        ),

        make_material(
            "floor_marble_001",
            "Marble Flooring",
            "flooring",
            "Decorative natural stone flooring with distinctive patterns.",
            [
                "LivingRoom",
                "MasterRoom",
                "CommonRoom",
                "DiningRoom",
                "PoojaRoom",
            ],
            ["premium"],
            4,
            "high",
            ["Premium appearance", "Natural variation"],
            [
                "Sensitive to acidic substances",
                "Requires regular maintenance",
            ],
        ),

        make_material(
            "floor_terracotta_001",
            "Terracotta Floor Tiles",
            "flooring",
            "Traditional fired clay tiles with warm earthy colours.",
            DRY_ROOMS,
            ["economy", "standard"],
            3,
            "medium",
            ["Traditional appearance", "Natural texture"],
            [
                "Porous varieties require sealing",
                "May absorb stains without protection",
            ],
            styles=["traditional", "contemporary"],
        ),

        make_material(
            "floor_engineered_wood_001",
            "Engineered Wood Flooring",
            "flooring",
            "Layered wood flooring designed for suitable dry interior environments.",
            ["LivingRoom", "MasterRoom", "CommonRoom"],
            ["premium"],
            3,
            "medium",
            ["Warm appearance", "Comfortable interior finish"],
            [
                "Sensitive to prolonged moisture exposure",
                "Requires suitable indoor humidity conditions",
            ],
            climates=["moderate", "cold", "hot_dry"],
            styles=["modern", "minimalist", "contemporary"],
        ),

        make_material(
            "floor_kota_001",
            "Kota Stone Flooring",
            "flooring",
            "Natural limestone flooring commonly used in residential and commercial interiors.",
            DRY_ROOMS,
            ["economy", "standard"],
            4,
            "medium",
            ["Durable", "Natural appearance"],
            [
                "Requires proper polishing and installation",
                "Surface finish affects slip resistance",
            ],
        ),
    ]


# ============================================================
# 5. ROOFING MATERIALS
# ============================================================

def build_roofing_materials():

    return [

        make_material(
            "roof_rcc_001",
            "RCC Roof System",
            "roofing",
            "Reinforced concrete roof system requiring professional structural design.",
            ["Building"],
            ALL_BUDGETS,
            5,
            "medium",
            [
                "Suitable for many flat-roof designs",
                "Durable when properly designed",
            ],
            [
                "Requires structural engineering",
                "Requires waterproofing and drainage",
                "May require thermal insulation",
            ],
        ),

        make_material(
            "roof_metal_001",
            "Insulated Metal Roofing",
            "roofing",
            "Metal roofing system combined with appropriate thermal insulation.",
            ["Building"],
            ["standard", "premium"],
            4,
            "medium",
            ["Relatively lightweight", "Potential thermal benefits"],
            [
                "Requires suitable support and fastening",
                "Corrosion and condensation must be controlled",
            ],
        ),

        make_material(
            "roof_cool_001",
            "Cool Roof Tile Finish",
            "roofing",
            "Reflective roof surface finish installed over a compatible roof system.",
            ["Building"],
            ["standard", "premium"],
            3,
            "medium",
            ["Potential reduction in solar heat absorption"],
            [
                "Not a standalone structural roof",
                "Reflective performance depends on product and maintenance",
            ],
            climates=["hot_humid", "hot_dry"],
        ),
    ]


# ============================================================
# 6. DOOR MATERIALS
# ============================================================

def build_door_materials():

    return [

        make_material(
            "door_flush_001",
            "Flush Doors",
            "door",
            "Flat-faced residential interior doors with suitable engineered cores.",
            DRY_ROOMS + ["Kitchen"],
            ["economy", "standard"],
            3,
            "low",
            ["Simple appearance", "Affordable variants"],
            [
                "Ordinary interior grades are unsuitable for prolonged moisture exposure",
                "Exterior use requires an appropriate grade",
            ],
        ),

        make_material(
            "door_solid_wood_001",
            "Solid Wood Doors",
            "door",
            "Traditional solid timber doors with suitable protective finishes.",
            DRY_ROOMS,
            ["premium"],
            4,
            "high",
            ["Natural appearance", "Repairable surface"],
            [
                "Requires moisture and termite protection",
                "May expand or contract with humidity",
            ],
        ),

        make_material(
            "door_pvc_001",
            "PVC Doors",
            "door",
            "Polymer doors commonly used for suitable wet-area interior applications.",
            ["Bathroom", "Storage"],
            ["economy", "standard"],
            3,
            "low",
            ["Moisture resistant", "Easy cleaning"],
            [
                "Limited security performance",
                "Not recommended as a main entrance door",
            ],
        ),

        make_material(
            "door_steel_001",
            "Steel Security Doors",
            "door",
            "Steel door assemblies intended for suitably specified residential entrance applications.",
            ["Building"],
            ["standard", "premium"],
            5,
            "medium",
            ["Potentially strong security performance"],
            [
                "Requires suitable locks and frames",
                "Requires corrosion protection",
            ],
        ),
    ]


# ============================================================
# 7. WINDOW MATERIALS
# ============================================================

def build_window_materials():

    return [

        make_material(
            "window_aluminium_001",
            "Aluminium Windows",
            "window",
            "Aluminium-framed residential window systems.",
            WINDOW_ROOMS,
            ["economy", "standard", "premium"],
            4,
            "low",
            ["Lightweight frames", "Multiple finish options"],
            [
                "Thermal performance depends on frame design",
                "Coastal exposure requires suitable protection",
            ],
        ),

        make_material(
            "window_wood_001",
            "Wooden Windows",
            "window",
            "Timber-framed windows with suitable protective treatments.",
            [
                "LivingRoom",
                "MasterRoom",
                "CommonRoom",
                "DiningRoom",
            ],
            ["standard", "premium"],
            4,
            "high",
            ["Traditional appearance", "Natural material finish"],
            [
                "Requires periodic protective treatment",
                "Sensitive to moisture and termites",
            ],
            styles=["traditional", "contemporary"],
        ),

        make_material(
            "window_fiberglass_001",
            "Fiberglass Windows",
            "window",
            "Composite window frames with suitable glazing and sealing systems.",
            WINDOW_ROOMS,
            ["premium"],
            4,
            "low",
            ["Good dimensional stability", "Low maintenance"],
            [
                "Availability may be limited",
                "Higher initial cost in some markets",
            ],
        ),
    ]


# ============================================================
# 8. WALL FINISHES
# ============================================================

def build_wall_finish_materials():

    return [

        make_material(
            "finish_lime_001",
            "Lime Plaster",
            "wall_finish",
            "Traditional lime-based plaster for compatible masonry surfaces.",
            DRY_ROOMS,
            ["economy", "standard"],
            3,
            "medium",
            ["Breathable finish", "Traditional appearance"],
            [
                "Requires skilled application",
                "Substrate compatibility must be checked",
            ],
            eco_friendly=True,
        ),

        make_material(
            "finish_washable_001",
            "Washable Interior Paint",
            "wall_finish",
            "Interior paint formulated for surfaces requiring periodic cleaning.",
            DRY_ROOMS + ["Kitchen"],
            ["standard", "premium"],
            4,
            "low",
            ["Easy surface cleaning", "Multiple colour options"],
            [
                "Not a replacement for waterproofing",
                "Performance varies by product",
            ],
        ),

        make_material(
            "finish_wall_tile_001",
            "Glazed Ceramic Wall Tiles",
            "wall_finish",
            "Glazed wall tiles suitable for kitchen and bathroom wall finishes.",
            ["Kitchen", "Bathroom"],
            ALL_BUDGETS,
            4,
            "low",
            ["Easy cleaning", "Moisture-resistant surface"],
            [
                "Requires suitable adhesive and grout",
                "Does not replace underlying waterproofing",
            ],
        ),

        make_material(
            "finish_exterior_001",
            "Weather-Resistant Exterior Paint",
            "wall_finish",
            "Exterior coating formulated for compatible exposed wall surfaces.",
            ["Building"],
            ALL_BUDGETS,
            3,
            "medium",
            ["Weather protection", "Decorative exterior finish"],
            [
                "Requires surface preparation",
                "Periodic repainting may be necessary",
            ],
        ),
    ]


# ============================================================
# 9. WATERPROOFING MATERIALS
# ============================================================

def build_waterproofing_materials():

    return [

        make_material(
            "waterproof_membrane_001",
            "Liquid-Applied Waterproofing Membrane",
            "waterproofing",
            "Liquid-applied coating that forms a continuous waterproofing membrane.",
            ["Bathroom", "Kitchen", "Building"],
            ["standard", "premium"],
            4,
            "low",
            ["Continuous coating", "Suitable for complex surfaces"],
            [
                "Requires specified coating thickness",
                "Substrate preparation is essential",
                "Product must match the application",
            ],
        ),

        make_material(
            "waterproof_bitumen_001",
            "Bituminous Waterproofing Membrane",
            "waterproofing",
            "Bitumen-based waterproofing system for compatible roof applications.",
            ["Building"],
            ["economy", "standard"],
            4,
            "medium",
            ["Established roof waterproofing approach"],
            [
                "Requires careful joint detailing",
                "May require protective covering",
            ],
        ),

        make_material(
            "waterproof_sheet_001",
            "Sheet Waterproofing Membrane",
            "waterproofing",
            "Prefabricated waterproofing sheets for compatible wet-area and roof systems.",
            ["Bathroom", "Building"],
            ["standard", "premium"],
            4,
            "low",
            ["Controlled membrane thickness"],
            [
                "Requires careful seam sealing",
                "Installation quality is critical",
            ],
        ),
    ]


# ============================================================
# 10. COUNTERTOP MATERIALS
# ============================================================

def build_countertop_materials():

    return [

        make_material(
            "counter_quartz_001",
            "Engineered Quartz Countertop",
            "countertop",
            "Engineered stone countertop with mineral aggregates and resin binders.",
            ["Kitchen"],
            ["premium"],
            4,
            "low",
            ["Low porosity", "Consistent appearance"],
            [
                "Requires protection from excessive heat",
                "Fabrication requires silica dust safety controls",
            ],
        ),

        make_material(
            "counter_laminate_001",
            "Laminate Countertop",
            "countertop",
            "Decorative laminate surface bonded to a suitable supporting substrate.",
            ["Kitchen"],
            ["economy"],
            3,
            "low",
            ["Affordable", "Multiple finish options"],
            [
                "Sensitive to excessive heat",
                "Water penetration at joints must be prevented",
            ],
        ),

        make_material(
            "counter_stainless_001",
            "Stainless Steel Countertop",
            "countertop",
            "Metal kitchen work surface manufactured from suitable stainless steel.",
            ["Kitchen"],
            ["premium"],
            5,
            "low",
            ["Nonporous surface", "Easy cleaning"],
            [
                "Visible scratches may develop",
                "Requires appropriate steel grade",
            ],
        ),

        make_material(
            "counter_porcelain_001",
            "Porcelain Slab Countertop",
            "countertop",
            "Dense ceramic slab surface for suitable kitchen worktop installations.",
            ["Kitchen"],
            ["premium"],
            4,
            "low",
            ["Low water absorption", "Good stain resistance"],
            [
                "Edges may chip under impact",
                "Requires specialist fabrication",
            ],
        ),
    ]


# ============================================================
# 11. OUTDOOR SURFACE MATERIALS
# ============================================================

def build_outdoor_materials():

    return [

        make_material(
            "outdoor_concrete_001",
            "Concrete Paving",
            "outdoor_surface",
            "Concrete surface for appropriately designed residential outdoor areas.",
            ["Parking", "Garden"],
            ["economy", "standard"],
            4,
            "low",
            ["Durable surface", "Suitable for vehicle loads when designed"],
            [
                "Requires drainage and movement joints",
                "Impermeable surfaces may increase runoff",
            ],
        ),

        make_material(
            "outdoor_stone_001",
            "Textured Natural Stone Paving",
            "outdoor_surface",
            "Natural stone paving with suitable exterior surface texture.",
            ["Garden", "Parking"],
            ["standard", "premium"],
            5,
            "medium",
            ["Natural appearance", "Potentially long service life"],
            [
                "Slip resistance must be verified",
                "Parking use requires adequate thickness and support",
            ],
        ),

        make_material(
            "outdoor_gravel_001",
            "Gravel Garden Paths",
            "outdoor_surface",
            "Loose aggregate surface for suitable landscaped garden paths.",
            ["Garden"],
            ["economy", "standard"],
            3,
            "medium",
            ["Potentially permeable surface", "Simple installation"],
            [
                "May require periodic replenishment",
                "Not suitable for every accessibility requirement",
            ],
        ),

        make_material(
            "outdoor_permeable_001",
            "Permeable Paving Blocks",
            "outdoor_surface",
            "Paving system designed to permit water infiltration through suitable joints or openings.",
            ["Garden", "Parking"],
            ["standard", "premium"],
            4,
            "medium",
            ["Potential stormwater management benefits"],
            [
                "Requires suitable soil and drainage design",
                "Parking use requires verified load capacity",
                "Requires maintenance to prevent clogging",
            ],
            eco_friendly=True,
        ),
    ]


# ============================================================
# 12. COLLECT ALL NEW MATERIALS
# ============================================================

def build_additional_materials():

    return (
        build_wall_materials()
        + build_flooring_materials()
        + build_roofing_materials()
        + build_door_materials()
        + build_window_materials()
        + build_wall_finish_materials()
        + build_waterproofing_materials()
        + build_countertop_materials()
        + build_outdoor_materials()
    )


# ============================================================
# 13. EXPAND AND VALIDATE
# ============================================================

def expand_knowledge_base():

    path = DEFAULT_KNOWLEDGE_BASE_PATH

    knowledge_base = load_material_knowledge_base()

    original_count = len(
        knowledge_base["materials"]
    )

    existing_ids = {
        material["id"]
        for material in knowledge_base["materials"]
    }

    additional_materials = build_additional_materials()

    added_count = 0

    for material in additional_materials:

        if material["id"] not in existing_ids:

            knowledge_base["materials"].append(
                material
            )

            existing_ids.add(material["id"])

            added_count += 1

    # Validate before modifying the original file.
    validated = validate_material_knowledge_base(
        knowledge_base
    )

    # Preserve the original seed file.
    backup_path = path.with_name(
        "material_knowledge_base_backup.json"
    )

    if not backup_path.exists():

        backup_path.write_bytes(
            path.read_bytes()
        )

    # Write to a temporary file first.
    temporary_path = path.with_suffix(".tmp")

    temporary_path.write_text(
        json.dumps(
            validated,
            indent=4,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    temporary_path.replace(path)

    summary = summarize_material_knowledge_base(
        validated
    )

    print("=" * 60)
    print("MATERIAL KNOWLEDGE BASE EXPANSION")
    print("=" * 60)

    print("Original materials:", original_count)

    print("New materials added:", added_count)

    print(
        "Total materials:",
        summary["total_materials"],
    )

    print(
        "Total categories:",
        summary["total_categories"],
    )

    print("\nCATEGORY DISTRIBUTION")

    for category, count in sorted(
        summary["category_counts"].items()
    ):

        print(f" - {category}: {count}")

    print("\nKnowledge base validated successfully.")

    print("Saved to:", path)

    print("Backup:", backup_path)

    return validated


if __name__ == "__main__":

    expand_knowledge_base()
