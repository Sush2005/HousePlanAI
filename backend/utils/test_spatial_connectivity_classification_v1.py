
"""
Spatial Connectivity Classification Tests
==========================================

Stage 4 - Milestone 6 - Step 6.7.1
"""

import json
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_directional_geometry_model,
    initialize_connectivity_information,
    add_all_adjacency_constraints,
    add_all_direct_access_constraints,
    add_all_attachment_constraints,
    classify_spatial_connectivity,
    collect_applied_connectivity_requirements,
    initialize_spatial_connectivity_information,
    get_spatial_connectivity_summary,
    get_reified_contact_summary,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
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

from utils.test_reified_contact_constraints_v1 import (
    raises_value_error,
)


LIVING = "living_1"
MASTER = "master_1"
KITCHEN = "kitchen_1"
BATHROOM = "bathroom_1"
GARDEN = "garden_1"
PARKING = "parking_1"


def create_context(
    include_requirements=True,
    apply_constraints=True,
):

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

    specification = make_spec(
        90,
        90,
        rooms,
        relationships,
    )

    context = build_directional_geometry_model(
        specification,
        config=TEST_CONFIG,
    )

    initialize_connectivity_information(
        context
    )

    if apply_constraints:

        add_all_adjacency_constraints(context)

        add_all_direct_access_constraints(context)

        add_all_attachment_constraints(context)

    return context


