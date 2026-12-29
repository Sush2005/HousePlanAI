
import unittest

from copy import deepcopy

from pydantic import ValidationError

from utils.vastu_schema_v1 import (
    validate_vastu_preferences,
    validate_vastu_rule,
    validate_vastu_knowledge_base,
)

from utils.vastu_knowledge_base_v1 import (
    load_vastu_knowledge_base,
    get_all_vastu_rules,
    get_vastu_rule_by_room,
    get_vastu_rule_by_id,
    get_preferred_directions,
    get_direction_label,
    summarize_vastu_knowledge_base,
)


class TestVastuKnowledgeBase(
    unittest.TestCase
):

    @classmethod
    def setUpClass(cls):

        cls.kb = load_vastu_knowledge_base()

        cls.summary = (
            summarize_vastu_knowledge_base(
                cls.kb
            )
        )

        cls.kitchen_rule = (
            get_vastu_rule_by_room(
                cls.kb,
                "Kitchen",
            )
        )

    # -----------------------------------------------------
    # Knowledge base tests
    # -----------------------------------------------------

    def test_01_knowledge_base_loaded(self):

        self.assertIsInstance(
            self.kb,
            dict,
        )

    def test_02_version(self):

        self.assertEqual(
            self.kb["version"],
            "1.0",
        )

    def test_03_total_rules(self):

        self.assertEqual(
            len(get_all_vastu_rules(self.kb)),
            10,
        )

    def test_04_room_coverage(self):

        self.assertTrue(
            self.summary[
                "all_room_types_covered"
            ]
        )

    def test_05_unique_rule_ids(self):

        ids = [
            rule["id"]
            for rule in self.kb["rules"]
        ]

        self.assertEqual(
            len(ids),
            len(set(ids)),
        )

    def test_06_reference_frame(self):

        self.assertEqual(
            self.kb["reference_frame"],
            "building_footprint",
        )

    def test_07_total_weight(self):

        self.assertEqual(
            self.summary["total_rule_weight"],
            70,
        )

    # -----------------------------------------------------
    # Rule retrieval tests
    # -----------------------------------------------------

    def test_08_kitchen_rule(self):

        self.assertEqual(
            self.kitchen_rule[
                "preferred_directions"
            ],
            ["SE"],
        )

    def test_09_kitchen_alternative(self):

        self.assertIn(
            "NW",
            self.kitchen_rule[
                "alternative_directions"
            ],
        )

    def test_10_master_bedroom(self):

        self.assertEqual(
            get_preferred_directions(
                self.kb,
                "MasterRoom",
            ),
            ["SW"],
        )

    def test_11_pooja_room(self):

        self.assertEqual(
            get_preferred_directions(
                self.kb,
                "PoojaRoom",
            ),
            ["NE"],
        )

    def test_12_rule_by_id(self):

        rule = get_vastu_rule_by_id(
            self.kb,
            "vastu_kitchen_001",
        )

        self.assertEqual(
            rule["room_type"],
            "Kitchen",
        )

    def test_13_unknown_room(self):

        self.assertIsNone(
            get_vastu_rule_by_room(
                self.kb,
                "UnknownRoom",
            )
        )

    def test_14_unknown_rule_id(self):

        self.assertIsNone(
            get_vastu_rule_by_id(
                self.kb,
                "unknown_rule",
            )
        )

    def test_15_direction_label(self):

        self.assertEqual(
            get_direction_label("SE"),
            "South-East",
        )

    def test_16_invalid_direction_label(self):

        with self.assertRaises(ValueError):

            get_direction_label("ABC")

    # -----------------------------------------------------
    # User preference tests
    # -----------------------------------------------------

    def test_17_default_preferences(self):

        result = validate_vastu_preferences(
            {}
        )

        self.assertFalse(
            result["enabled"]
        )

        self.assertEqual(
            result["mode"],
            "balanced",
        )

    def test_18_valid_preferences(self):

        result = validate_vastu_preferences({
            "enabled": True,
            "plot_facing": "east",
            "mode": "balanced",
        })

        self.assertTrue(
            result["enabled"]
        )

    def test_19_normalized_preferences(self):

        result = validate_vastu_preferences({
            "enabled": True,
            "plot_facing": " NORTH ",
            "mode": " STRICT ",
        })

        self.assertEqual(
            result["plot_facing"],
            "north",
        )

        self.assertEqual(
            result["mode"],
            "strict",
        )

    def test_20_all_plot_facings(self):

        for facing in [
            "north",
            "east",
            "south",
            "west",
        ]:

            with self.subTest(facing=facing):

                result = (
                    validate_vastu_preferences({
                        "enabled": True,
                        "plot_facing": facing,
                    })
                )

                self.assertEqual(
                    result["plot_facing"],
                    facing,
                )

    def test_21_invalid_plot_facing(self):

        with self.assertRaises(
            ValidationError
        ):

            validate_vastu_preferences({
                "enabled": True,
                "plot_facing": "random",
            })

    def test_22_missing_plot_facing(self):

        with self.assertRaises(
            ValidationError
        ):

            validate_vastu_preferences({
                "enabled": True,
            })

    def test_23_invalid_mode(self):

        with self.assertRaises(
            ValidationError
        ):

            validate_vastu_preferences({
                "mode": "maximum",
            })

    def test_24_unknown_preference_field(self):

        with self.assertRaises(
            ValidationError
        ):

            validate_vastu_preferences({
                "unexpected": True,
            })

    # -----------------------------------------------------
    # Invalid rule tests
    # -----------------------------------------------------

    def test_25_invalid_weight(self):

        rule = deepcopy(
            self.kitchen_rule
        )

        rule["weight"] = 15

        with self.assertRaises(
            ValidationError
        ):

            validate_vastu_rule(rule)

    def test_26_invalid_direction(self):

        rule = deepcopy(
            self.kitchen_rule
        )

        rule["preferred_directions"] = [
            "ABC"
        ]

        with self.assertRaises(
            ValidationError
        ):

            validate_vastu_rule(rule)

    def test_27_duplicate_directions(self):

        rule = deepcopy(
            self.kitchen_rule
        )

        rule["preferred_directions"] = [
            "SE",
            "SE",
        ]

        with self.assertRaises(
            ValidationError
        ):

            validate_vastu_rule(rule)

    def test_28_overlapping_directions(self):

        rule = deepcopy(
            self.kitchen_rule
        )

        rule["discouraged_directions"] = [
            "SE"
        ]

        with self.assertRaises(
            ValidationError
        ):

            validate_vastu_rule(rule)

    def test_29_empty_preferred_directions(self):

        rule = deepcopy(
            self.kitchen_rule
        )

        rule["preferred_directions"] = []

        with self.assertRaises(
            ValidationError
        ):

            validate_vastu_rule(rule)

    def test_30_duplicate_rule_id(self):

        data = deepcopy(self.kb)

        data["rules"][1]["id"] = (
            data["rules"][0]["id"]
        )

        with self.assertRaises(
            ValidationError
        ):

            validate_vastu_knowledge_base(
                data
            )

    def test_31_duplicate_room_type(self):

        data = deepcopy(self.kb)

        data["rules"][1]["room_type"] = (
            data["rules"][0]["room_type"]
        )

        with self.assertRaises(
            ValidationError
        ):

            validate_vastu_knowledge_base(
                data
            )

    def test_32_advisory_flags(self):

        self.assertFalse(
            self.summary[
                "scientifically_validated"
            ]
        )

        self.assertFalse(
            self.summary[
                "engineering_verified"
            ]
        )

    def test_33_missing_knowledge_base(self):

        with self.assertRaises(
            FileNotFoundError
        ):

            load_vastu_knowledge_base(
                "nonexistent_vastu_file.json"
            )


if __name__ == "__main__":

    kb = load_vastu_knowledge_base()

    summary = summarize_vastu_knowledge_base(
        kb
    )

    print("\n" + "=" * 65)

    print(
        "HOUSEPLAN AI - VASTU KNOWLEDGE BASE"
    )

    print("=" * 65)

    print(
        "Version:",
        summary["version"],
    )

    print(
        "Total rules:",
        summary["total_rules"],
    )

    print(
        "Total rule weight:",
        summary["total_rule_weight"],
    )

    print(
        "Covered room types:",
        len(summary["covered_room_types"]),
    )

    print(
        "Missing room types:",
        summary["missing_room_types"],
    )

    print(
        "High priority rules:",
        summary["high_priority_rules"],
    )

    print(
        "Sources verified:",
        summary["sources_verified"],
    )

    print("\nAVAILABLE VASTU RULES")

    print("-" * 65)

    for rule in kb["rules"]:

        print(
            f"{rule['room_type']:<15}"
            f"Preferred: "
            f"{','.join(rule['preferred_directions']):<10}"
            f"Weight: {rule['weight']}"
        )

    print("\nRUNNING VALIDATION TESTS\n")

    unittest.main(
        verbosity=2,
    )
