
import json
import time

from pathlib import Path
from collections import Counter

from utils.hybrid_material_recommender_v1 import (
    HybridMaterialRecommender,
)

from utils.material_knowledge_base_v1 import (
    load_material_knowledge_base,
)

from utils.material_plan_context_v1 import (
    build_material_plan_context,
)

from utils.material_rule_engine_v1 import (
    recommend_materials_for_category,
)

from utils.material_rag_explainer_v1 import (
    MaterialRAGExplainer,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

GENERATED_DIR = BACKEND_DIR / "generated"

EVALUATION_DIR = (
    GENERATED_DIR / "material_system_evaluation_v1"
)


# ============================================================
# 1. TEST SCENARIOS
# ============================================================

SCENARIOS = [

    {
        "name": "Economy 1BHK",
        "target": "1BHK",
        "preferences": {
            "location": "Chennai",
            "budget": "economy",
            "climate": "hot_humid",
            "style": "minimalist",
            "maintenance": "low",
            "eco_friendly": False,
        },
    },

    {
        "name": "Standard 2BHK",
        "target": "2BHK",
        "preferences": {
            "location": "Chennai",
            "budget": "standard",
            "climate": "hot_humid",
            "style": "modern",
            "maintenance": "low",
            "eco_friendly": True,
        },
    },

    {
        "name": "Premium 3BHK",
        "target": "3BHK",
        "preferences": {
            "location": "Bengaluru",
            "budget": "premium",
            "climate": "moderate",
            "style": "contemporary",
            "maintenance": "medium",
            "eco_friendly": False,
        },
    },

    {
        "name": "Garden and heavy rainfall",
        "target": "Garden",
        "preferences": {
            "location": "Kochi",
            "budget": "standard",
            "climate": "heavy_rainfall",
            "style": "traditional",
            "maintenance": "medium",
            "eco_friendly": True,
        },
    },

    {
        "name": "Economy house with parking",
        "target": "Parking",
        "preferences": {
            "location": "Madurai",
            "budget": "economy",
            "climate": "hot_dry",
            "style": "modern",
            "maintenance": "low",
            "eco_friendly": False,
        },
    },

    {
        "name": "Premium preference variation",
        "target": "2BHK",
        "preferences": {
            "location": "Chennai",
            "budget": "premium",
            "climate": "hot_humid",
            "style": "contemporary",
            "maintenance": "high",
            "eco_friendly": False,
        },
    },

    {
        "name": "Unknown climate",
        "target": "2BHK",
        "preferences": {
            "location": "Not specified",
            "budget": "standard",
            "climate": "unknown",
            "style": "modern",
            "maintenance": "low",
            "eco_friendly": False,
        },
    },

    {
        "name": "Offline recommendation",
        "target": "2BHK",
        "offline": True,
        "preferences": {
            "location": "Chennai",
            "budget": "standard",
            "climate": "hot_humid",
            "style": "modern",
            "maintenance": "low",
            "eco_friendly": True,
        },
    },

]


# ============================================================
# 2. DISCOVER GENERATED FLOOR PLANS
# ============================================================

def discover_floorplans():

    available = []

    paths = sorted(
        GENERATED_DIR.rglob(
            "architectural_floorplan.json"
        ),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )

    for path in paths:

        try:

            context = build_material_plan_context(
                path
            )

            available.append({

                "path": path,

                "house_type": context.get(
                    "house_type"
                ),

                "bedroom_count": context[
                    "bedroom_count"
                ],

                "room_types": {
                    room["room_type"]
                    for room in context["rooms"]
                },

                "room_count": context[
                    "room_count"
                ],

            })

        except Exception as error:

            print(
                "[SKIPPED FLOORPLAN]",
                path,
                type(error).__name__,
            )

    return available


def select_floorplan(floorplans, target):

    for plan in floorplans:

        if target in {"1BHK", "2BHK", "3BHK"}:

            expected_bedrooms = int(target[0])

            if (
                plan["bedroom_count"]
                == expected_bedrooms
            ):

                return plan["path"]

        elif target in plan["room_types"]:

            return plan["path"]

    return None


# ============================================================
# 3. EVALUATION HELPERS
# ============================================================

def percentage(passed, total):

    if total == 0:
        return None

    return round(
        passed / total * 100,
        2,
    )


def material_selection_snapshot(report):

    return {

        item["requirement_id"]: {

            "primary": (
                item["primary_recommendation"][
                    "material_id"
                ]
                if item["success"]
                else None
            ),

            "alternatives": [

                material["material_id"]

                for material in item.get(
                    "alternatives", []
                )

            ],

        }

        for item in report["recommendations"]

    }


def application_is_valid(
    material,
    room_type,
    category,
):

    material_id = material["id"]

    if (
        category == "flooring"
        and room_type in {
            "Bathroom",
            "Kitchen",
        }
    ):

        return (
            material_id == "floor_antiskid_001"
        )

    if (
    category == "door"
    and room_type == "Building"
    ):

        return material_id in {
            "door_steel_001",
            "door_economy_steel_001",
        }

    if category == "roofing":

        return (
            material_id != "roof_cool_001"
        )

    return True


# ============================================================
# 4. EVALUATE INDIVIDUAL REPORT
# ============================================================

def evaluate_report(
    report,
    knowledge_base,
    offline=False,
):

    materials = {

        material["id"]: material

        for material in knowledge_base[
            "materials"
        ]

    }

    preferences = report["preferences"]

    recommendations = report[
        "recommendations"
    ]

    counts = Counter()

    violations = []

    unresolved = []

    def verify(
        metric,
        condition,
        requirement_id,
        material_id=None,
    ):

        counts[f"{metric}_total"] += 1

        if condition:

            counts[f"{metric}_passed"] += 1

        else:

            violations.append({

                "metric": metric,

                "requirement_id": requirement_id,

                "material_id": material_id,

            })

    requirement_ids = [

        item["requirement_id"]

        for item in recommendations

    ]

    verify(

        "unique_requirements",

        len(requirement_ids)
        == len(set(requirement_ids)),

        "report",

    )

    for item in recommendations:

        requirement_id = item[
            "requirement_id"
        ]

        category = item["category"]

        room_type = item["room_type"]

        primary = item.get(
            "primary_recommendation"
        )

        alternatives = item.get(
            "alternatives", []
        )

        # Independent rule-engine comparison

        expected = recommend_materials_for_category(

            room_type=room_type,

            category=category,

            preferences=preferences,

            knowledge_base=knowledge_base,

            top_k=3,

        )

        verify(

            "selection_consistency",

            item["success"]
            == expected["success"],

            requirement_id,

        )

        if not item["success"]:

            unresolved.append({

                "requirement_id": requirement_id,

                "room_type": room_type,

                "category": category,

            })

            verify(

                "safe_unresolved",

                primary is None
                and not alternatives
                and not expected["success"],

                requirement_id,

            )

            continue

        counts["successful_requirements"] += 1

        verify(

            "primary_exists",

            primary is not None,

            requirement_id,

        )

        if primary is None:
            continue

        selected = [
            primary,
            *alternatives,
        ]

        expected_materials = []

        if expected["success"]:

            expected_materials = [

                expected["primary_recommendation"],

                *expected["alternatives"],

            ]

        verify(

            "ranking_consistency",

            [

                material["material_id"]

                for material in selected

            ] == [

                material["material_id"]

                for material in expected_materials

            ],

            requirement_id,

        )

        scores = [

            material["score"]

            for material in selected

        ]

        verify(

            "score_order",

            scores == sorted(
                scores,
                reverse=True,
            ),

            requirement_id,

        )

        for recommendation in selected:

            material_id = recommendation[
                "material_id"
            ]

            counts["evaluated_materials"] += 1

            material = materials.get(
                material_id
            )

            verify(

                "catalogue_membership",

                material is not None,

                requirement_id,

                material_id,

            )

            if material is None:
                continue

            verify(

                "category_compatibility",

                material["category"] == category,

                requirement_id,

                material_id,

            )

            verify(

                "room_compatibility",

                room_type
                in material["suitable_rooms"],

                requirement_id,

                material_id,

            )

            verify(

                "budget_compatibility",

                preferences["budget"]
                in material["budget_levels"],

                requirement_id,

                material_id,

            )

            climate = preferences["climate"]

            if climate != "unknown":

                verify(

                    "climate_compatibility",

                    climate
                    in material["suitable_climates"]

                    or "all"
                    in material["suitable_climates"],

                    requirement_id,

                    material_id,

                )

            verify(

                "application_safety",

                application_is_valid(

                    material,

                    room_type,

                    category,

                ),

                requirement_id,

                material_id,

            )

            verify(

                "score_range",

                0 <= recommendation["score"] <= 100,

                requirement_id,

                material_id,

            )

            verify(

                "limitations_preserved",

                recommendation["limitations"]
                == material["limitations"],

                requirement_id,

                material_id,

            )

            if not offline:

                context = recommendation.get(
                    "retrieved_context"
                )

                verify(

                    "retrieval_grounding",

                    bool(context)

                    and (
                        f"Material: {material['name']}"
                        in context
                    )

                    and recommendation.get(
                        "context_retrieved"
                    ) is True,

                    requirement_id,

                    material_id,

                )

            else:

                verify(

                    "offline_retrieval_disabled",

                    not recommendation.get(
                        "context_retrieved"
                    ),

                    requirement_id,

                    material_id,

                )

    total = len(recommendations)

    successful = counts[
        "successful_requirements"
    ]

    coverage = percentage(
        successful,
        total,
    )

    verify(

        "coverage_consistency",

        report["summary"]["total_requirements"]
        == total

        and report["summary"][
            "successful_recommendations"
        ] == successful

        and report["summary"][
            "unresolved_requirements"
        ] == len(unresolved),

        "report",

    )

    verify(

        "engineering_disclaimer",

        report.get("engineering_verified")
        is False

        and report.get("construction_ready")
        is False,

        "report",

    )

    metrics = {}

    for key, value in counts.items():

        if not key.endswith("_total"):
            continue

        metric = key[:-6]

        passed = counts[
            f"{metric}_passed"
        ]

        metrics[metric] = {

            "passed": passed,

            "total": value,

            "percentage": percentage(
                passed,
                value,
            ),

        }

    return {

        "passed": not violations,

        "total_requirements": total,

        "successful_requirements": successful,

        "unresolved_requirements": len(
            unresolved
        ),

        "coverage_percentage": coverage,

        "evaluated_materials": counts[
            "evaluated_materials"
        ],

        "metrics": metrics,

        "violations": violations,

        "unresolved_details": unresolved,

    }


# ============================================================
# 5. RUN SINGLE SCENARIO
# ============================================================

def run_scenario(
    scenario,
    floorplan,
    online_engine,
    offline_engine,
    knowledge_base,
):

    offline = scenario.get(
        "offline",
        False,
    )

    engine = (
        offline_engine
        if offline
        else online_engine
    )

    start = time.perf_counter()

    report = engine.recommend_house(

        floorplan=floorplan,

        preferences=scenario["preferences"],

        top_k=3,

    )

    # No external Gemini calls during evaluation.

    report = MaterialRAGExplainer(

        enable_gemini=False,

    ).enhance_report(report)

    elapsed = round(

        time.perf_counter() - start,

        3,

    )

    evaluation = evaluate_report(

        report,

        knowledge_base,

        offline=offline,

    )

    evaluation.update({

        "scenario": scenario["name"],

        "floorplan": str(floorplan),

        "preferences": scenario[
            "preferences"
        ],

        "offline": offline,

        "execution_seconds": elapsed,

        "semantic_retrieval_count": report[
            "summary"
        ]["semantic_retrieval_count"],

        "rag_status": report["rag"]["status"],

    })

    if (

        report["rag"]["total_attempts"] != 0

        or report["rag"]["gemini_used"]

    ):

        evaluation["passed"] = False

        evaluation["violations"].append({

            "metric": "external_api_disabled",

        })

    return report, evaluation


# ============================================================
# 6. SAVE JSON RESULTS
# ============================================================

def save_json(data, path):

    path.parent.mkdir(

        parents=True,

        exist_ok=True,

    )

    path.write_text(

        json.dumps(

            data,

            indent=4,

            ensure_ascii=False,

        ),

        encoding="utf-8",

    )


# ============================================================
# 7. PREFERENCE SENSITIVITY
# ============================================================

def compare_preferences(
    baseline,
    variation,
):

    first = material_selection_snapshot(
        baseline
    )

    second = material_selection_snapshot(
        variation
    )

    common = (
        set(first) & set(second)
    )

    changed = [

        requirement_id

        for requirement_id in sorted(common)

        if first[requirement_id]["primary"]
        != second[requirement_id]["primary"]

    ]

    return {

        "compared_requirements": len(common),

        "changed_primary_materials": len(
            changed
        ),

        "change_percentage": percentage(

            len(changed),

            len(common),

        ),

        "changed_requirement_ids": changed,

    }


# ============================================================
# 8. MAIN EVALUATION
# ============================================================

def main():

    print("=" * 65)
    print("MATERIAL SYSTEM COMPREHENSIVE EVALUATION")
    print("=" * 65)

    knowledge_base = (
        load_material_knowledge_base()
    )

    floorplans = discover_floorplans()

    print("\nAvailable floorplans:", len(floorplans))

    if not floorplans:

        print(
            "No valid architectural floorplans found."
        )

        raise SystemExit(1)

    for index, plan in enumerate(
        floorplans,
        start=1,
    ):

        print(

            f"{index}.",

            plan["house_type"],

            "| Bedrooms:", plan["bedroom_count"],

            "| Rooms:", plan["room_count"],

            "| Types:", sorted(plan["room_types"]),

        )

    online_engine = HybridMaterialRecommender(

        enable_semantic_retrieval=True,

    )

    offline_engine = HybridMaterialRecommender(

        enable_semantic_retrieval=False,

    )

    results = []

    reports = {}

    skipped = []

    EVALUATION_DIR.mkdir(

        parents=True,

        exist_ok=True,

    )

    for index, scenario in enumerate(
        SCENARIOS,
        start=1,
    ):

        print("\n" + "=" * 65)

        print(
            f"SCENARIO {index}:",
            scenario["name"],
        )

        floorplan = select_floorplan(

            floorplans,

            scenario["target"],

        )

        if floorplan is None:

            print(
                "[SKIPPED] Required floorplan unavailable."
            )

            skipped.append(
                scenario["name"]
            )

            continue

        print("Floorplan:", floorplan)

        try:

            report, evaluation = run_scenario(

                scenario,

                floorplan,

                online_engine,

                offline_engine,

                knowledge_base,

            )

        except Exception as error:

            print(
                "[FAIL]",
                type(error).__name__,
                str(error),
            )

            results.append({

                "scenario": scenario["name"],

                "passed": False,

                "execution_error": str(error),

            })

            continue

        results.append(evaluation)

        reports[scenario["name"]] = report

        print(
            "Requirements:",
            evaluation["total_requirements"],
        )

        print(
            "Successful:",
            evaluation["successful_requirements"],
        )

        print(
            "Unresolved:",
            evaluation["unresolved_requirements"],
        )

        print(
            "Coverage:",
            evaluation["coverage_percentage"],
            "%",
        )

        print(
            "Execution time:",
            evaluation["execution_seconds"],
            "seconds",
        )

        for metric, data in evaluation[
            "metrics"
        ].items():

            status = (

                "PASS"

                if data["passed"] == data["total"]

                else "FAIL"

            )

            print(

                f"[{status}]",

                metric,

                f"{data['passed']}/{data['total']}",

            )

        for unresolved in evaluation[
            "unresolved_details"
        ]:

            print(

                "[UNRESOLVED]",

                unresolved["requirement_id"],

                unresolved["category"],

            )

        for violation in evaluation[
            "violations"
        ]:

            print(
                "[VIOLATION]",
                violation,
            )

        save_json(

            report,

            EVALUATION_DIR
            / f"scenario_{index}_report.json",

        )

        save_json(

            evaluation,

            EVALUATION_DIR
            / f"scenario_{index}_evaluation.json",

        )

    # --------------------------------------------------------
    # 9. CROSS-SCENARIO EVALUATION
    # --------------------------------------------------------

    cross_checks = {}

    baseline = reports.get(
        "Standard 2BHK"
    )

    premium = reports.get(
        "Premium preference variation"
    )

    offline = reports.get(
        "Offline recommendation"
    )

    print("\n" + "=" * 65)
    print("CROSS-SCENARIO EVALUATION")
    print("=" * 65)

    if baseline and premium:

        sensitivity = compare_preferences(

            baseline,

            premium,

        )

        cross_checks[
            "preference_sensitivity"
        ] = sensitivity

        print(

            "Changed primary materials:",

            sensitivity[
                "changed_primary_materials"
            ],

            "/",

            sensitivity[
                "compared_requirements"
            ],

        )

        print(

            "Preference change percentage:",

            sensitivity[
                "change_percentage"
            ],

        )

    if baseline and offline:

        consistency = (

            material_selection_snapshot(baseline)

            == material_selection_snapshot(offline)

        )

        cross_checks[
            "offline_selection_consistency"
        ] = consistency

        print(

            "Offline selection consistency:",

            "PASS" if consistency else "FAIL",

        )

    # --------------------------------------------------------
    # 10. AGGREGATE RESULTS
    # --------------------------------------------------------

    passed = sum(

        result["passed"]

        for result in results

    )

    failed = len(results) - passed

    aggregate = Counter()

    for result in results:

        for metric, data in result.get(
            "metrics",
            {},
        ).items():

            aggregate[
                f"{metric}_passed"
            ] += data["passed"]

            aggregate[
                f"{metric}_total"
            ] += data["total"]

    aggregate_metrics = {}

    for key, total in aggregate.items():

        if not key.endswith("_total"):
            continue

        metric = key[:-6]

        metric_passed = aggregate[
            f"{metric}_passed"
        ]

        aggregate_metrics[metric] = {

            "passed": metric_passed,

            "total": total,

            "percentage": percentage(

                metric_passed,

                total,

            ),

        }

    total_requirements = sum(

        result.get("total_requirements", 0)

        for result in results

    )

    successful_requirements = sum(

        result.get("successful_requirements", 0)

        for result in results

    )

    overall_coverage = percentage(

        successful_requirements,

        total_requirements,

    )

    final_summary = {

        "planned_scenarios": len(SCENARIOS),

        "executed_scenarios": len(results),

        "passed_scenarios": passed,

        "failed_scenarios": failed,

        "skipped_scenarios": skipped,

        "total_requirements": total_requirements,

        "successful_requirements": (
            successful_requirements
        ),

        "overall_coverage_percentage": (
            overall_coverage
        ),

        "aggregate_metrics": aggregate_metrics,

        "cross_scenario_checks": cross_checks,

        "scenario_results": results,

        "gemini_live_test": "deferred",

        "engineering_verified": False,

        "construction_ready": False,

    }

    output_path = (

        EVALUATION_DIR
        / "comprehensive_evaluation_report.json"

    )

    save_json(

        final_summary,

        output_path,

    )

    print("\n" + "=" * 65)
    print("FINAL EVALUATION SUMMARY")
    print("=" * 65)

    print("Planned scenarios:", len(SCENARIOS))
    print("Executed scenarios:", len(results))
    print("Passed scenarios:", passed)
    print("Failed scenarios:", failed)
    print("Skipped scenarios:", len(skipped))

    print(
        "Total requirements:",
        total_requirements,
    )

    print(
        "Successful recommendations:",
        successful_requirements,
    )

    print(
        "Overall coverage:",
        overall_coverage,
        "%",
    )

    print("\nAGGREGATE METRICS")

    for metric, data in aggregate_metrics.items():

        print(

            metric,

            f"{data['passed']}/{data['total']}",

            f"({data['percentage']}%)",

        )

    print("\nReport saved:", output_path)

    if (

        failed

        or cross_checks.get(
            "offline_selection_consistency"
        ) is False

    ):

        raise SystemExit(1)


if __name__ == "__main__":

    main()
