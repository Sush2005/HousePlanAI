
import argparse

from pathlib import Path

from utils.hybrid_material_recommender_v1 import (
    HybridMaterialRecommender,
    save_material_recommendation_report,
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

    floorplan = Path(args.floorplan)

    preferences = {
        "location": "Chennai",
        "budget": "standard",
        "climate": "hot_humid",
        "style": "modern",
        "maintenance": "low",
        "eco_friendly": True,
    }

    print("=" * 60)
    print("HYBRID MATERIAL RECOMMENDATION TEST")
    print("=" * 60)

    engine = HybridMaterialRecommender()

    report = engine.recommend_house(
        floorplan,
        preferences,
    )

    recommendations = report[
        "recommendations"
    ]

    summary = report["summary"]

    successful = [
        item for item in recommendations
        if item["success"]
    ]

    # --------------------------------------------------------
    # 1. HOUSE LEVEL VERIFICATION
    # --------------------------------------------------------

    check(
        "House recommendation generated",
        report["success"],
    )

    check(
        "House type preserved",
        report["house_type"] == "2BHK",
    )

    check(
        "All 35 requirements processed",
        summary["total_requirements"] == 35,
    )

    check(
        "Four building requirements processed",
        len(report["building_recommendations"])
        == 4,
    )

    check(
        "Twenty-four room requirements processed",
        len(report["room_recommendations"])
        == 24,
    )

    check(
        "Seven door requirements processed",
        len(report["door_recommendations"])
        == 7,
    )

    check(
        "All outcomes accounted for",
        summary["successful_recommendations"]
        + summary["unresolved_requirements"]
        == 35,
    )

    check(
        "Coverage calculation correct",
        summary["coverage_percentage"]
        == round(len(successful) / 35 * 100, 2),
    )

    check(
        "Unique requirement IDs preserved",
        len({
            item["requirement_id"]
            for item in recommendations
        }) == 35,
    )

    # --------------------------------------------------------
    # 2. MATERIAL VERIFICATION
    # --------------------------------------------------------

    recommendation_map = {
        item["requirement_id"]: item
        for item in recommendations
    }

    wall = recommendation_map[
        "building_wall"
    ]

    bathroom = recommendation_map[
        "bathroom_1_flooring"
    ]

    countertop = recommendation_map[
        "kitchen_1_countertop"
    ]

    entrance = recommendation_map[
        "main_entrance_material"
    ]

    check(
        "Rule-based wall ranking preserved",
        wall["primary_recommendation"][
            "material_id"
        ] == "wall_aac_001",
    )

    check(
        "Bathroom flooring safety rule preserved",
        bathroom["primary_recommendation"][
            "material_id"
        ] == "floor_antiskid_001",
    )

    check(
        "Kitchen countertop selected correctly",
        countertop["primary_recommendation"][
            "material_id"
        ] == "counter_granite_001",
    )

    check(
        "Main entrance material selected correctly",
        entrance["primary_recommendation"][
            "material_id"
        ] == "door_steel_001",
    )

    check(
        "Every successful result has primary material",
        all(
            item["primary_recommendation"]
            is not None
            for item in successful
        ),
    )

    check(
        "Every primary material has explanation",
        all(
            item["primary_recommendation"][
                "explanation"
            ].strip()
            for item in successful
        ),
    )

    check(
        "Material limitations preserved",
        all(
            item["primary_recommendation"][
                "limitations"
            ]
            for item in successful
        ),
    )

    check(
        "Primary scores remain above alternatives",
        all(
            item["primary_recommendation"]["score"]
            >= alternative["score"]
            for item in successful
            for alternative in item["alternatives"]
        ),
    )

    check(
        "Semantic retrieval used",
        summary["semantic_retrieval_count"] > 0,
    )

    check(
        "Primary material context retrieved",
        all(
            item["primary_recommendation"][
                "context_retrieved"
            ]
            for item in successful
        ),
    )

    check(
        "No nonexistent bathroom window invented",
        "bathroom_2_window"
        not in recommendation_map,
    )

    check(
        "Window conditions preserved",
        all(
            item["context"].get("conditional")
            is True
            for item in recommendations
            if item["category"] == "window"
        ),
    )

    # --------------------------------------------------------
    # 3. CACHE VERIFICATION
    # --------------------------------------------------------

    check(
        "Repeated applications use cache",
        summary["cache_hits"] > 0,
    )

    check(
        "Cache statistics account for all requests",
        summary["cache_hits"]
        + summary["cache_misses"]
        == 35,
    )

    # --------------------------------------------------------
    # 4. OFFLINE FALLBACK VERIFICATION
    # --------------------------------------------------------

    offline_engine = (
        HybridMaterialRecommender(
            enable_semantic_retrieval=False
        )
    )

    offline_report = (
        offline_engine.recommend_house(
            floorplan,
            preferences,
        )
    )

    check(
        "Offline house recommendation successful",
        offline_report["success"],
    )

    check(
        "Offline processes all requirements",
        offline_report["summary"][
            "total_requirements"
        ] == 35,
    )

    check(
        "Offline semantic count is zero",
        offline_report["summary"][
            "semantic_retrieval_count"
        ] == 0,
    )

    def primary_ids(result):

        return {
            item["requirement_id"]: (
                item["primary_recommendation"][
                    "material_id"
                ]
                if item["primary_recommendation"]
                else None
            )
            for item in result["recommendations"]
        }

    check(
        "Offline primary selections unchanged",
        primary_ids(report)
        == primary_ids(offline_report),
    )

    # --------------------------------------------------------
    # 5. ECONOMY BUDGET VERIFICATION
    # --------------------------------------------------------

    economy_preferences = {
        **preferences,
        "budget": "economy",
    }

    economy_report = (
        offline_engine.recommend_house(
            floorplan,
            economy_preferences,
        )
    )

    economy_entrance = next(
        item
        for item in economy_report[
            "door_recommendations"
        ]
        if item["context"]["door_type"]
        == "main_entrance"
    )

    check(
        "Economy house handles partial success",
        economy_report["status"]
        == "partial_success",
    )

    check(
        "Unavailable economy entrance handled",
        economy_entrance["status"]
        == "no_compatible_material",
    )

    check(
        "No unsuitable entrance fallback",
        economy_entrance[
            "primary_recommendation"
        ] is None,
    )

    # --------------------------------------------------------
    # 6. SAFETY AND REPORT VERIFICATION
    # --------------------------------------------------------

    check(
        "No external API required",
        report["external_api_required"]
        is False,
    )

    check(
        "Engineering verification not overstated",
        report["engineering_verified"]
        is False,
    )

    check(
        "Construction readiness not overstated",
        report["construction_ready"]
        is False,
    )

    # --------------------------------------------------------
    # 7. DISPLAY RECOMMENDATIONS
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("HOUSE MATERIAL RECOMMENDATIONS")
    print("=" * 60)

    for item in recommendations:

        print(
            f"\n{item['requirement_id']}"
        )

        primary = item[
            "primary_recommendation"
        ]

        if primary is None:

            print("  No compatible material.")

            continue

        print(
            "  Primary:",
            primary["name"],
        )

        print(
            "  Compatibility:",
            primary["score"],
        )

        print(
            "  Semantic similarity:",
            primary["semantic_similarity"],
        )

        print(
            "  Alternatives:",
            ", ".join(
                alternative["name"]
                for alternative
                in item["alternatives"]
            ) or "None",
        )

    print("\nRECOMMENDATION SUMMARY")

    for key, value in summary.items():

        print(f"{key}: {value}")

    # --------------------------------------------------------
    # 8. SAVE REPORTS
    # --------------------------------------------------------

    output_directory = (
        floorplan.parent
        / "material_recommendations"
    )

    for filename, result in [
        (
            "hybrid_material_report.json",
            report,
        ),
        (
            "offline_material_report.json",
            offline_report,
        ),
        (
            "economy_material_report.json",
            economy_report,
        ),
    ]:

        saved = (
            save_material_recommendation_report(
                result,
                output_directory / filename,
            )
        )

        print("\nSaved:", saved)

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
