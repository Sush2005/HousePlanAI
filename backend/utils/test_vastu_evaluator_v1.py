
import argparse
import unittest

from copy import deepcopy
from pathlib import Path

from utils.vastu_knowledge_base_v1 import (
    load_vastu_knowledge_base,
    get_vastu_rule_by_room,
)

from utils.vastu_evaluator_v1 import (
    extract_building_reference,
)

from utils.vastu_rule_engine_v1 import (
    classify_direction,
    validate_direction_coverage,
    calculate_room_compatibility,
    get_compliance_level,
)

from utils.vastu_evaluator_v1 import (
    evaluate_vastu_geometry,
    evaluate_floorplan_vastu,
    aggregate_vastu_results,
    resolve_plot_facing,
    save_vastu_report,
)


def make_coverage(**values):

    coverage = {

        direction: 0.0

        for direction in [
            "N", "NE", "E", "SE",
            "S", "SW", "W", "NW", "C",
        ]

    }

    coverage.update(values)

    return coverage


def make_room(
    room_id,
    room_type,
    x,
    y,
    width=80,
    length=80,
    outdoor=False,
):

    return {

        "room_id": room_id,

        "room_type": room_type,

        "is_outdoor_space": outdoor,

        "geometry_inches": {

            "x": x,

            "y": y,

            "width": width,

            "length": length,

        },

    }


