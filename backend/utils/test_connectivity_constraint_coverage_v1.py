
"""
Connectivity Constraint Coverage Tests
=======================================

Stage 4 - Milestone 6 - Step 6.8.4
"""

import json

from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    CONNECTIVITY_REGISTRY_CATEGORIES,
    REIFIED_CONTACT_CATEGORY,
    collect_mandatory_connectivity_requirements,
    collect_applied_connectivity_constraints,
    get_connectivity_semantic_key,
    get_verification_contact_key,
    verify_connectivity_constraint_coverage,
)

from utils.test_spatial_connectivity_classification_v1 import (
    create_context,
    LIVING,
    KITCHEN,
    GARDEN,
    MASTER,
)


def get_semantic_records(context):

    return [
        record
        for record in context["constraint_registry"]
        if record.get("category")
        in CONNECTIVITY_REGISTRY_CATEGORIES
    ]


def get_activation_records(context):

    return [
        record
        for record in context["constraint_registry"]
        if record.get("category")
        == REIFIED_CONTACT_CATEGORY
        and record.get("type")
        == "mandatory_contact_activation"
    ]


def main():

    print(
        "\n===== CONNECTIVITY CONSTRAINT "
        "COVERAGE TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. COMPLETE COVERAGE
    # ========================================================

    print("\n--- Complete constraint coverage ---")

    context = create_context()

    original_inputs = deepcopy(
        context["prepared_inputs"]
    )

    original_registry = deepcopy(
        context["constraint_registry"]
    )

    original_constraint_count = len(
        context["model"].proto.constraints
    )

    report = verify_connectivity_constraint_coverage(
        context
    )

    check(
        "Complete coverage verified",
        report["success"],
    )

    check(
        "Verification performed",
        report["verification_performed"],
    )

    check(
        "Six expected mandatory requirements",
        report["expected_mandatory_requirements"] == 6,
    )

    check(
        "Six applied mandatory requirements",
        report["applied_mandatory_requirements"] == 6,
    )

    check(
        "Five expected unique contacts",
        report["expected_unique_contacts"] == 5,
    )

    check(
        "Five registered geometric contacts",
        report["registered_geometric_contacts"] == 5,
    )

    check(
        "All connectivity layers initialized",
        report["all_layers_initialized"],
    )

    check(
        "Semantic coverage verified",
        report["semantic_coverage_verified"],
    )

    check(
        "Contact references verified",
        report["contact_references_verified"],
    )

    check(
        "Mandatory activations verified",
        report["mandatory_activation_coverage_verified"],
    )

    check(
        "Zero invalid applied records",
        report["invalid_applied_record_count"] == 0,
    )

    check(
        "Mathematical model valid",
        report["model_valid"],
    )

    check(
        "Geometry not falsely verified",
        not report["geometry_verified"],
    )

    check(
        "Doors not falsely verified",
        not report["doors_verified"],
    )

    check(
        "Mathematical encoding proof not falsely claimed",
        not report[
            "mathematical_encoding_independently_verified"
        ],
    )

    # ========================================================
    # 2. SEMANTIC AND GEOMETRIC IDENTITIES
    # ========================================================

    print("\n--- Requirement identities ---")

    expected = collect_mandatory_connectivity_requirements(
        context
    )

    applied = collect_applied_connectivity_constraints(
        context
    )

    check(
        "Six expected semantic records",
        len(expected) == 6,
    )

    check(
        "Six applied semantic records",
        len(applied) == 6,
    )

    garden_requirements = [
        item for item in expected
        if {item["source"], item["target"]}
        == {LIVING, GARDEN}
    ]

    check(
        "Two garden requirements preserved",
        len(garden_requirements) == 2,
    )

    check(
        "Garden semantic identities remain distinct",
        get_connectivity_semantic_key(
            garden_requirements[0]
        )
        != get_connectivity_semantic_key(
            garden_requirements[1]
        ),
    )

    check(
        "Garden geometric contact reused",
        get_verification_contact_key(
            garden_requirements[0]
        )
        == get_verification_contact_key(
            garden_requirements[1]
        ),
    )

    # ========================================================
    # 3. MISSING SEMANTIC CONSTRAINT
    # ========================================================

    print("\n--- Missing semantic constraint ---")

    missing_context = create_context()

    record = get_semantic_records(missing_context)[0]

    missing_context["constraint_registry"].remove(record)

    missing_report = verify_connectivity_constraint_coverage(
        missing_context
    )

    check(
        "Missing requirement detected",
        not missing_report["success"],
    )

    check(
        "Exactly one missing requirement",
        missing_report[
            "requirement_coverage"
        ]["missing_count"] == 1,
    )

    check(
        "Five applied requirements remain",
        missing_report[
            "applied_mandatory_requirements"
        ] == 5,
    )

    check(
        "Missing source correctly identified",
        missing_report[
            "requirement_coverage"
        ]["missing_requirements"][0]["source"]
        == record["source"],
    )

    # ========================================================
    # 4. DUPLICATE SEMANTIC CONSTRAINT
    # ========================================================

    print("\n--- Duplicate semantic constraint ---")

    duplicate_context = create_context()

    record = deepcopy(
        get_semantic_records(duplicate_context)[0]
    )

    duplicate_context["constraint_registry"].append(
        record
    )

    duplicate_report = (
        verify_connectivity_constraint_coverage(
            duplicate_context
        )
    )

    check(
        "Duplicate requirement rejected",
        not duplicate_report["success"],
    )

    check(
        "Exactly one duplicate detected",
        duplicate_report[
            "requirement_coverage"
        ]["duplicate_count"] == 1,
    )

    check(
        "Seven applied records detected",
        duplicate_report[
            "applied_mandatory_requirements"
        ] == 7,
    )

    # ========================================================
    # 5. UNEXPECTED SEMANTIC CONSTRAINT
    # ========================================================

    print("\n--- Unexpected semantic constraint ---")

    unexpected_context = create_context()

    record = deepcopy(
        get_semantic_records(unexpected_context)[0]
    )

    record["source"] = KITCHEN
    record["target"] = MASTER

    unexpected_context["constraint_registry"].append(
        record
    )

    unexpected_report = (
        verify_connectivity_constraint_coverage(
            unexpected_context
        )
    )

    check(
        "Unexpected requirement rejected",
        not unexpected_report["success"],
    )

    check(
        "Exactly one unexpected requirement",
        unexpected_report[
            "requirement_coverage"
        ]["unexpected_count"] == 1,
    )

    # ========================================================
    # 6. INVALID CONTACT REFERENCE
    # ========================================================

    print("\n--- Invalid contact reference ---")

    invalid_context = create_context()

    record = get_semantic_records(invalid_context)[0]

    record["contact_id"] = 999999

    invalid_report = verify_connectivity_constraint_coverage(
        invalid_context
    )

    check(
        "Invalid contact reference rejected",
        not invalid_report["success"],
    )

    check(
        "Contact reference verification failed",
        not invalid_report[
            "contact_references_verified"
        ],
    )

    check(
        "Missing contact violation identified",
        "missing_geometric_contact"
        in invalid_report[
            "invalid_applied_records"
        ][0]["violations"],
    )

    # ========================================================
    # 7. INCORRECT GEOMETRIC CONTACT
    # ========================================================

    print("\n--- Incorrect geometric contact ---")

    mismatch_context = create_context()

    records = get_semantic_records(mismatch_context)

    first = records[0]

    different = next(
        item for item in records
        if item["contact_id"] != first["contact_id"]
    )

    first["contact_id"] = different["contact_id"]

    mismatch_report = (
        verify_connectivity_constraint_coverage(
            mismatch_context
        )
    )

    check(
        "Incorrect contact rejected",
        not mismatch_report["success"],
    )

    check(
        "Geometric mismatch identified",
        any(
            "geometric_contact_mismatch"
            in item["violations"]
            for item in mismatch_report[
                "invalid_applied_records"
            ]
        ),
    )

    # ========================================================
    # 8. INCORRECT SEMANTICS
    # ========================================================

    print("\n--- Incorrect relationship semantics ---")

    semantics_context = create_context()

    record = next(
        item for item in get_semantic_records(
            semantics_context
        )
        if item["type"] == "adjacent_to"
    )

    record["requires_direct_access"] = True

    semantics_report = (
        verify_connectivity_constraint_coverage(
            semantics_context
        )
    )

    check(
        "Incorrect direct access semantics rejected",
        not semantics_report["success"],
    )

    check(
        "Direct access violation identified",
        any(
            "incorrect_direct_access_semantics"
            in item["violations"]
            for item in semantics_report[
                "invalid_applied_records"
            ]
        ),
    )

    attachment_context = create_context()

    record = next(
        item for item in get_semantic_records(
            attachment_context
        )
        if item["type"] == "attachment"
    )

    record["parent_room"] = KITCHEN

    attachment_report = (
        verify_connectivity_constraint_coverage(
            attachment_context
        )
    )

    check(
        "Incorrect attachment parent rejected",
        not attachment_report["success"],
    )

    check(
        "Attachment parent violation identified",
        any(
            "incorrect_attachment_parent"
            in item["violations"]
            for item in attachment_report[
                "invalid_applied_records"
            ]
        ),
    )

    # ========================================================
    # 9. MANDATORY CONTACT ACTIVATION
    # ========================================================

    print("\n--- Mandatory contact activation ---")

    activation_context = create_context()

    contacts = activation_context[
        "reified_contact_variables"
    ]

    contact = next(iter(contacts.values()))

    contact["mandatory"] = False

    activation_report = (
        verify_connectivity_constraint_coverage(
            activation_context
        )
    )

    check(
        "Non-mandatory contact rejected",
        not activation_report["success"],
    )

    check(
        "Mandatory contact violation identified",
        any(
            "contact_not_mandatory"
            in item["violations"]
            for item in activation_report[
                "invalid_applied_records"
            ]
        ),
    )

    missing_activation_context = create_context()

    activation_records = get_activation_records(
        missing_activation_context
    )

    check(
        "Five activation records available",
        len(activation_records) == 5,
    )

    removed = activation_records[0]

    missing_activation_context[
        "constraint_registry"
    ].remove(removed)

    missing_activation_report = (
        verify_connectivity_constraint_coverage(
            missing_activation_context
        )
    )

    check(
        "Missing activation rejected",
        not missing_activation_report["success"],
    )

    check(
        "Missing activation ID identified",
        removed["contact_id"]
        in missing_activation_report[
            "activation_coverage"
        ]["missing_activation_ids"],
    )

    duplicate_activation_context = create_context()

    record = deepcopy(
        get_activation_records(
            duplicate_activation_context
        )[0]
    )

    duplicate_activation_context[
        "constraint_registry"
    ].append(record)

    duplicate_activation_report = (
        verify_connectivity_constraint_coverage(
            duplicate_activation_context
        )
    )

    check(
        "Duplicate activation rejected",
        not duplicate_activation_report["success"],
    )

    check(
        "Duplicate activation ID identified",
        record["contact_id"]
        in duplicate_activation_report[
            "activation_coverage"
        ]["duplicate_activation_ids"],
    )

    # ========================================================
    # 10. MISSING INITIALIZATION
    # ========================================================

    print("\n--- Missing layer initialization ---")

    incomplete_context = create_context()

    incomplete_context[
        "attachment_constraints_initialized"
    ] = False

    incomplete_report = (
        verify_connectivity_constraint_coverage(
            incomplete_context
        )
    )

    check(
        "Incomplete layer initialization rejected",
        not incomplete_report["success"],
    )

    check(
        "Missing attachment initialization identified",
        "attachment_constraints_initialized"
        in incomplete_report[
            "missing_initialization_flags"
        ],
    )

    # ========================================================
    # 11. EMPTY CONNECTIVITY REQUIREMENTS
    # ========================================================

    print("\n--- Empty connectivity requirements ---")

    empty_context = create_context(
        include_requirements=False
    )

    empty_report = verify_connectivity_constraint_coverage(
        empty_context
    )

    check(
        "Empty coverage accepted",
        empty_report["success"],
    )

    check(
        "Zero expected requirements",
        empty_report[
            "expected_mandatory_requirements"
        ] == 0,
    )

    check(
        "Zero applied requirements",
        empty_report[
            "applied_mandatory_requirements"
        ] == 0,
    )

    check(
        "Zero expected contacts",
        empty_report["expected_unique_contacts"] == 0,
    )

    check(
        "Zero registered contacts",
        empty_report[
            "registered_geometric_contacts"
        ] == 0,
    )

    check(
        "Empty activation coverage valid",
        empty_report[
            "mandatory_activation_coverage_verified"
        ],
    )

    # ========================================================
    # 12. INPUT AND MODEL PRESERVATION
    # ========================================================

    print("\n--- Input and model preservation ---")

    check(
        "Original prepared inputs unchanged",
        context["prepared_inputs"] == original_inputs,
    )

    check(
        "Original constraint registry unchanged",
        context["constraint_registry"]
        == original_registry,
    )

    check(
        "No mathematical constraints added",
        len(context["model"].proto.constraints)
        == original_constraint_count,
    )

    check(
        "Coverage report JSON serializable",
        json.loads(json.dumps(report)) == report,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    compact_summary = {
        key: value
        for key, value in report.items()
        if key != "record_reports"
    }

    print(
        "\n===== CONNECTIVITY CONSTRAINT "
        "COVERAGE SUMMARY ====="
    )

    print(json.dumps(compact_summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll connectivity constraint "
        "coverage tests passed!"
    )


if __name__ == "__main__":

    main()
