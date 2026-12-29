
"""
HousePlan AI - Vastu Refinement Tests
"""

import unittest

from unittest.mock import patch

from ortools.sat.python import cp_model

from utils.vastu_refinement_v1 import (
    is_vastu_enabled,
    get_refinement_settings,
    get_vastu_penalty_expression,
    build_vastu_gap_objective,
    evaluate_refinement_geometry,
    accept_compactness_candidate,
    prefer_accessibility_candidate,
    verify_strict_vastu_geometry,
    build_vastu_refinement_report,
)


def create_context(
    enabled=True,
    mode="balanced",
):

    model = cp_model.CpModel()

    penalty = model.new_int_var(
        0, 10, "kitchen_penalty"
    )

    gap = model.new_int_var(
        0, 10000, "gap"
    )

    return {

        "model": model,

        "plot": {
            "area": 10000,
        },

        "gap": gap,

        "penalty": penalty,

        "vastu_initialized": enabled,

        "vastu_preferences": {
            "enabled": enabled,
            "mode": mode,
            "plot_facing": "south",
        },

        "vastu_records": [

            {
                "room_id": "kitchen_1",

                "room_type": "Kitchen",

                "rule_id": "vastu_kitchen_001",

                "penalty": penalty,

                "strict_applied": (
                    mode == "strict"
                ),

                "preferred_directions": ["SE"],
            },

        ],
    }


def mock_evaluation(
    score,
    direction="SE",
):

    return {

        "success": True,

        "summary": {
            "overall_score": score,
        },

        "room_evaluations": [

            {
                "room_id": "kitchen_1",
                "center_direction": direction,
            },

        ],
    }


EVALUATOR_PATH = (
    "utils.vastu_refinement_v1."
    "evaluate_floorplan_vastu"
)


