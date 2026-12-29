
import json

from pathlib import Path
from copy import deepcopy
from collections import Counter

from utils.material_schema_v1 import (
    validate_material_preferences,
)

from utils.material_knowledge_base_v1 import (
    load_material_knowledge_base,
)

from utils.material_plan_context_v1 import (
    build_material_plan_context,
)

from utils.material_requirement_planner_v1 import (
    build_material_requirements,
)

from utils.material_rule_engine_v1 import (
    recommend_materials_for_category,
)

from utils.material_retrieval_v1 import (
    MaterialRetrievalEngine,
)


ENGINE_VERSION = "1.0"


# ============================================================
# 1. HYBRID MATERIAL RECOMMENDATION ENGINE
# ============================================================

class HybridMaterialRecommender:

    def __init__(
        self,
        enable_semantic_retrieval=True,
    ):

        self.knowledge_base = (
            load_material_knowledge_base()
        )

        self.enable_semantic_retrieval = (
            enable_semantic_retrieval
        )

        self.retriever = None

        self.semantic_error = None

        self.cache = {}

        self.cache_hits = 0

        self.cache_misses = 0

    # --------------------------------------------------------
    # 2. INITIALIZE SEMANTIC RETRIEVER
    # --------------------------------------------------------

    def initialize_retriever(self):

        if not self.enable_semantic_retrieval:
            return False

        if self.semantic_error is not None:
            return False

        if self.retriever is not None:
            return True

        try:

            self.retriever = (
                MaterialRetrievalEngine()
            )

            self.retriever.initialize()

            return True

        except Exception as error:

            self.semantic_error = str(error)

            self.retriever = None

            return False

    # --------------------------------------------------------
    # 3. GENERATE CACHE KEY
    # --------------------------------------------------------

    @staticmethod
    def build_cache_key(
        room_type,
        category,
        preferences,
        top_k,
    ):

        return json.dumps(
            {
                "room_type": room_type,
                "category": category,
                "preferences": preferences,
                "top_k": top_k,
            },
            sort_keys=True,
        )

    # --------------------------------------------------------
    # 4. GET RULE-BASED RECOMMENDATIONS
    # --------------------------------------------------------

    def get_rule_recommendations(
        self,
        room_type,
        category,
        preferences,
        top_k,
    ):

        return recommend_materials_for_category(
            room_type=room_type,
            category=category,
            preferences=preferences,
            knowledge_base=self.knowledge_base,
            top_k=top_k,
        )

    # --------------------------------------------------------
    # 5. GET SEMANTIC CONTEXT
    # --------------------------------------------------------

    def get_semantic_context(
        self,
        room_type,
        category,
        preferences,
        eligible_count,
    ):

        if not self.initialize_retriever():

            return {
                "available": False,
                "results": [],
                "reason": (
                    "Semantic retrieval disabled "
                    "or unavailable."
                ),
            }

        try:

            result = self.retriever.retrieve(
                room_type=room_type,
                category=category,
                preferences=preferences,
                top_k=max(1, eligible_count),
            )

            return {
                "available": result["success"],
                "results": result["results"],
                "reason": None,
            }

        except Exception as error:

            self.semantic_error = str(error)

            return {
                "available": False,
                "results": [],
                "reason": (
                    "Semantic retrieval failed. "
                    "Rule-based fallback used."
                ),
            }

    # --------------------------------------------------------
    # 6. GENERATE DETERMINISTIC EXPLANATION
    # --------------------------------------------------------

    @staticmethod
    def generate_explanation(
        material,
        room_type,
        category,
    ):

        reasons = material.get(
            "recommendation_reasons", []
        )

        explanation = (
            f"{material['name']} is a catalogue "
            f"option for {category.replace('_', ' ')} "
            f"in the {room_type} application. "
            f"It received a preference compatibility "
            f"score of {material['score']}/100."
        )

        if reasons:

            explanation += (
                " Selection reasons: "
                + "; ".join(reasons)
                + "."
            )

        return explanation

    # --------------------------------------------------------
    # 7. ENRICH MATERIAL WITH RETRIEVED CONTEXT
    # --------------------------------------------------------

    def enrich_material(
        self,
        material,
        semantic_map,
        room_type,
        category,
    ):

        enriched = deepcopy(material)

        semantic_record = semantic_map.get(
            material["material_id"]
        )

        enriched["explanation"] = (
            self.generate_explanation(
                material,
                room_type,
                category,
            )
        )

        enriched["semantic_similarity"] = (
            semantic_record["similarity"]
            if semantic_record
            else None
        )

        enriched["retrieved_context"] = (
            semantic_record["document"]
            if semantic_record
            else None
        )

        enriched["context_retrieved"] = (
            semantic_record is not None
        )

        enriched["explanation_method"] = (
            "deterministic"
        )

        enriched["engineering_verified"] = False

        return enriched

    # --------------------------------------------------------
    # 8. RECOMMEND FOR ONE APPLICATION
    # --------------------------------------------------------

    def recommend_application(
        self,
        room_type,
        category,
        preferences,
        top_k=3,
    ):

        preferences = (
            validate_material_preferences(
                preferences
            )
        )

        cache_key = self.build_cache_key(
            room_type,
            category,
            preferences,
            top_k,
        )

        if cache_key in self.cache:

            self.cache_hits += 1

            return deepcopy(
                self.cache[cache_key]
            )

        self.cache_misses += 1

        rule_result = (
            self.get_rule_recommendations(
                room_type,
                category,
                preferences,
                top_k,
            )
        )

        # Never bypass mandatory constraints.

        if not rule_result["success"]:

            result = {
                "success": False,

                "status": "no_compatible_material",

                "primary_recommendation": None,

                "alternatives": [],

                "eligible_count": 0,

                "semantic_retrieval_used": False,

                "recommendation_method": (
                    "rule_based"
                ),

                "warnings": rule_result.get(
                    "warnings", []
                ),
            }

            self.cache[cache_key] = deepcopy(
                result
            )

            return result

        semantic_context = (
            self.get_semantic_context(
                room_type,
                category,
                preferences,
                rule_result["eligible_count"],
            )
        )

        semantic_map = {
            item["material_id"]: item
            for item in semantic_context["results"]
        }

        primary = self.enrich_material(
            rule_result["primary_recommendation"],
            semantic_map,
            room_type,
            category,
        )

        alternatives = [
            self.enrich_material(
                material,
                semantic_map,
                room_type,
                category,
            )
            for material in rule_result[
                "alternatives"
            ]
        ]

        retrieval_used = any(
            item["context_retrieved"]
            for item in [primary] + alternatives
        )

        warnings = list(
            rule_result.get("warnings", [])
        )

        if not retrieval_used:

            warnings.append(
                "Semantic context unavailable. "
                "Deterministic recommendations used."
            )

        result = {
            "success": True,

            "status": "success",

            "primary_recommendation": primary,

            "alternatives": alternatives,

            "eligible_count": (
                rule_result["eligible_count"]
            ),

            "semantic_retrieval_used": (
                retrieval_used
            ),

            "recommendation_method": (
                "rule_based_with_semantic_context"
                if retrieval_used
                else "rule_based"
            ),

            "warnings": warnings,
        }

        self.cache[cache_key] = deepcopy(
            result
        )

        return result

    # --------------------------------------------------------
    # 9. RECOMMEND FOR ONE PLAN REQUIREMENT
    # --------------------------------------------------------

    def recommend_requirement(
        self,
        requirement,
        preferences,
        top_k=3,
    ):

        result = self.recommend_application(
            room_type=requirement["room_type"],
            category=requirement["category"],
            preferences=preferences,
            top_k=top_k,
        )

        return {
            **deepcopy(requirement),
            **result,
        }

    # --------------------------------------------------------
    # 10. COMPLETE HOUSE RECOMMENDATION
    # --------------------------------------------------------

    def recommend_house(
        self,
        floorplan,
        preferences,
        top_k=3,
    ):

        if type(top_k) is not int or top_k < 1:
            raise ValueError("Invalid top_k.")

        preferences = (
            validate_material_preferences(
                preferences
            )
        )

        self.cache.clear()

        self.cache_hits = 0

        self.cache_misses = 0

        plan_context = (
            build_material_plan_context(
                floorplan
            )
        )

        requirement_plan = (
            build_material_requirements(
                plan_context
            )
        )

        recommendations = []

        for requirement in requirement_plan[
            "requirements"
        ]:

            recommendation = (
                self.recommend_requirement(
                    requirement,
                    preferences,
                    top_k,
                )
            )

            recommendations.append(
                recommendation
            )

        successful = [
            item for item in recommendations
            if item["success"]
        ]

        unresolved = [
            item for item in recommendations
            if not item["success"]
        ]

        semantic_count = sum(
            item["semantic_retrieval_used"]
            for item in recommendations
        )

        total = len(recommendations)

        coverage = (
            round(
                len(successful) / total * 100,
                2,
            )
            if total
            else 0
        )

        warnings = list(
            plan_context["warnings"]
        )

        if unresolved:

            warnings.append(
                f"{len(unresolved)} material "
                f"requirements have no compatible "
                f"catalogue option."
            )

        if self.semantic_error:

            warnings.append(
                "Semantic retrieval encountered "
                "an error. Rule-based fallback used "
                "where necessary."
            )

        warnings.append(
            "Compatibility scores are heuristic "
            "preference scores, not engineering "
            "certifications."
        )

        warnings.append(
            "Catalogue technical claims, local "
            "availability and product specifications "
            "require independent verification."
        )

        status = (
            "success"
            if total and not unresolved
            else "partial_success"
            if successful
            else "no_compatible_materials"
        )

        return {
            "version": ENGINE_VERSION,

            "success": bool(successful),

            "status": status,

            "preferences": preferences,

            "house_type": (
                plan_context["house_type"]
            ),

            "plan_context": plan_context,

            "summary": {
                "total_requirements": total,

                "successful_recommendations": len(
                    successful
                ),

                "unresolved_requirements": len(
                    unresolved
                ),

                "coverage_percentage": coverage,

                "semantic_retrieval_count": (
                    semantic_count
                ),

                "cache_hits": self.cache_hits,

                "cache_misses": self.cache_misses,

                "category_counts": dict(
                    Counter(
                        item["category"]
                        for item in recommendations
                    )
                ),
            },

            "building_recommendations": [
                item for item in recommendations
                if item["scope"] == "building"
            ],

            "room_recommendations": [
                item for item in recommendations
                if item["scope"] == "room"
            ],

            "door_recommendations": [
                item for item in recommendations
                if item["scope"] == "door"
            ],

            "unresolved_requirements": unresolved,

            "recommendations": recommendations,

            "warnings": warnings,

            "external_api_required": False,

            "engineering_verified": False,

            "construction_ready": False,
        }


# ============================================================
# 11. SAVE RECOMMENDATION REPORT
# ============================================================

def save_material_recommendation_report(
    report,
    output_path,
):

    path = Path(output_path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        json.dumps(
            report,
            indent=4,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    return str(path)