class TestVastuEvaluator(unittest.TestCase):

    def setUp(self):

        self.kb = load_vastu_knowledge_base()

        self.kitchen_rule = (
            get_vastu_rule_by_room(
                self.kb,
                "Kitchen",
            )
        )

        self.plot = {

            "x": 0,
            "y": 0,
            "width": 600,
            "length": 600,

        }

        self.building = {

            "x": 100,
            "y": 100,
            "width": 300,
            "length": 300,

        }

        self.rooms = [

            make_room(
                "master_1",
                "MasterRoom",
                110, 310,
            ),

            make_room(
                "kitchen_1",
                "Kitchen",
                310, 310,
            ),

            make_room(
                "pooja_1",
                "PoojaRoom",
                310, 110,
            ),

            make_room(
                "living_1",
                "LivingRoom",
                210, 110,
            ),

            make_room(
                "bathroom_1",
                "Bathroom",
                110, 210,
            ),

        ]

    def evaluate(
        self,
        rooms=None,
        facing="south",
    ):

        return evaluate_vastu_geometry(

            rooms=(
                self.rooms
                if rooms is None
                else rooms
            ),

            plot_reference=self.plot,

            building_reference=self.building,

            plot_facing=facing,

            knowledge_base=self.kb,

        )

    # -----------------------------------------------------
    # Direction compatibility
    # -----------------------------------------------------

    def test_01_preferred_direction(self):

        self.assertEqual(
            classify_direction(
                "SE", self.kitchen_rule
            ),
            "preferred",
        )

    def test_02_alternative_direction(self):

        self.assertEqual(
            classify_direction(
                "NW", self.kitchen_rule
            ),
            "alternative",
        )

    def test_03_neutral_direction(self):

        self.assertEqual(
            classify_direction(
                "E", self.kitchen_rule
            ),
            "neutral",
        )

    def test_04_discouraged_direction(self):

        self.assertEqual(
            classify_direction(
                "NE", self.kitchen_rule
            ),
            "discouraged",
        )

    def test_05_invalid_direction(self):

        with self.assertRaises(ValueError):

            classify_direction(
                "ABC",
                self.kitchen_rule,
            )

    # -----------------------------------------------------
    # Compatibility scores
    # -----------------------------------------------------

    def test_06_full_preferred_score(self):

        result = calculate_room_compatibility(
            make_coverage(SE=100),
            self.kitchen_rule,
        )

        self.assertEqual(
            result["score"], 100
        )

    def test_07_full_alternative_score(self):

        result = calculate_room_compatibility(
            make_coverage(NW=100),
            self.kitchen_rule,
        )

        self.assertEqual(
            result["score"], 70
        )

    def test_08_full_neutral_score(self):

        result = calculate_room_compatibility(
            make_coverage(E=100),
            self.kitchen_rule,
        )

        self.assertEqual(
            result["score"], 40
        )

    def test_09_full_discouraged_score(self):

        result = calculate_room_compatibility(
            make_coverage(NE=100),
            self.kitchen_rule,
        )

        self.assertEqual(
            result["score"], 0
        )

    def test_10_mixed_zone_score(self):

        result = calculate_room_compatibility(
            make_coverage(SE=60, E=40),
            self.kitchen_rule,
        )

        self.assertAlmostEqual(
            result["score"], 76
        )

    def test_11_weighted_points(self):

        result = calculate_room_compatibility(
            make_coverage(SE=60, E=40),
            self.kitchen_rule,
        )

        self.assertAlmostEqual(
            result["weighted_points"], 7.6
        )

    def test_12_invalid_coverage_total(self):

        with self.assertRaises(ValueError):

            validate_direction_coverage(
                make_coverage(SE=50)
            )

    def test_13_negative_coverage(self):

        with self.assertRaises(ValueError):

            validate_direction_coverage(
                make_coverage(SE=110, E=-10)
            )

    def test_14_missing_direction(self):

        with self.assertRaises(ValueError):

            validate_direction_coverage({
                "SE": 100
            })

    def test_15_non_finite_coverage(self):

        with self.assertRaises(ValueError):

            validate_direction_coverage(
                make_coverage(SE=float("nan"))
            )

    # -----------------------------------------------------
    # Compliance labels
    # -----------------------------------------------------

    def test_16_compliance_levels(self):

        cases = [

            (100, "excellent_match"),

            (90, "excellent_match"),

            (75, "good_match"),

            (50, "partial_match"),

            (0, "low_match"),

        ]

        for score, expected in cases:

            with self.subTest(score=score):

                self.assertEqual(

                    get_compliance_level(score),

                    expected,

                )

    # -----------------------------------------------------
    # House evaluation
    # -----------------------------------------------------

    def test_17_perfect_layout(self):

        report = self.evaluate()

        self.assertEqual(

            report["summary"]["overall_score"],

            100,

        )

    def test_18_evaluated_room_count(self):

        report = self.evaluate()

        self.assertEqual(

            report["summary"]["evaluated_rooms"],

            5,

        )

    def test_19_total_applicable_weight(self):

        report = self.evaluate()

        self.assertEqual(

            report["summary"][
                "maximum_weighted_points"
            ],

            46,

        )

    def test_20_no_improvement_for_perfect(self):

        report = self.evaluate()

        self.assertEqual(

            report["improvement_suggestions"],

            [],

        )

    def test_21_orientation_changes_score(self):

        south = self.evaluate(
            facing="south"
        )

        north = self.evaluate(
            facing="north"
        )

        self.assertGreater(

            south["summary"]["overall_score"],

            north["summary"]["overall_score"],

        )

    def test_22_missing_optional_room(self):

        rooms = [

            room

            for room in self.rooms

            if room["room_type"] != "PoojaRoom"

        ]

        report = self.evaluate(rooms)

        self.assertEqual(

            report["summary"]["overall_score"],

            100,

        )

        self.assertEqual(

            report["summary"][
                "maximum_weighted_points"
            ],

            36,

        )

    def test_23_unsupported_room_excluded(self):

        rooms = deepcopy(self.rooms)

        rooms.append(

            make_room(
                "unknown_1",
                "UnknownRoom",
                210, 210,
            )

        )

        report = self.evaluate(rooms)

        self.assertEqual(

            report["summary"]["unevaluated_rooms"],

            1,

        )

        self.assertEqual(

            report["summary"]["overall_score"],

            100,

        )

    def test_24_no_applicable_rules(self):

        report = self.evaluate([

            make_room(
                "unknown_1",
                "UnknownRoom",
                210, 210,
            )

        ])

        self.assertFalse(report["success"])

        self.assertIsNone(

            report["summary"]["overall_score"]

        )

    def test_25_empty_evaluation(self):

        summary = aggregate_vastu_results([])

        self.assertIsNone(
            summary["overall_score"]
        )

    def test_26_discouraged_kitchen(self):

        report = self.evaluate([

            make_room(
                "kitchen_1",
                "Kitchen",
                310, 110,
            )

        ])

        self.assertEqual(

            report["summary"]["overall_score"],

            0,

        )

        self.assertEqual(

            report["summary"][
                "rooms_with_discouraged_coverage"
            ],

            1,

        )

    def test_27_improvement_generated(self):

        report = self.evaluate([

            make_room(
                "kitchen_1",
                "Kitchen",
                310, 110,
            )

        ])

        self.assertEqual(

            len(report["improvement_suggestions"]),

            1,

        )

    def test_28_outdoor_reference(self):

        report = self.evaluate([

            make_room(
                "garden_1",
                "Garden",
                450, 20,
                outdoor=True,
            )

        ])

        result = report["room_evaluations"][0]

        self.assertEqual(

            result["reference_type"],

            "plot_boundary",

        )

        self.assertEqual(
            result["score"], 100
        )

    def test_29_duplicate_room_ids(self):

        with self.assertRaises(ValueError):

            self.evaluate([

                self.rooms[0],

                self.rooms[0],

            ])

    def test_30_advisory_flags(self):

        report = self.evaluate()

        self.assertFalse(
            report["engineering_verified"]
        )

        self.assertFalse(
            report["construction_ready"]
        )

        self.assertFalse(
            report["scientifically_validated"]
        )

        self.assertFalse(
            report["entrance_evaluated"]
        )

    # -----------------------------------------------------
    # Orientation handling
    # -----------------------------------------------------

    def test_31_unknown_facing_rejected(self):

        with self.assertRaises(ValueError):

            resolve_plot_facing({
                "facing": "unknown"
            })

    def test_32_explicit_facing(self):

        self.assertEqual(

            resolve_plot_facing(

                {"facing": "unknown"},

                "east",

            ),

            "east",

        )

    def test_33_conflicting_facing(self):

        with self.assertRaises(ValueError):

            resolve_plot_facing(

                {"facing": "north"},

                "south",

            )

    # -----------------------------------------------------
    # Floor plan adapter
    # -----------------------------------------------------

    def test_34_floorplan_adapter(self):

        floorplan = {

            "success": True,

            "geometry": {

                "plot": {

                    "width_inches": 600,

                    "length_inches": 600,

                    "facing": "south",

                },

                "building_footprint": {

                    "geometry_inches": (
                        self.building
                    ),

                },

                "rooms": self.rooms,

            },

        }

        report = evaluate_floorplan_vastu(
            floorplan
        )

        self.assertEqual(

            report["summary"]["overall_score"],

            100,

        )

    def test_35_failed_floorplan_rejected(self):

        with self.assertRaises(ValueError):

            evaluate_floorplan_vastu({
                "success": False
            })