class TestVastuRefinement(unittest.TestCase):

    def test_01_disabled_context(self):

        self.assertFalse(
            is_vastu_enabled({})
        )

    def test_02_enabled_context(self):

        self.assertTrue(
            is_vastu_enabled(
                create_context()
            )
        )

    def test_03_disabled_settings(self):

        self.assertIsNone(
            get_refinement_settings({})
        )

    def test_04_flexible_settings(self):

        settings = get_refinement_settings(
            create_context(mode="flexible")
        )

        self.assertEqual(
            settings["maximum_score_loss"],
            10,
        )

    def test_05_balanced_settings(self):

        settings = get_refinement_settings(
            create_context()
        )

        self.assertEqual(
            settings["maximum_score_loss"],
            3,
        )

    def test_06_strict_settings(self):

        settings = get_refinement_settings(
            create_context(mode="strict")
        )

        self.assertEqual(
            settings["maximum_score_loss"],
            0,
        )

    def test_07_disabled_penalty(self):

        result = get_vastu_penalty_expression({})

        self.assertEqual(
            result["maximum_penalty"], 0
        )

    def test_08_weighted_penalty(self):

        result = get_vastu_penalty_expression(
            create_context()
        )

        self.assertEqual(
            result["maximum_penalty"], 100
        )

        self.assertEqual(
            result["room_count"], 1
        )

    def test_09_disabled_objective_unchanged(self):

        context = create_context(
            enabled=False
        )

        before = str(context["model"].proto)

        result = build_vastu_gap_objective(
            context,
            context["gap"],
        )

        self.assertIs(
            result,
            context["gap"],
        )

        self.assertEqual(
            before,
            str(context["model"].proto),
        )

    def test_10_enabled_objective_valid(self):

        context = create_context()

        model = context["model"]

        model.minimize(
            build_vastu_gap_objective(
                context,
                context["gap"],
            )
        )

        self.assertEqual(
            model.validate(), ""
        )

    def test_11_preferred_penalty_optimized(self):

        context = create_context()

        model = context["model"]

        model.add(
            context["gap"] == 100
        )

        model.minimize(
            build_vastu_gap_objective(
                context,
                context["gap"],
            )
        )

        solver = cp_model.CpSolver()

        status = solver.solve(model)

        self.assertEqual(
            status,
            cp_model.OPTIMAL,
        )

        self.assertEqual(
            solver.value(context["penalty"]),
            0,
        )

    def test_12_disabled_evaluation(self):

        with patch(EVALUATOR_PATH) as evaluator:

            result = evaluate_refinement_geometry(
                {},
                {},
            )

            self.assertIsNone(result)

            evaluator.assert_not_called()

    def test_13_disabled_candidate_accepted(self):

        self.assertTrue(
            accept_compactness_candidate(
                {},
                {},
                {},
            )
        )

    def test_14_balanced_small_loss_accepted(self):

        with patch(
            EVALUATOR_PATH,
            side_effect=[
                mock_evaluation(80),
                mock_evaluation(78),
            ],
        ):

            self.assertTrue(
                accept_compactness_candidate(
                    create_context(),
                    {},
                    {},
                )
            )

    def test_15_balanced_large_loss_rejected(self):

        with patch(
            EVALUATOR_PATH,
            side_effect=[
                mock_evaluation(80),
                mock_evaluation(50),
            ],
        ):

            self.assertFalse(
                accept_compactness_candidate(
                    create_context(),
                    {},
                    {},
                )
            )

    def test_16_flexible_loss_accepted(self):

        with patch(
            EVALUATOR_PATH,
            side_effect=[
                mock_evaluation(80),
                mock_evaluation(72),
            ],
        ):

            self.assertTrue(
                accept_compactness_candidate(
                    create_context(
                        mode="flexible"
                    ),
                    {},
                    {},
                )
            )

    def test_17_strict_direction_pass(self):

        self.assertTrue(
            verify_strict_vastu_geometry(
                create_context(mode="strict"),
                mock_evaluation(90, "SE"),
            )
        )

    def test_18_strict_direction_fail(self):

        self.assertFalse(
            verify_strict_vastu_geometry(
                create_context(mode="strict"),
                mock_evaluation(90, "NW"),
            )
        )

    def test_19_strict_score_loss_rejected(self):

        with patch(
            EVALUATOR_PATH,
            side_effect=[
                mock_evaluation(90),
                mock_evaluation(89),
            ],
        ):

            self.assertFalse(
                accept_compactness_candidate(
                    create_context(mode="strict"),
                    {},
                    {},
                )
            )

    def test_20_disabled_accessibility_selection(self):

        self.assertTrue(
            prefer_accessibility_candidate(
                {},
                {},
                {},
                100,
                90,
            )
        )

        self.assertFalse(
            prefer_accessibility_candidate(
                {},
                {},
                {},
                100,
                110,
            )
        )

    def test_21_balanced_better_score_selected(self):

        with patch(
            EVALUATOR_PATH,
            side_effect=[
                mock_evaluation(60),
                mock_evaluation(80),
            ],
        ):

            self.assertTrue(
                prefer_accessibility_candidate(
                    create_context(),
                    {},
                    {},
                    100,
                    110,
                )
            )

    def test_22_balanced_lower_score_rejected(self):

        with patch(
            EVALUATOR_PATH,
            side_effect=[
                mock_evaluation(80),
                mock_evaluation(60),
            ],
        ):

            self.assertFalse(
                prefer_accessibility_candidate(
                    create_context(),
                    {},
                    {},
                    100,
                    90,
                )
            )

    def test_23_equal_score_quality_tiebreaker(self):

        with patch(
            EVALUATOR_PATH,
            side_effect=[
                mock_evaluation(80),
                mock_evaluation(80),
            ],
        ):

            self.assertTrue(
                prefer_accessibility_candidate(
                    create_context(),
                    {},
                    {},
                    100,
                    90,
                )
            )

    def test_24_refinement_report(self):

        with patch(
            EVALUATOR_PATH,
            side_effect=[
                mock_evaluation(70),
                mock_evaluation(85),
            ],
        ):

            report = build_vastu_refinement_report(
                create_context(),
                {},
                {},
            )

            self.assertEqual(
                report["score_change"], 15
            )

            self.assertFalse(
                report["engineering_verified"]
            )

    def test_25_disabled_report(self):

        self.assertIsNone(
            build_vastu_refinement_report(
                {},
                {},
                {},
            )
        )

    def test_26_gap_tradeoff_optimization(self):

        context = create_context()

        model = context["model"]

        choice = model.new_bool_var("choice")

        # Candidate A:
        # Zero gap, maximum Vastu penalty.
        #
        # Candidate B:
        # Small gap, zero Vastu penalty.

        model.add(
            context["gap"] == 100 * choice
        )

        model.add(
            context["penalty"] == 10 * (1 - choice)
        )

        model.minimize(
            build_vastu_gap_objective(
                context,
                context["gap"],
            )
        )

        solver = cp_model.CpSolver()

        status = solver.solve(model)

        self.assertEqual(
            status,
            cp_model.OPTIMAL,
        )

        self.assertEqual(
            solver.value(choice), 1
        )


if __name__ == "__main__":

    print("=" * 65)

    print(
        "HOUSEPLAN AI - VASTU REFINEMENT"
    )

    print("=" * 65)

    unittest.main(verbosity=2)
