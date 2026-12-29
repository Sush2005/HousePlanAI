
"""
Connectivity Model Builder Tests
================================

Stage 4 - Milestone 6 - Step 6.9.1
"""

import json

from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_directional_geometry_model,
    build_connectivity_geometry_model,
    initialize_complete_connectivity_constraints,
    validate_completed_connectivity_model,
    get_connectivity_model_build_summary,
    verify_connectivity_constraint_coverage,
    CONNECTIVITY_REGISTRY_CATEGORIES,
)

from utils.test_multiple_directional_requirements_v1 import (
    make_room,
    make_spec,
)

from utils.test_attachment_constraints_v1 import (
    make_attached_room,
)

from utils.test_adjacency_constraints_v1 import (
    adjacency,
)

from utils.test_direct_access_constraints_v1 import (
    connection,
    access,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
)

from utils.test_reified_contact_constraints_v1 import (
    raises_value_error,
)


LIVING = "living_1"
MASTER = "master_1"
KITCHEN = "kitchen_1"
BATHROOM = "bathroom_1"
GARDEN = "garden_1"
PARKING = "parking_1"


def create_raw_spec(include_requirements=True):

    rooms = [
        make_room(LIVING, "LivingRoom"),

        make_room(MASTER, "MasterRoom"),

        make_room(KITCHEN, "Kitchen"),

        make_room(PARKING, "Parking"),
    ]

    if include_requirements:

        rooms.extend([
            make_attached_room(
                BATHROOM,
                "Bathroom",
                MASTER,
            ),

            make_attached_room(
                GARDEN,
                "Garden",
                LIVING,
            ),
        ])

        relationships = [
            adjacency(KITCHEN, LIVING),

            connection(LIVING, PARKING),

            adjacency(GARDEN, PARKING),

            access(LIVING, GARDEN),

            adjacency(
                MASTER,
                GARDEN,
                priority="soft",
            ),
        ]

    else:

        rooms.extend([
            make_room(BATHROOM, "Bathroom"),

            make_room(GARDEN, "Garden"),
        ])

        relationships = []

    return make_spec(
        90,
        90,
        rooms,
        relationships,
    )


