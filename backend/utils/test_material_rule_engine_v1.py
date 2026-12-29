
import json

from utils.material_knowledge_base_v1 import (
    load_material_knowledge_base,
    get_material_by_id,
)

from utils.material_rule_engine_v1 import (
    SCORING_WEIGHTS,
    calculate_material_score,
    filter_material_candidates,
    recommend_materials_for_category,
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


def make_preferences(**overrides):

    preferences = {
        "location": "Chennai",
        "budget": "standard",
        "climate": "hot_humid",
        "style": "modern",
        "maintenance": "low",
        "eco_friendly": True,
    }

    preferences.update(overrides)

    return preferences


def main():

    print("=" * 60)
    print("MATERIAL RULE ENGINE V1 TEST")
    print("=" * 60)

    kb = load_material_knowledge_base()

    preferences = make_preferences()

    # --------------------------------------------------------
    # 1. Scoring tests
    # --------------------------------------------------------

    check(
        "Scoring weights total 100",
        sum(SCORING_WEIGHTS.values()) == 100,
    )

    aac = get_material_by_id(
        kb,
        "wall_aac_001",
    )

    score = calculate_material_score(
        aac,
        preferences,
    )

    check(
        "AAC expected score",
        score["total_score"] == 96,
    )

    check(
        "AAC durability score",
        score["score_breakdown"]["durability"] == 16,
    )

    check(
        "AAC climate score",
        score["score_breakdown"]["climate"] == 25,
    )

    check(
        "AAC sustainability score",
        score["score_breakdown"]["sustainability"] == 5,
    )

    unknown_climate_score = (
        calculate_material_score(
            aac,
            make_preferences(climate="unknown"),
        )
    )

    check(
        "Unknown climate receives neutral score",
        unknown_climate_score[
            "score_breakdown"
        ]["climate"] == 12.5,
    )

    # --------------------------------------------------------
    # 2. Room and category filtering
    # --------------------------------------------------------

    wall_result = filter_material_candidates(
        kb,
        "Building",
        "wall",
        preferences,
    )

    check(
        "Wall candidates available",
        wall_result["eligible_count"] > 0,
    )

    check(
        "Wall category preserved",
        all(
            m["category"] == "wall"
            for m in wall_result["eligible_materials"]
        ),
    )

    check(
        "Climate-incompatible earth blocks excluded",
        "wall_cseb_001" not in [
            m["id"]
            for m in wall_result["eligible_materials"]
        ],
    )

    # --------------------------------------------------------
    # 3. Wet-area application filters
    # --------------------------------------------------------

    bathroom = recommend_materials_for_category(
        "Bathroom",
        "flooring",
        preferences,
        kb,
    )

    check(
        "Bathroom flooring recommendation succeeds",
        bathroom["success"],
    )

    check(
        "Slip-resistant bathroom flooring selected",
        bathroom["primary_recommendation"][
            "material_id"
        ] == "floor_antiskid_001",
    )

    kitchen = recommend_materials_for_category(
        "Kitchen",
        "flooring",
        preferences,
        kb,
    )

    check(
        "Kitchen flooring recommendation succeeds",
        kitchen["success"],
    )

    check(
        "Wet-area kitchen flooring selected",
        kitchen["primary_recommendation"][
            "material_id"
        ] == "floor_antiskid_001",
    )

    # --------------------------------------------------------
    # 4. Roofing filters
    # --------------------------------------------------------

    roof = recommend_materials_for_category(
        "Building",
        "roofing",
        preferences,
        kb,
        top_k=10,
    )

    check(
        "Roof recommendation succeeds",
        roof["success"],
    )

    check(
        "Cool roof finish excluded as standalone roof",
        "roof_cool_001" not in [
            m["material_id"]
            for m in roof["ranked_materials"]
        ],
    )

    # --------------------------------------------------------
    # 5. Budget filtering
    # --------------------------------------------------------

    economy_preferences = make_preferences(
        budget="economy"
    )

    economy_wall = recommend_materials_for_category(
        "Building",
        "wall",
        economy_preferences,
        kb,
        top_k=10,
    )

    check(
        "Economy wall recommendation succeeds",
        economy_wall["success"],
    )

    check(
        "AAC excluded from economy catalogue",
        "wall_aac_001" not in [
            m["material_id"]
            for m in economy_wall["ranked_materials"]
        ],
    )

    check(
        "All economy recommendations match budget",
        all(
            "economy" in get_material_by_id(
                kb,
                m["material_id"],
            )["budget_levels"]

            for m in economy_wall["ranked_materials"]
        ),
    )

    premium_countertop = (
        recommend_materials_for_category(
            "Kitchen",
            "countertop",
            make_preferences(budget="premium"),
            kb,
            top_k=10,
        )
    )

    check(
        "Premium countertop recommendation succeeds",
        premium_countertop["success"],
    )

    check(
        "Economy laminate excluded from premium",
        "counter_laminate_001" not in [
            m["material_id"]
            for m in premium_countertop[
                "ranked_materials"
            ]
        ],
    )

    # --------------------------------------------------------
    # 6. Main entrance filtering
    # --------------------------------------------------------

    entrance = recommend_materials_for_category(
        "Building",
        "door",
        preferences,
        kb,
    )

    check(
        "Main entrance recommendation succeeds",
        entrance["success"],
    )

    check(
        "Security door selected for main entrance",
        entrance["primary_recommendation"][
            "material_id"
        ] == "door_steel_001",
    )

    # --------------------------------------------------------
    # 7. No compatible material handling
    # --------------------------------------------------------

    unavailable = recommend_materials_for_category(
        "Building",
        "door",
        economy_preferences,
        kb,
    )

    check(
        "No compatible material handled",
        unavailable["success"] is False,
    )

    check(
        "Correct unavailable status",
        unavailable["status"] ==
        "no_compatible_material",
    )

    check(
        "No unsuitable fallback recommendation",
        unavailable["primary_recommendation"] is None,
    )

    # --------------------------------------------------------
    # 8. Ranking and explanations
    # --------------------------------------------------------

    living = recommend_materials_for_category(
        "LivingRoom",
        "flooring",
        preferences,
        kb,
        top_k=3,
    )

    check(
        "Living room flooring available",
        living["success"],
    )

    scores = [
        m["score"]
        for m in living["ranked_materials"]
    ]

    check(
        "Materials ranked in descending order",
        scores == sorted(scores, reverse=True),
    )

    check(
        "Scores remain within valid range",
        all(0 <= score <= 100 for score in scores),
    )

    check(
        "Top-k limit respected",
        len(living["ranked_materials"]) <= 3,
    )

    check(
        "Primary recommendation ranked first",
        living["primary_recommendation"]["rank"] == 1,
    )

    check(
        "Alternatives exclude primary recommendation",
        all(
            m["material_id"] !=
            living["primary_recommendation"]["material_id"]

            for m in living["alternatives"]
        ),
    )

    check(
        "Recommendation explanations generated",
        bool(
            living["primary_recommendation"][
                "recommendation_reasons"
            ]
        ),
    )

    check(
        "Material limitations preserved",
        bool(
            living["primary_recommendation"][
                "limitations"
            ]
        ),
    )

    check(
        "No external API required",
        living["external_api_required"] is False,
    )

    check(
        "Engineering verification not overstated",
        living["engineering_verified"] is False,
    )

    repeated = recommend_materials_for_category(
        "LivingRoom",
        "flooring",
        preferences,
        kb,
        top_k=3,
    )

    check(
        "Recommendations are deterministic",
        living == repeated,
    )

    # --------------------------------------------------------
    # 9. Display sample recommendations
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("SAMPLE MATERIAL RECOMMENDATIONS")
    print("=" * 60)

    test_cases = [
        ("Building", "wall"),
        ("Building", "roofing"),
        ("Building", "door"),
        ("LivingRoom", "flooring"),
        ("MasterRoom", "flooring"),
        ("Kitchen", "countertop"),
        ("Bathroom", "flooring"),
        ("Bathroom", "waterproofing"),
        ("Garden", "outdoor_surface"),
        ("Parking", "outdoor_surface"),
    ]

    for room_type, category in test_cases:

        result = recommend_materials_for_category(
            room_type,
            category,
            preferences,
            kb,
        )

        print(f"\n{room_type} - {category}")

        if not result["success"]:

            print(" No compatible material")
            continue

        primary = result[
            "primary_recommendation"
        ]

        print(
            f" Recommended: {primary['name']}"
        )

        print(
            f" Score: {primary['score']}/100"
        )

        for alternative in result["alternatives"]:

            print(
                f" Alternative: "
                f"{alternative['name']} "
                f"({alternative['score']}/100)"
            )

    # --------------------------------------------------------
    # 10. Final summary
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
