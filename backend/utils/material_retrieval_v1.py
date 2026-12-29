
from utils.material_knowledge_base_v1 import (
    load_material_knowledge_base,
)

from utils.material_schema_v1 import (
    validate_material_preferences,
)

from utils.material_rule_engine_v1 import (
    filter_material_candidates,
)

from utils.material_documents_v1 import (
    build_material_search_query,
)

from utils.material_vector_store_v1 import (
    MaterialVectorStore,
)


class MaterialRetrievalEngine:

    def __init__(self, vector_store=None):

        self.knowledge_base = (
            load_material_knowledge_base()
        )

        self.vector_store = (
            vector_store or MaterialVectorStore()
        )

        self.initialized = False

    def initialize(self):

        status = self.vector_store.initialize(
            self.knowledge_base
        )

        self.initialized = True

        return status

    def retrieve(
        self,
        room_type,
        category,
        preferences,
        top_k=3,
    ):

        if type(top_k) is not int or top_k < 1:
            raise ValueError("Invalid top_k.")

        preferences = validate_material_preferences(
            preferences
        )

        # Stage 1: Mandatory rule-based filtering

        filtered = filter_material_candidates(
            self.knowledge_base,
            room_type,
            category,
            preferences,
        )

        allowed_ids = [
            material["id"]
            for material in filtered[
                "eligible_materials"
            ]
        ]

        # Never search unrestricted materials
        # when no eligible candidate exists.

        if not allowed_ids:

            return {
                "success": False,
                "status": "no_compatible_material",
                "room_type": room_type,
                "category": category,
                "eligible_count": 0,
                "retrieved_count": 0,
                "results": [],
            }

        # Stage 2: Build semantic query

        query = build_material_search_query(
            room_type,
            category,
            preferences,
        )

        # Stage 3: Initialize vector store

        if not self.initialized:
            self.initialize()

        # Stage 4: Restricted semantic retrieval

        results = self.vector_store.search(
            query=query,
            category=category,
            allowed_material_ids=allowed_ids,
            top_k=top_k,
        )

        return {
            "success": bool(results),
            "status": (
                "success"
                if results
                else "no_results"
            ),
            "room_type": room_type,
            "category": category,
            "query": query,
            "eligible_count": len(allowed_ids),
            "retrieved_count": len(results),
            "allowed_material_ids": allowed_ids,
            "results": results,
            "retrieval_method": (
                "rule_filtered_semantic_search"
            ),
            "engineering_verified": False,
        }