def main():

    print(
        "\n===== CONNECTIVITY MODEL BUILDER TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. COMPLETE MODEL BUILDING
    # ========================================================

    print("\n--- Complete connectivity model building ---")

    raw_spec = create_raw_spec()

    original_spec = deepcopy(raw_spec)

    context = build_connectivity_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    metadata = context["connectivity_model"]

    check(
        "Connectivity model created",
        "connectivity_model" in context,
    )

    check(
        "Connectivity model initialized",
        metadata["initialized"],
    )

    check(
        "Model building completed",
        metadata["build_completed"],
    )

    check(
        "Correct model stage",
        metadata["stage"] == "connectivity_geometry",
    )

    check(
        "Eight build steps recorded",
        len(metadata["build_steps"]) == 8,
    )

    check(
        "Six room geometries available",
        len(context["room_variables"]) == 6,
    )

    check(
        "Building footprint available",
        "building_variables" in context,
    )

    check(
        "Fundamental model preserved",
        context["fundamental_model"]["initialized"],
    )

    check(
        "Directional model preserved",
        context["directional_model"]["initialized"],
    )

    # ========================================================
    # 2. CONNECTIVITY INITIALIZATION
    # ========================================================

    print("\n--- Connectivity layer initialization ---")

    check(
        "Connectivity information initialized",
        "connectivity_information" in context,
    )

    check(
        "Adjacency constraints initialized",
        context["adjacency_constraints_initialized"],
    )

    check(
        "Direct access constraints initialized",
        context["direct_access_constraints_initialized"],
    )

    check(
        "Attachment constraints initialized",
        context["attachment_constraints_initialized"],
    )

    check(
        "Spatial connectivity initialized",
        "spatial_connectivity_information" in context,
    )

    check(
        "Two mandatory adjacency constraints applied",
        len(
            context["applied_adjacency_constraints"]
        ) == 2,
    )

    check(
        "Two mandatory direct access constraints applied",
        len(
            context["applied_direct_access_constraints"]
        ) == 2,
    )

    check(
        "Two mandatory attachments applied",
        len(
            context["applied_attachment_constraints"]
        ) == 2,
    )

    check(
        "Five unique reified contacts created",
        len(
            context["reified_contact_variables"]
        ) == 5,
    )

    # ========================================================
    # 3. CONSTRAINT COVERAGE
    # ========================================================

    print("\n--- Constraint coverage verification ---")

    coverage = metadata["coverage"]

    check(
        "Constraint coverage successful",
        coverage["success"],
    )

    check(
        "Six mandatory requirements expected",
        coverage[
            "expected_mandatory_requirements"
        ] == 6,
    )

    check(
        "Six mandatory requirements applied",
        coverage[
            "applied_mandatory_requirements"
        ] == 6,
    )

    check(
        "Five mandatory contact activations",
        coverage["activation_coverage"][
            "registered_activations"
        ] == 5,
    )

    check(
        "No missing mandatory requirements",
        coverage["requirement_coverage"][
            "missing_count"
        ] == 0,
    )

    check(
        "No duplicate mandatory requirements",
        coverage["requirement_coverage"][
            "duplicate_count"
        ] == 0,
    )

    check(
        "No unexpected mandatory requirements",
        coverage["requirement_coverage"][
            "unexpected_count"
        ] == 0,
    )

    check(
        "Fresh coverage verification successful",
        verify_connectivity_constraint_coverage(
            context
        )["success"],
    )

    # ========================================================
    # 4. MODEL VALIDITY
    # ========================================================

    print("\n--- Mathematical model validity ---")

    check(
        "CP-SAT model valid",
        context["model"].validate() == "",
    )

    check(
        "Completed model validation successful",
        validate_completed_connectivity_model(
            context
        )["success"],
    )

    check(
        "Model validity metadata correct",
        metadata["model_valid"],
    )

    check(
        "Solver not executed during model building",
        not metadata["solver_executed"],
    )

    check(
        "Geometry not falsely verified",
        not metadata["geometry_verified"],
    )

    check(
        "Doors remain unimplemented",
        not metadata["doors_implemented"],
    )

    check(
        "Soft optimization remains pending",
        not metadata["soft_optimization_implemented"],
    )

    # ========================================================
    # 5. MODEL BUILD SUMMARY
    # ========================================================

    print("\n--- Model build summary ---")

    summary = get_connectivity_model_build_summary(
        context
    )

    check(
        "Summary initialized",
        summary["initialized"],
    )

    check(
        "Six rooms reported",
        summary["total_rooms"] == 6,
    )

    check(
        "Six mandatory requirements reported",
        summary[
            "mandatory_connectivity_requirements"
        ] == 6,
    )

    check(
        "Five unique contacts reported",
        summary["unique_geometric_contacts"] == 5,
    )

    check(
        "One soft preference preserved",
        summary["soft_connectivity_requirements"] == 1,
    )

    check(
        "Three perimeter requirements reported",
        summary["perimeter_contact_requirements"] == 3,
    )

    check(
        "Four direct access requirements reported",
        summary["direct_access_requirements"] == 4,
    )

    check(
        "Summary coverage verified",
        summary["constraint_coverage_verified"],
    )

    check(
        "Summary JSON serializable",
        json.loads(json.dumps(summary)) == summary,
    )

    # ========================================================
    # 6. COMPARE WITH DIRECTIONAL MODEL
    # ========================================================

    print("\n--- Directional model extension ---")

    directional = build_directional_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    check(
        "Original room count preserved",
        len(directional["room_ids"])
        == len(context["room_ids"]),
    )

    check(
        "Connectivity adds mathematical constraints",
        len(context["model"].proto.constraints)
        > len(directional["model"].proto.constraints),
    )

    check(
        "Connectivity adds contact variables",
        len(context["model"].proto.variables)
        > len(directional["model"].proto.variables),
    )

    check(
        "Prepared architectural inputs preserved",
        directional["prepared_inputs"]
        == context["prepared_inputs"],
    )

    # ========================================================
    # 7. DUPLICATE INITIALIZATION
    # ========================================================

    print("\n--- Duplicate initialization ---")

    original_constraint_count = len(
        context["model"].proto.constraints
    )

    check(
        "Duplicate connectivity initialization rejected",
        raises_value_error(
            lambda:
                initialize_complete_connectivity_constraints(
                    context
                )
        ),
    )

    check(
        "Duplicate initialization adds no constraints",
        len(context["model"].proto.constraints)
        == original_constraint_count,
    )

    # ========================================================
    # 8. INCOMPLETE MODEL VALIDATION
    # ========================================================

    print("\n--- Incomplete model validation ---")

    incomplete = build_directional_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    check(
        "Incomplete connectivity model rejected",
        raises_value_error(
            lambda: validate_completed_connectivity_model(
                incomplete
            )
        ),
    )

    check(
        "Uninitialized model summary rejected",
        raises_value_error(
            lambda: get_connectivity_model_build_summary(
                incomplete
            )
        ),
    )

    # ========================================================
    # 9. DAMAGED CONSTRAINT COVERAGE
    # ========================================================

    print("\n--- Damaged constraint coverage ---")

    damaged = build_connectivity_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    record = next(
        item
        for item in damaged["constraint_registry"]
        if item.get("category")
        in CONNECTIVITY_REGISTRY_CATEGORIES
    )

    damaged["constraint_registry"].remove(record)

    check(
        "Damaged constraint coverage rejected",
        raises_value_error(
            lambda: validate_completed_connectivity_model(
                damaged
            )
        ),
    )

    # ========================================================
    # 10. EMPTY CONNECTIVITY REQUIREMENTS
    # ========================================================

    print("\n--- Empty connectivity requirements ---")

    empty = build_connectivity_geometry_model(
        create_raw_spec(
            include_requirements=False
        ),
        config=TEST_CONFIG,
    )

    empty_summary = get_connectivity_model_build_summary(
        empty
    )

    check(
        "Empty connectivity model initialized",
        empty_summary["initialized"],
    )

    check(
        "Zero mandatory connectivity requirements",
        empty_summary[
            "mandatory_connectivity_requirements"
        ] == 0,
    )

    check(
        "Zero applied connectivity requirements",
        empty_summary[
            "applied_connectivity_requirements"
        ] == 0,
    )

    check(
        "Zero unique geometric contacts",
        empty_summary["unique_geometric_contacts"] == 0,
    )

    check(
        "Zero perimeter requirements",
        empty_summary[
            "perimeter_contact_requirements"
        ] == 0,
    )

    check(
        "Zero soft preferences",
        empty_summary[
            "soft_connectivity_requirements"
        ] == 0,
    )

    check(
        "Empty constraint coverage valid",
        empty_summary["constraint_coverage_verified"],
    )

    check(
        "Empty mathematical model valid",
        empty["model"].validate() == "",
    )

    # ========================================================
    # 11. INPUT PRESERVATION
    # ========================================================

    print("\n--- Input preservation ---")

    check(
        "Original raw specification unchanged",
        raw_spec == original_spec,
    )

    check(
        "Model metadata JSON serializable",
        json.loads(json.dumps(metadata)) == metadata,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print(
        "\n===== CONNECTIVITY MODEL BUILD SUMMARY ====="
    )

    print(json.dumps(summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll connectivity model builder tests passed!"
    )


if __name__ == "__main__":

    main()
