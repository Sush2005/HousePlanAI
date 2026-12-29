
from collections import Counter

from utils.material_knowledge_base_v1 import (
    load_material_knowledge_base,
)

from utils.material_documents_v1 import (
    build_material_documents,
    get_material_document,
    build_material_search_query,
)

from utils.material_schema_v1 import (
    validate_material_preferences,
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
    print("MATERIAL DOCUMENT CONVERSION TEST")
    print("=" * 60)

    kb = load_material_knowledge_base()

    documents = build_material_documents(kb)

    # --------------------------------------------------------
    # 1. Document generation
    # --------------------------------------------------------

    check(
        "All materials converted",
        len(documents) == len(kb["materials"]),
    )

    check(
        "45 material documents available",
        len(documents) == 45,
    )

    check(
        "Unique document IDs",
        len({d["id"] for d in documents})
        == len(documents),
    )

    check(
        "Original material IDs preserved",
        {d["id"] for d in documents}
        == {m["id"] for m in kb["materials"]},
    )

    check(
        "All documents contain text",
        all(d["text"].strip() for d in documents),
    )

    check(
        "All documents contain metadata",
        all(d["metadata"] for d in documents),
    )

    categories = {
        d["metadata"]["category"]
        for d in documents
    }

    check(
        "All nine categories preserved",
        len(categories) == 9,
    )

    # --------------------------------------------------------
    # 2. Document content
    # --------------------------------------------------------

    aac = get_material_document(
        documents,
        "wall_aac_001",
    )

    check(
        "Material document lookup",
        aac is not None,
    )

    check(
        "Material name preserved",
        "AAC Blocks" in aac["text"],
    )

    check(
        "Budget information preserved",
        "standard, premium" in aac["text"],
    )

    check(
        "Durability information preserved",
        "4 out of 5" in aac["text"],
    )

    check(
        "Maintenance information preserved",
        "Maintenance requirement: low"
        in aac["text"],
    )

    check(
        "Advantages preserved",
        "Advantages:" in aac["text"],
    )

    check(
        "Limitations preserved",
        "Limitations:" in aac["text"],
    )

    check(
        "Metadata ID preserved",
        aac["metadata"]["material_id"]
        == aac["id"],
    )

    check(
        "Source verification not overstated",
        aac["metadata"]["source_verified"]
        is False,
    )

    check(
        "Unknown document lookup handled",
        get_material_document(
            documents,
            "invalid_id",
        ) is None,
    )

    # --------------------------------------------------------
    # 3. Metadata compatibility
    # --------------------------------------------------------

    check(
        "Metadata contains scalar values only",
        all(
            isinstance(
                value,
                (str, int, float, bool),
            )
            for document in documents
            for value in document["metadata"].values()
        ),
    )

    # --------------------------------------------------------
    # 4. Semantic query generation
    # --------------------------------------------------------

    preferences = validate_material_preferences({
        "location": "Chennai",
        "budget": "standard",
        "climate": "hot_humid",
        "style": "modern",
        "maintenance": "low",
        "eco_friendly": True,
    })

    query = build_material_search_query(
        "Bathroom",
        "flooring",
        preferences,
    )

    check(
        "Room included in query",
        "bathroom" in query.lower(),
    )

    check(
        "Category included in query",
        "flooring" in query.lower(),
    )

    check(
        "Budget included in query",
        "standard" in query,
    )

    check(
        "Climate included in query",
        "hot humid" in query,
    )

    check(
        "Style included in query",
        "modern" in query,
    )

    check(
        "Maintenance included in query",
        "low" in query,
    )

    check(
        "Sustainability included in query",
        "environmentally responsible" in query,
    )

    # --------------------------------------------------------
    # 5. Deterministic document generation
    # --------------------------------------------------------

    check(
        "Document generation is deterministic",
        documents == build_material_documents(kb),
    )

    # --------------------------------------------------------
    # 6. Display sample document
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("SAMPLE MATERIAL DOCUMENT")
    print("=" * 60)

    print(aac["text"])

    print("\nSAMPLE SEMANTIC QUERY")

    print(query)

    print("\nDOCUMENT DISTRIBUTION")

    counts = Counter(
        d["metadata"]["category"]
        for d in documents
    )

    for category, count in sorted(counts.items()):
        print(f"{category}: {count}")

    # --------------------------------------------------------
    # 7. Final summary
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