def main():

    print(
        "\n===== SPATIAL CONNECTIVITY "
        "CLASSIFICATION TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. SPATIAL CLASSIFICATION
    # ========================================================

    print("\n--- Spatial classification ---")

    context = create_context()

    indoor = classify_spatial_connectivity(
        context,
        MASTER,
        BATHROOM,
    )

    check(
        "Indoor-indoor classified correctly",
        indoor["connectivity_type"] == "indoor_indoor",
    )

    check(
        "Indoor contact does not require perimeter",
        not indoor["requires_perimeter_contact"],
    )

    mixed = classify_spatial_connectivity(
        context,
        LIVING,
        GARDEN,
    )

    check(
        "Indoor-outdoor classified correctly",
        mixed["connectivity_type"] == "indoor_outdoor",
    )

    check(
        "Indoor-outdoor requires perimeter contact",
        mixed["requires_perimeter_contact"],
    )

    check(
        "Indoor room identified correctly",
        mixed["indoor_room"] == LIVING,
    )

    check(
        "Outdoor room identified correctly",
        mixed["outdoor_room"] == GARDEN,
    )

    reverse = classify_spatial_connectivity(
        context,
        GARDEN,
        LIVING,
    )

    check(
        "Reverse pair classification consistent",
        reverse["connectivity_type"]
        == mixed["connectivity_type"],
    )

    check(
        "Reverse pair preserves indoor identity",
        reverse["indoor_room"] == LIVING,
    )

    check(
        "Reverse pair preserves outdoor identity",
        reverse["outdoor_room"] == GARDEN,
    )

    check(
        "Original source direction preserved",
        reverse["source_zone"] == "outdoor"
        and reverse["target_zone"] == "indoor",
    )

    outdoor = classify_spatial_connectivity(
        context,
        GARDEN,
        PARKING,
    )

    check(
        "Outdoor-outdoor classified correctly",
        outdoor["connectivity_type"]
        == "outdoor_outdoor",
    )

    check(
        "Outdoor pair does not require perimeter",
        not outdoor["requires_perimeter_contact"],
    )

    # ========================================================
    # 2. REQUIREMENT COLLECTION
    # ========================================================

    print("\n--- Requirement collection ---")

    requirements = (
        collect_applied_connectivity_requirements(
            context
        )
    )

    check(
        "Six mandatory requirements collected",
        len(requirements) == 6,
    )

    check(
        "Soft adjacency not treated as mandatory",
        all(
            record["priority"] == "hard"
            for record in requirements
        ),
    )

    check(
        "Two adjacency requirements collected",
        sum(
            record["type"] == "adjacent_to"
            for record in requirements
        ) == 2,
    )

    check(
        "One connection collected",
        sum(
            record["type"] == "connected"
            for record in requirements
        ) == 1,
    )

    check(
        "One access collected",
        sum(
            record["type"] == "access"
            for record in requirements
        ) == 1,
    )

    check(
        "Two attachments collected",
        sum(
            record["type"] == "attachment"
            for record in requirements
        ) == 2,
    )

    # ========================================================
    # 3. SPATIAL CONNECTIVITY INITIALIZATION
    # ========================================================

    print("\n--- Spatial connectivity initialization ---")

    original = deepcopy(
        context["prepared_inputs"]
    )

    original_registry = deepcopy(
        context["constraint_registry"]
    )

    before = len(
        context["model"].proto.constraints
    )

    information = (
        initialize_spatial_connectivity_information(
            context
        )
    )

    check(
        "Spatial connectivity initialized",
        "spatial_connectivity_information" in context,
    )

    check(
        "Three spatial groups created",
        len(information["groups"]) == 3,
    )

    check(
        "Two indoor-indoor requirements",
        len(
            information["groups"]["indoor_indoor"]
        ) == 2,
    )

    check(
        "Three indoor-outdoor requirements",
        len(
            information["groups"]["indoor_outdoor"]
        ) == 3,
    )

    check(
        "One outdoor-outdoor requirement",
        len(
            information["groups"]["outdoor_outdoor"]
        ) == 1,
    )

    check(
        "Original inputs unchanged",
        context["prepared_inputs"] == original,
    )

    check(
        "Original registry unchanged",
        context["constraint_registry"]
        == original_registry,
    )

    check(
        "No redundant mathematical constraints added",
        len(context["model"].proto.constraints)
        == before,
    )

    check(
        "Duplicate initialization rejected",
        raises_value_error(
            lambda: (
                initialize_spatial_connectivity_information(
                    context
                )
            )
        ),
    )

    # ========================================================
    # 4. SPATIAL CONNECTIVITY SUMMARY
    # ========================================================

    print("\n--- Spatial connectivity summary ---")

    summary = get_spatial_connectivity_summary(
        context
    )

    check(
        "Six semantic requirements preserved",
        summary["total_requirements"] == 6,
    )

    check(
        "Five unique geometric contacts",
        summary["unique_contact_definitions"] == 5,
    )

    check(
        "Three perimeter requirements",
        summary["perimeter_contact_requirements"] == 3,
    )

    check(
        "Two unique perimeter contacts",
        summary["unique_perimeter_contacts"] == 2,
    )

    check(
        "Four direct access requirements",
        summary["direct_access_requirements"] == 4,
    )

    check(
        "Three perimeter direct access requirements",
        summary[
            "perimeter_direct_access_requirements"
        ] == 3,
    )

    check(
        "Contact count matches solver registry",
        summary["unique_contact_definitions"]
        == get_reified_contact_summary(
            context
        )["total_contact_definitions"],
    )

    check(
    "Perimeter verification implemented",
    summary["perimeter_verification_implemented"],
)

    check(
        "Doors remain pending",
        not summary["doors_implemented"],
    )

    check(
        "Summary JSON serialization",
        json.loads(json.dumps(summary)) == summary,
    )

    # ========================================================
    # 5. INVALID CLASSIFICATION
    # ========================================================

    print("\n--- Invalid classification ---")

    check(
        "Unknown source rejected",
        raises_value_error(
            lambda: classify_spatial_connectivity(
                context,
                "unknown",
                GARDEN,
            )
        ),
    )

    check(
        "Unknown target rejected",
        raises_value_error(
            lambda: classify_spatial_connectivity(
                context,
                LIVING,
                "unknown",
            )
        ),
    )

    check(
        "Self-connectivity rejected",
        raises_value_error(
            lambda: classify_spatial_connectivity(
                context,
                LIVING,
                LIVING,
            )
        ),
    )

    incomplete_context = create_context(
        apply_constraints=False,
    )

    check(
        "Uninitialized connectivity layers rejected",
        raises_value_error(
            lambda: (
                initialize_spatial_connectivity_information(
                    incomplete_context
                )
            )
        ),
    )

    check(
        "Missing spatial summary rejected",
        raises_value_error(
            lambda: get_spatial_connectivity_summary(
                incomplete_context
            )
        ),
    )

    # ========================================================
    # 6. EMPTY REQUIREMENTS
    # ========================================================

    print("\n--- Empty spatial connectivity ---")

    empty_context = create_context(
        include_requirements=False,
    )

    initialize_spatial_connectivity_information(
        empty_context
    )

    empty_summary = (
        get_spatial_connectivity_summary(
            empty_context
        )
    )

    check(
        "Empty spatial connectivity accepted",
        empty_summary["initialized"],
    )

    check(
        "Zero mandatory requirements",
        empty_summary["total_requirements"] == 0,
    )

    check(
        "Zero perimeter requirements",
        empty_summary[
            "perimeter_contact_requirements"
        ] == 0,
    )

    check(
        "Zero unique contacts",
        empty_summary["unique_contact_definitions"] == 0,
    )

    check(
        "All spatial groups empty",
        all(
            not records
            for records in empty_summary[
                "groups"
            ].values()
        ),
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print("\n===== SPATIAL CONNECTIVITY SUMMARY =====")

    print(json.dumps(summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll spatial connectivity "
        "classification tests passed!"
    )


if __name__ == "__main__":

    main()
