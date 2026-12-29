
from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    validate_directional_verification_inputs,
    get_directional_verification_reference,
    evaluate_directional_relationship,
    summarize_directional_evaluations,
    summarize_weighted_soft_directional_evaluations,
    verify_directional_geometry,
)

from utils.test_horizontal_constraints_v1 import (
    make_context,
    make_relationship,
    expect_value_error,
)

from utils.test_regional_constraints_v1 import (
    make_regional_relationship,
)

from utils.test_central_constraints_v1 import (
    make_central_relationship,
)

from utils.test_directional_geometry_evaluation_v1 import (
    rectangle,
)


# ==========================================
# 1. Manual geometry fixtures
# ==========================================

def make_geometry():

    return {

        "living_1": rectangle(
            120, 144, 120, 144
        ),

        "master_1": rectangle(
            240, 0, 120, 132
        ),

        "kitchen_1": rectangle(
            0, 0, 96, 108
        ),

        "bathroom_1": rectangle(
            0, 120, 60, 72
        ),

        "common_1": rectangle(
            240, 288, 120, 120
        ),

        "dining_1": rectangle(
            0, 288, 96, 108
        ),
    }


def make_building():

    return rectangle(
        0, 0, 360, 480
    )


def get_valid_relationships():

    return [

        make_relationship(
            "left_of",
            "kitchen_1",
            "living_1",
        ),

        make_relationship(
            "behind",
            "kitchen_1",
            "living_1",
        ),

        make_regional_relationship(
            "master_1",
            "rear_right",
        ),

        make_central_relationship(
            "living_1"
        ),
    ]


def make_report(relationships):

    context = make_context(relationships)

    return verify_directional_geometry(

        context,

        make_geometry(),

        make_building(),
    )


# ==========================================
# 2. Main tests
# ==========================================

