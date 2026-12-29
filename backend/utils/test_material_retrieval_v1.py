
import numpy as np

from utils.material_embeddings_v1 import (
    MaterialEmbeddingEngine,
)

from utils.material_vector_store_v1 import (
    MaterialVectorStore,
)

from utils.material_retrieval_v1 import (
    MaterialRetrievalEngine,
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

    print("=" * 60)
    print("MATERIAL SEMANTIC RETRIEVAL TEST")
    print("=" * 60)

    preferences = {
        "location": "Chennai",
        "budget": "standard",
        "climate": "hot_humid",
        "style": "modern",
        "maintenance": "low",
        "eco_friendly": True,
    }

    # --------------------------------------------------------
    # 1. Embedding generation
    # --------------------------------------------------------

    engine = MaterialEmbeddingEngine()

    sample_embeddings = engine.encode([
        "AAC blocks for wall construction",
        "Slip resistant bathroom flooring",
    ])

    check(
        "Embedding generation successful",
        sample_embeddings.shape == (2, 384),
    )

    check(
        "Embedding values are finite",
        np.isfinite(sample_embeddings).all(),
    )

    check(
        "Embeddings are normalized",
        np.allclose(
            np.linalg.norm(
                sample_embeddings,
                axis=1,
            ),
            1.0,
            atol=1e-5,
        ),
    )

    query_embedding = engine.encode_query(
        "Bathroom floor tiles"
    )

    check(
        "Query embedding shape correct",
        query_embedding.shape == (384,),
    )

    # --------------------------------------------------------
    # 2. Persistent vector store
    # --------------------------------------------------------

    store = MaterialVectorStore(
        embedding_engine=engine
    )

    status = store.initialize()

    check(
        "Vector store initialized",
        status in ["loaded", "built"],
    )

    check(
        "All 45 documents indexed",
        len(store.documents) == 45,
    )

    check(
        "Correct vector matrix shape",
        store.embeddings.shape == (45, 384),
    )

    check(
        "Embedding file saved",
        store.embedding_path.exists(),
    )

    check(
        "Document file saved",
        store.document_path.exists(),
    )

    check(
        "Manifest file saved",
        store.manifest_path.exists(),
    )

    reloaded_store = MaterialVectorStore(
        embedding_engine=engine
    )

    check(
        "Persistent vector store reloaded",
        reloaded_store.load(),
    )

    check(
        "Reloaded embeddings preserved",
        np.array_equal(
            store.embeddings,
            reloaded_store.embeddings,
        ),
    )

    # --------------------------------------------------------
    # 3. Semantic search
    # --------------------------------------------------------

    results = store.search(
        query="Lightweight wall blocks",
        category="wall",
        top_k=3,
    )

    check(
        "Semantic search returns results",
        bool(results),
    )

    check(
        "Top-k respected",
        len(results) <= 3,
    )

    check(
        "Category filtering works",
        all(
            item["category"] == "wall"
            for item in results
        ),
    )

    similarities = [
        item["similarity"]
        for item in results
    ]

    check(
        "Similarity ranking is descending",
        similarities == sorted(
            similarities,
            reverse=True,
        ),
    )

    check(
        "Cosine similarity range valid",
        all(
            -1 <= score <= 1
            for score in similarities
        ),
    )

    check(
        "Exact material ID filtering works",
        [
            item["material_id"]
            for item in store.search(
                query="Wall material",
                allowed_material_ids=[
                    "wall_aac_001"
                ],
            )
        ] == ["wall_aac_001"],
    )

    check(
        "Empty allowed list returns no results",
        store.search(
            query="Wall material",
            allowed_material_ids=[],
        ) == [],
    )

    # --------------------------------------------------------
    # 4. Hybrid filtered retrieval
    # --------------------------------------------------------

    retriever = MaterialRetrievalEngine(
        vector_store=store
    )

    bathroom = retriever.retrieve(
        "Bathroom",
        "flooring",
        preferences,
    )

    check(
        "Bathroom retrieval successful",
        bathroom["success"],
    )

    check(
        "Bathroom safety filter preserved",
        [
            item["material_id"]
            for item in bathroom["results"]
        ] == ["floor_antiskid_001"],
    )

    walls = retriever.retrieve(
        "Building",
        "wall",
        preferences,
    )

    check(
        "Building wall retrieval successful",
        walls["success"],
    )

    check(
        "Only rule-approved IDs retrieved",
        all(
            item["material_id"]
            in walls["allowed_material_ids"]
            for item in walls["results"]
        ),
    )

    check(
        "Climate-incompatible material excluded",
        "wall_cseb_001" not in [
            item["material_id"]
            for item in walls["results"]
        ],
    )

    economy = {
        **preferences,
        "budget": "economy",
    }

    economy_walls = retriever.retrieve(
        "Building",
        "wall",
        economy,
    )

    check(
        "Budget-incompatible AAC excluded",
        "wall_aac_001" not in [
            item["material_id"]
            for item in economy_walls["results"]
        ],
    )

    entrance = retriever.retrieve(
        "Building",
        "door",
        economy,
    )

    check(
        "No compatible material handled safely",
        entrance["status"]
        == "no_compatible_material",
    )

    check(
        "No unrestricted fallback retrieval",
        entrance["results"] == [],
    )

    # --------------------------------------------------------
    # 5. Display sample retrievals
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("SAMPLE SEMANTIC RETRIEVAL")
    print("=" * 60)

    cases = [
        ("Building", "wall"),
        ("LivingRoom", "flooring"),
        ("Kitchen", "countertop"),
        ("Bathroom", "flooring"),
        ("Parking", "outdoor_surface"),
    ]

    for room_type, category in cases:

        result = retriever.retrieve(
            room_type,
            category,
            preferences,
        )

        print(f"\n{room_type} - {category}")

        print(
            "Eligible materials:",
            result["eligible_count"],
        )

        for material in result["results"]:

            print(
                f" - {material['name']}: "
                f"{material['similarity']:.4f}"
            )

    # --------------------------------------------------------
    # 6. Final summary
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