# ---------------------------------------------------------
# Evaluate an actual generated floor plan
# ---------------------------------------------------------

def run_actual_floorplan_test(
    floorplan_path,
    facing=None,
):

    report = evaluate_floorplan_vastu(

        floorplan_path,

        plot_facing=facing,

    )

    summary = report["summary"]

    print("\n" + "=" * 75)

    print("ACTUAL FLOOR PLAN - VASTU EVALUATION")

    print("=" * 75)

    print("Plot facing:", report["plot_facing"])

    print("Compass:", report["compass"])

    print(
        "Overall Vastu score:",
        summary["overall_score"],
    )

    print(
        "Compliance level:",
        summary["compliance_level"],
    )

    print(
        "Evaluated rooms:",
        summary["evaluated_rooms"],
    )

    print(
        "Unevaluated rooms:",
        summary["unevaluated_rooms"],
    )

    print(
        "Rooms needing improvement:",
        summary["rooms_needing_improvement"],
    )

    print("\nROOM-WISE EVALUATION")

    print("-" * 75)

    for result in report["room_evaluations"]:

        if not result["applicable"]:

            print(
                result["room_id"],
                "NOT EVALUATED",
            )

            continue

        print(

            f"{result['room_id']:<18}"

            f"{result['room_type']:<15}"

            f"Centre: "
            f"{result['center_direction']:<3} "

            f"Dominant: "
            f"{result['dominant_direction']:<3} "

            f"Score: {result['score']:.2f}%"

        )

    print("\nIMPROVEMENT SUGGESTIONS")

    print("-" * 75)

    for item in report["improvement_suggestions"]:

        print(
            f"\n{item['room_id']} "
            f"({item['score']:.2f}%)"
        )

        for suggestion in item["suggestions"]:

            print("-", suggestion)

    output_path = (

        Path(floorplan_path).parent

        / "vastu_evaluation"

        / "vastu_evaluation_report.json"

    )

    saved_path = save_vastu_report(

        report,

        output_path,

    )

    print("\nReport saved:", saved_path)

    return report


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--floorplan",
        default=None,
    )

    parser.add_argument(

        "--facing",

        choices=[
            "north",
            "east",
            "south",
            "west",
        ],

        default=None,

    )

    args = parser.parse_args()

    print("\n" + "=" * 65)

    print("HOUSEPLAN AI - VASTU EVALUATOR")

    print("=" * 65)

    suite = (
        unittest.defaultTestLoader
        .loadTestsFromTestCase(
            TestVastuEvaluator
        )
    )

    result = unittest.TextTestRunner(
        verbosity=2
    ).run(suite)

    if not result.wasSuccessful():

        raise SystemExit(1)

    if args.floorplan:

        run_actual_floorplan_test(

            args.floorplan,

            args.facing,

        )