def main():

    print(
        "\n===== DIRECTIONAL VERIFICATION "
        "REPORT TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(
            f"Test {passed}: {name} - PASS"
        )


    # Test 1: Valid verification inputs

    context = make_context([])

    rectangles = make_geometry()

    building = make_building()

    check(

        "Valid verification inputs",

        validate_directional_verification_inputs(
            context,
            rectangles,
            building,
        ),
    )


    # Test 2: Missing room geometry

    invalid = deepcopy(rectangles)

    invalid.pop("kitchen_1")

    expect_value_error(
        validate_directional_verification_inputs,
        context,
        invalid,
        building,
    )

    check("Missing room rejection", True)


    # Test 3: Unexpected room geometry

    invalid = deepcopy(rectangles)

    invalid["unknown_1"] = rectangle(
        0, 0, 60, 60
    )

    expect_value_error(
        validate_directional_verification_inputs,
        context,
        invalid,
        building,
    )

    check("Unexpected room rejection", True)


    # Test 4: Invalid room dimensions

    invalid = deepcopy(rectangles)

    invalid["living_1"]["width"] = 0

    expect_value_error(
        validate_directional_verification_inputs,
        context,
        invalid,
        building,
    )

    check("Invalid room geometry rejection", True)


    # Test 5: Invalid building geometry

    expect_value_error(
        validate_directional_verification_inputs,
        context,
        rectangles,
        rectangle(0, 0, 0, 480),
    )

    check("Invalid building rejection", True)


    # Test 6: Indoor reference frame

    reference = (
        get_directional_verification_reference(
            context,
            "living_1",
            building,
        )
    )

    check(

        "Indoor central reference",

        reference["reference_frame"] == "building"

        and reference["rectangle"] == building,
    )


    # Test 7: Empty relationship report

    report = make_report([])

    check(

        "Empty relationship report",

        report["success"]

        and report[
            "total_evaluated_relationships"
        ] == 0

        and report["hard_violation_count"] == 0,
    )


    # Test 8: Empty satisfaction convention

    check(

        "Empty satisfaction convention",

        report["hard_summary"][
            "satisfaction_percentage"
        ] == 100

        and report["weighted_soft_summary"][
            "weighted_satisfaction_percentage"
        ] == 100,
    )


    # Test 9: All hard relationships satisfied

    relationships = get_valid_relationships()

    report = make_report(relationships)

    check(

        "All hard relationships satisfied",

        report["success"]

        and report["hard_summary"]["total"] == 4

        and report["hard_summary"]["satisfied"] == 4,
    )


    # Test 10: Category coverage

    check(

        "All four directional categories",

        all(

            report["category_reports"][category][
                "hard"
            ]["satisfied"] == 1

            for category in (

                "horizontal",

                "vertical",

                "regional",

                "central",
            )
        ),
    )


    # Test 11: Hard horizontal violation

    invalid = make_relationship(
        "right_of",
        "kitchen_1",
        "living_1",
    )

    report = make_report([invalid])

    check(

        "Hard horizontal violation",

        not report["success"]

        and report["hard_violation_count"] == 1,
    )


    # Test 12: Hard vertical violation

    invalid = make_relationship(
        "in_front_of",
        "kitchen_1",
        "living_1",
    )

    report = make_report([invalid])

    check(

        "Hard vertical violation",

        not report["success"]

        and report["hard_violations"][0][
            "category"
        ] == "vertical",
    )


    # Test 13: Hard regional violation

    invalid = make_regional_relationship(
        "kitchen_1",
        "front_right",
    )

    report = make_report([invalid])

    check(

        "Hard regional violation",

        not report["success"]

        and report["hard_violations"][0][
            "category"
        ] == "regional",
    )


    # Test 14: Hard central violation

    invalid = make_central_relationship(
        "kitchen_1"
    )

    report = make_report([invalid])

    check(

        "Hard central violation",

        not report["success"]

        and report["hard_violations"][0][
            "category"
        ] == "central",
    )


    # Test 15: Partial hard satisfaction

    relationships = [

        make_relationship(
            "left_of",
            "kitchen_1",
            "living_1",
        ),

        make_regional_relationship(
            "master_1",
            "front_left",
        ),
    ]

    report = make_report(relationships)

    check(

        "Partial hard satisfaction",

        not report["success"]

        and report["hard_summary"][
            "satisfaction_percentage"
        ] == 50,
    )


    # Test 16: Satisfied soft relationship

    soft_valid = make_regional_relationship(

        "master_1",

        "rear_right",

        priority="soft",

        weight=8,
    )

    report = make_report([soft_valid])

    check(

        "Satisfied soft relationship",

        report["success"]

        and report["soft_summary"]["satisfied"] == 1,
    )


    # Test 17: Violated soft relationship

    soft_invalid = make_regional_relationship(

        "kitchen_1",

        "front_right",

        priority="soft",

        weight=2,
    )

    report = make_report([soft_invalid])

    check(

        "Soft violation does not invalidate layout",

        report["success"]

        and report["soft_violation_count"] == 1

        and not report[
            "all_soft_directional_satisfied"
        ],
    )


    # Test 18: Unweighted soft satisfaction

    report = make_report([

        soft_valid,

        soft_invalid,
    ])

    check(

        "Unweighted soft satisfaction",

        report["soft_summary"][
            "satisfaction_percentage"
        ] == 50,
    )


    # Test 19: Weighted soft satisfaction

    check(

        "Weighted soft satisfaction",

        report["weighted_soft_summary"][
            "weighted_satisfaction_percentage"
        ] == 80,
    )


    # Test 20: Soft weight accounting

    weighted = report["weighted_soft_summary"]

    check(

        "Soft weight accounting",

        weighted["total_weight"] == 10

        and weighted["satisfied_weight"] == 8

        and weighted["violated_weight"] == 2,
    )


    # Test 21: Weighted violation distance

    violation = report["soft_violations"][0]

    check(

        "Weighted violation distance",

        weighted["weighted_violation_distance"]

        == 2 * violation["violation_distance"],
    )


    # Test 22: Mixed hard and soft requirements

    relationships = (

        get_valid_relationships()

        + [soft_valid, soft_invalid]
    )

    report = make_report(relationships)

    check(

        "Mixed hard and soft requirements",

        report["success"]

        and report["hard_violation_count"] == 0

        and report["soft_violation_count"] == 1

        and report[
            "total_evaluated_relationships"
        ] == 6,
    )


    # Test 23: Hard failure cannot be compensated
    # by satisfied soft preferences

    relationships = [

        make_central_relationship(
            "kitchen_1"
        ),

        soft_valid,
    ]

    report = make_report(relationships)

    check(

        "Hard priority protection",

        not report["success"]

        and report["hard_violation_count"] == 1

        and report["soft_violation_count"] == 0,
    )


    # Test 24: Deferred hard relationship

    connected = {

        "type": "connected",

        "source": "kitchen_1",

        "target": "dining_1",

        "priority": "hard",
    }

    report = make_report([connected])

    check(

        "Deferred hard relationship preservation",

        report["success"]

        and not report["all_relationships_evaluated"]

        and len(
            report["deferred_relationships"]["hard"]
        ) == 1,
    )


    # Test 25: Deferred soft relationship

    near = {

        "type": "near",

        "source": "kitchen_1",

        "target": "living_1",

        "priority": "soft",

        "weight": 7,
    }

    report = make_report([near])

    check(

        "Deferred soft relationship preservation",

        report["total_deferred_relationships"] == 1

        and report["deferred_relationships"][
            "soft"
        ][0]["weight"] == 7,
    )


    # Test 26: Total relationship accounting

    relationships = (

        get_valid_relationships()

        + [soft_valid, soft_invalid]

        + [connected, near]
    )

    report = make_report(relationships)

    check(

        "Complete relationship accounting",

        report["total_input_relationships"] == 8

        and report[
            "total_evaluated_relationships"
        ] == 6

        and report[
            "total_deferred_relationships"
        ] == 2,
    )


    # Test 27: Independence from constraint registry

    context = make_context(
        get_valid_relationships()
    )

    # No directional constraints have been added.

    report = verify_directional_geometry(
        context,
        make_geometry(),
        make_building(),
    )

    check(

        "Independent of directional constraint registry",

        report["success"]

        and report["hard_summary"]["satisfied"] == 4,
    )


    # Test 28: Independence from cached relationships

    context["directional_information"][
        "hard"
    ]["horizontal"].clear()

    report = verify_directional_geometry(
        context,
        make_geometry(),
        make_building(),
    )

    check(

        "Independent of cached directional information",

        report["hard_summary"]["total"] == 4

        and report["category_reports"][
            "horizontal"
        ]["hard"]["total"] == 1,
    )


    # Test 29: Geometry violation magnitude

    invalid = make_relationship(
        "right_of",
        "kitchen_1",
        "living_1",
    )

    report = make_report([invalid])

    check(

        "Violation magnitude",

        report["hard_violations"][0][
            "violation_distance"
        ] == 240

        and report["hard_violations"][0][
            "violation_distance_ft"
        ] == 20,
    )


    # Test 30: Invalid soft weight rejection

    invalid_evaluation = {

        "priority": "soft",

        "weight": 11,

        "satisfied": True,

        "violation_distance": 0,
    }

    expect_value_error(

        summarize_weighted_soft_directional_evaluations,

        [invalid_evaluation],
    )

    check("Invalid soft weight rejection", True)


    # Test 31: Hard evaluation rejected by
    # weighted soft summarizer

    invalid_evaluation["priority"] = "hard"

    invalid_evaluation["weight"] = 5

    expect_value_error(

        summarize_weighted_soft_directional_evaluations,

        [invalid_evaluation],
    )

    check("Invalid weighted priority rejection", True)


    # Test 32: Input preservation

    context = make_context(relationships)

    rectangles = make_geometry()

    building = make_building()

    original_relationships = deepcopy(

        context["prepared_inputs"]["relationships"]
    )

    original_rectangles = deepcopy(rectangles)

    original_building = deepcopy(building)

    report = verify_directional_geometry(

        context,

        rectangles,

        building,
    )

    check(

        "Input preservation",

        context["prepared_inputs"]["relationships"]

        == original_relationships

        and rectangles == original_rectangles

        and building == original_building,
    )


    # Test 33: Mathematical model preservation

    before = len(
        context["model"].proto.constraints
    )

    verify_directional_geometry(
        context,
        rectangles,
        building,
    )

    check(

        "Mathematical model preservation",

        len(context["model"].proto.constraints)

        == before,
    )


    # Test 34: JSON serialization

    restored = json.loads(
        json.dumps(report)
    )

    check(

        "JSON serialization",

        restored == report,
    )


    # ======================================
    # Final report
    # ======================================

    print(
        "\n===== UNIFIED VERIFICATION SUMMARY ====="
    )

    summary = {

        "success": report["success"],

        "total_input_relationships": (
            report["total_input_relationships"]
        ),

        "total_evaluated_relationships": (
            report["total_evaluated_relationships"]
        ),

        "total_deferred_relationships": (
            report["total_deferred_relationships"]
        ),

        "hard_summary": report["hard_summary"],

        "soft_summary": report["soft_summary"],

        "weighted_soft_summary": (
            report["weighted_soft_summary"]
        ),
    }

    print(json.dumps(summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print("Directional categories:", 4)

    print("CP-SAT executions:", 0)

    print(
        "\nAll directional verification "
        "report tests passed!"
    )


if __name__ == "__main__":

    main()
