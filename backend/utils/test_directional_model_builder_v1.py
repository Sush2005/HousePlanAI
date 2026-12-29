"""
Unified Directional Model Builder Tests
========================================

Tests automatic construction, validation,
relationship coverage and diverse model support.
"""

from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_directional_geometry_model,
    validate_directional_model,
    get_directional_model_statistics,
    build_fundamental_geometry_model,
)

from utils.test_directional_coverage_v1 import (
    get_relationships,
)

from utils.test_horizontal_constraints_v1 import (
    get_case,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


# ============================================================
# 1. TEST HELPERS
# ============================================================

def make_spec(relationships=None):

    spec = deepcopy(
        get_case("Standard 2BHK")
    )

    if relationships is None:

        relationships = get_relationships()

    spec["relationships"] = deepcopy(
        relationships
    )

    return spec


def make_context(relationships=None):

    return build_directional_geometry_model(
        make_spec(relationships)
    )


def passed(number, name):

    print(f"Test {number}: {name} - PASS")


def expect_value_error(function, *args):

    try:

        function(*args)

    except ValueError:

        return

    raise AssertionError(
        "Expected ValueError."
    )


# ============================================================
# 2. TEST EXECUTION
# ============================================================

def main():

    print(
        "\n===== DIRECTIONAL MODEL BUILDER TESTS ====="
    )

    # Test 1: Unified construction

    context = make_context()

    assert context[
        "directional_model"
    ]["initialized"]

    passed(1, "Unified directional construction")

    # Test 2: Stage metadata

    assert context[
        "directional_model"
    ]["stage"] == "directional_geometry"

    passed(2, "Directional stage metadata")

    # Test 3: Fundamental preservation

    assert context[
        "fundamental_model"
    ]["initialized"]

    passed(3, "Fundamental model preservation")

    # Test 4: Directional preparation

    assert "directional_information" in context

    passed(4, "Automatic directional preparation")

    # Test 5: Horizontal initialization

    assert context[
        "horizontal_constraints_initialized"
    ]

    passed(5, "Horizontal initialization")

    # Test 6: Vertical initialization

    assert context[
        "vertical_constraints_initialized"
    ]

    passed(6, "Vertical initialization")

    # Test 7: Regional initialization

    assert context[
        "regional_constraints_initialized"
    ]

    passed(7, "Regional initialization")

    # Test 8: Central initialization

    assert context[
        "central_constraints_initialized"
    ]

    passed(8, "Central initialization")

    # Test 9: Complete validation

    validation = validate_directional_model(
        context
    )

    assert validation["success"]
    assert validation["passed_checks"] == 3

    passed(9, "Complete model validation")

    # Test 10: Complete coverage

    coverage = validation[
        "directional_coverage"
    ]

    assert coverage["success"]
    assert coverage["coverage_percentage"] == 100

    passed(10, "Complete directional coverage")

    # Test 11: Relationship accounting

    assert coverage["total_hard_directional"] == 4
    assert coverage["total_registered"] == 4

    passed(11, "Relationship accounting")

    # Test 12: Mathematical model validity

    assert context["model"].validate() == ""

    passed(12, "CP-SAT model validity")

    # Test 13: Model statistics

    statistics = (
        get_directional_model_statistics(
            context
        )
    )

    assert statistics["model_valid"]
    assert statistics["total_rooms"] == 6

    passed(13, "Directional model statistics")

    # Test 14: Mathematical constraint accounting

    assert statistics[
        "directional_mathematical_constraints"
    ] == 8

    passed(14, "Mathematical constraint accounting")

    # Test 15: Fundamental variable preservation

    fundamental = (
        build_fundamental_geometry_model(
            make_spec()
        )
    )

    assert len(
        context["model"].proto.variables
    ) == len(
        fundamental["model"].proto.variables
    )

    passed(15, "Fundamental variable preservation")

    # Test 16: Mathematical constraint growth

    assert (
        len(context["model"].proto.constraints)
        - len(fundamental["model"].proto.constraints)
    ) == 8

    passed(16, "Mathematical constraint growth")

    # Test 17: Empty directional requirements

    empty = make_context([])

    report = get_directional_model_statistics(
        empty
    )

    assert report["model_valid"]
    assert report["total_hard_directional"] == 0

    passed(17, "Empty directional requirements")

    # Test 18: Soft directional deferral

    relationships = get_relationships()

    relationships.append({
        "type": "right_of",
        "source": "kitchen_1",
        "target": "living_1",
        "priority": "soft",
        "weight": 7,
    })

    soft_context = make_context(
        relationships
    )

    report = get_directional_model_statistics(
        soft_context
    )

    assert report[
        "soft_directional_deferred"
    ] == 1

    assert soft_context[
        "directional_model"
    ]["soft_optimization_pending"]

    passed(18, "Soft directional deferral")

    # Test 19: Deferred hard relationships

    relationships = get_relationships()

    relationships.append({
        "type": "adjacent_to",
        "source": "kitchen_1",
        "target": "dining_1",
        "priority": "hard",
    })

    deferred = make_context(
        relationships
    )

    report = get_directional_model_statistics(
        deferred
    )

    assert report["model_valid"]

    assert report[
        "non_directional_hard_deferred"
    ] == 1

    assert not report[
        "all_hard_relationships_covered"
    ]

    passed(19, "Deferred hard requirement preservation")

    # Test 20: Contradictory specification rejection

    relationships = [
        {
            "type": "left_of",
            "source": "kitchen_1",
            "target": "living_1",
            "priority": "hard",
        },
        {
            "type": "left_of",
            "source": "living_1",
            "target": "kitchen_1",
            "priority": "hard",
        },
    ]

    expect_value_error(
        build_directional_geometry_model,
        make_spec(relationships),
    )

    passed(20, "Contradictory specification rejection")

    # Test 21: Missing registration detection

    corrupted = make_context()

    entry = next(
        entry
        for entry in corrupted["constraint_registry"]
        if entry["category"] == "horizontal_relationship"
    )

    corrupted["constraint_registry"].remove(
        entry
    )

    validation = validate_directional_model(
        corrupted
    )

    assert not validation["success"]

    assert "directional_coverage" in (
        validation["failed_checks"]
    )

    passed(21, "Missing registration detection")

    # Test 22: Fresh statistics validation

    report = get_directional_model_statistics(
        corrupted
    )

    assert not report["model_valid"]

    passed(22, "Fresh statistics validation")

    # Test 23: Uninitialized model rejection

    expect_value_error(
        get_directional_model_statistics,
        fundamental,
    )

    passed(23, "Uninitialized model rejection")

    # Test 24: Raw input preservation

    spec = make_spec()

    original = deepcopy(spec)

    build_directional_geometry_model(spec)

    assert spec == original

    passed(24, "Raw specification preservation")

    # Test 25: Validation preserves model

    original_model = str(
        context["model"].proto
    )

    validate_directional_model(context)

    get_directional_model_statistics(context)

    assert str(
        context["model"].proto
    ) == original_model

    passed(25, "Mathematical model preservation")

    # Test 26: JSON serialization

    statistics = (
        get_directional_model_statistics(
            context
        )
    )

    json.dumps(statistics)

    json.dumps(
        context["directional_model"]
    )

    passed(26, "JSON serialization")

    # ========================================================
    # DIVERSE CONFIGURATION TESTS
    # ========================================================

    print(
        "\n--- Diverse directional model construction ---"
    )

    total_rooms = 0

    total_directional = 0

    total_deferred = 0

    diverse_results = []

    for index, case in enumerate(
        VALID_CASES,
        start=27,
    ):

        name, raw_spec, validator = case

        diverse_context = (
            build_directional_geometry_model(
                deepcopy(raw_spec)
            )
        )

        report = (
            get_directional_model_statistics(
                diverse_context
            )
        )

        assert report["model_valid"]

        assert report[
            "coverage_percentage"
        ] == 100.0

        total_rooms += report[
            "total_rooms"
        ]

        total_directional += report[
            "total_hard_directional"
        ]

        total_deferred += (
            report[
                "non_directional_hard_deferred"
            ]
            + report[
                "non_directional_soft_deferred"
            ]
        )

        diverse_results.append({
            "name": name,

            "rooms": report["total_rooms"],

            "hard_directional": report[
                "total_hard_directional"
            ],

            "coverage": report[
                "coverage_percentage"
            ],
        })

        passed(
            index,
            f"{name} | "
            f"Rooms: {report['total_rooms']} | "
            f"Coverage: {report['coverage_percentage']}%",
        )

    # Test 38: Complete diverse coverage

    assert len(diverse_results) == 11

    passed(38, "Complete diverse configuration coverage")

    # Test 39: Room accounting

    assert total_rooms == 75

    passed(39, "Diverse room accounting")

    # Test 40: Directional accounting

    assert total_directional == 4

    passed(40, "Diverse directional accounting")

    # Test 41: Deferred relationship accounting

    assert total_deferred == 4

    passed(41, "Diverse deferred relationship accounting")

    print(
        "\n===== DIRECTIONAL MODEL SUMMARY ====="
    )

    statistics = (
        get_directional_model_statistics(
            context
        )
    )

    summary_keys = [
        "stage",
        "initialized",
        "model_valid",
        "total_rooms",
        "total_hard_directional",
        "registered_directional_relationships",
        "directional_mathematical_constraints",
        "horizontal_constraints",
        "vertical_constraints",
        "regional_constraints",
        "central_constraints",
        "coverage_percentage",
        "all_hard_relationships_covered",
    ]

    print(json.dumps({
        key: statistics[key]
        for key in summary_keys
    }, indent=4))

    print(
        "\n===== DIVERSE MODEL SUMMARY ====="
    )

    print(json.dumps({
        "configurations": len(diverse_results),

        "room_instances": total_rooms,

        "hard_directional_relationships":
            total_directional,

        "deferred_relationships":
            total_deferred,
    }, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed: 41")

    print("CP-SAT executions: 0")

    print(
        "\nAll directional model builder tests passed!"
    )


if __name__ == "__main__":

    main()