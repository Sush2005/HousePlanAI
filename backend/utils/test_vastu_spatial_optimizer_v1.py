
import unittest

from copy import deepcopy

from ortools.sat.python import cp_model

from utils.vastu_spatial_optimizer_v1 import (
    prepare_vastu_specification,
    get_direction_penalty,
    add_vastu_optimization,
    create_room_direction_indicators,
    VASTU_MODE_WEIGHTS,
)

from utils.vastu_direction_mapper_v1 import (
    get_direction_matrix,
)

from utils.vastu_knowledge_base_v1 import (
    load_vastu_knowledge_base,
    get_vastu_rule_by_room,
)

from utils.spatial_optimization_v1 import (
    initialize_optimization_context,
    apply_optimization_objective,
)


def create_test_context(
    facing="south",
    room_type="Kitchen",
    outdoor=False,
    fixed_center=None,
):

    model = cp_model.CpModel()

    cx = model.new_int_var(
        0, 1200, "center_x2"
    )

    cy = model.new_int_var(
        0, 1200, "center_y2"
    )

    if outdoor:
        model.add(cx >= 0)
        model.add(cy >= 0)
    else:
        model.add(cx >= 200)
        model.add(cx <= 800)
        model.add(cy >= 200)
        model.add(cy <= 800)

    if fixed_center is not None:

        model.add(cx == fixed_center[0])

        model.add(cy == fixed_center[1])

    context = {

        "model": model,

        "plot": {
            "width": 600,
            "length": 600,
            "facing": facing,
        },

        "building_variables": {
            "x": 100,
            "y": 100,
            "width": 300,
            "length": 300,
        },

        "room_ids": ["room_1"],

        "room_lookup": {
            "room_1": {
                "type": room_type,
                "is_outdoor_space": outdoor,
            }
        },

        "room_variables": {
            "room_1": {
                "center_x2": cx,
                "center_y2": cy,
            }
        },

    }

    initialize_optimization_context(context)

    return context


def preferences(
    mode="balanced",
    facing="south",
):

    return {
        "enabled": True,
        "plot_facing": facing,
        "mode": mode,
    }


def solve_context(context):

    apply_optimization_objective(context)

    solver = cp_model.CpSolver()

    solver.parameters.max_time_in_seconds = 5

    status = solver.solve(context["model"])

    return solver, status


def get_selected_direction(context, solver):

    record = context["vastu_records"][0]

    for direction, indicator in (
        record["indicators"].items()
    ):

        if solver.value(indicator):
            return direction

    raise AssertionError(
        "No direction selected."
    )


class TestVastuSpatialOptimizer(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.kb = load_vastu_knowledge_base()

        cls.kitchen_rule = get_vastu_rule_by_room(
            cls.kb,
            "Kitchen",
        )

    def test_01_disabled_specification(self):

        spec = {"plot": {"facing": None}}

        result, prefs = prepare_vastu_specification(
            spec
        )

        self.assertIs(result, spec)
        self.assertFalse(prefs["enabled"])

    def test_02_enabled_specification(self):

        spec = {"plot": {"facing": None}}

        result, _ = prepare_vastu_specification(
            spec,
            preferences(),
        )

        self.assertEqual(
            result["plot"]["facing"],
            "south",
        )

    def test_03_original_spec_unchanged(self):

        spec = {"plot": {"facing": None}}

        original = deepcopy(spec)

        prepare_vastu_specification(
            spec,
            preferences(),
        )

        self.assertEqual(spec, original)

    def test_04_conflicting_facing(self):

        with self.assertRaises(ValueError):

            prepare_vastu_specification(
                {"plot": {"facing": "north"}},
                preferences(),
            )

    def test_05_missing_facing(self):

        with self.assertRaises(ValueError):

            prepare_vastu_specification(
                {"plot": {}},
                {"enabled": True},
            )

    def test_06_preferred_penalty(self):

        self.assertEqual(
            get_direction_penalty(
                "SE", self.kitchen_rule
            ),
            0,
        )

    def test_07_alternative_penalty(self):

        self.assertEqual(
            get_direction_penalty(
                "NW", self.kitchen_rule
            ),
            3,
        )

    def test_08_neutral_penalty(self):

        self.assertEqual(
            get_direction_penalty(
                "C", self.kitchen_rule
            ),
            6,
        )

    def test_09_discouraged_penalty(self):

        self.assertEqual(
            get_direction_penalty(
                "NE", self.kitchen_rule
            ),
            10,
        )

    def test_10_disabled_model_unchanged(self):

        context = create_test_context()

        model = context["model"]

        before = str(model.proto)

        keys_before = set(context.keys())

        add_vastu_optimization(
            context,
            {"enabled": False},
        )

        self.assertEqual(
            str(model.proto),
            before,
        )

        self.assertEqual(
            set(context.keys()),
            keys_before,
        )

        self.assertEqual(
            len(context["optimization_penalties"]),
            0,
        )

    def test_11_balanced_weight(self):

        context = create_test_context()

        add_vastu_optimization(
            context,
            preferences("balanced"),
        )

        self.assertEqual(
            context["optimization_weights"][
                "vastu_direction"
            ],
            VASTU_MODE_WEIGHTS["balanced"],
        )

    def test_12_flexible_weight(self):

        context = create_test_context()

        add_vastu_optimization(
            context,
            preferences("flexible"),
        )

        self.assertEqual(
            context["optimization_weights"][
                "vastu_direction"
            ],
            3,
        )

    def test_13_preferred_kitchen_solution(self):

        context = create_test_context()

        add_vastu_optimization(
            context,
            preferences(),
        )

        solver, status = solve_context(context)

        self.assertIn(
            status,
            [cp_model.FEASIBLE, cp_model.OPTIMAL],
        )

        self.assertEqual(
            get_selected_direction(context, solver),
            "SE",
        )

    def test_14_all_four_orientations(self):

        for facing in (
            "north", "south", "east", "west"
        ):

            with self.subTest(facing=facing):

                context = create_test_context(
                    facing=facing
                )

                add_vastu_optimization(
                    context,
                    preferences(facing=facing),
                )

                solver, status = solve_context(
                    context
                )

                self.assertIn(
                    status,
                    [
                        cp_model.FEASIBLE,
                        cp_model.OPTIMAL,
                    ],
                )

                self.assertEqual(
                    get_selected_direction(
                        context, solver
                    ),
                    "SE",
                )

    def test_15_strict_preferred(self):

        context = create_test_context()

        add_vastu_optimization(
            context,
            preferences("strict"),
        )

        solver, status = solve_context(context)

        self.assertIn(
            status,
            [cp_model.FEASIBLE, cp_model.OPTIMAL],
        )

        self.assertEqual(
            get_selected_direction(context, solver),
            "SE",
        )

    def test_16_strict_conflict(self):

        # Fixed centre in NE of the building.

        context = create_test_context(
            fixed_center=(700, 300)
        )

        add_vastu_optimization(
            context,
            preferences("strict"),
        )

        _, status = solve_context(context)

        self.assertEqual(
            status,
            cp_model.INFEASIBLE,
        )

    def test_17_flexible_conflict_allowed(self):

        context = create_test_context(
            fixed_center=(700, 300)
        )

        add_vastu_optimization(
            context,
            preferences("flexible"),
        )

        solver, status = solve_context(context)

        self.assertIn(
            status,
            [cp_model.FEASIBLE, cp_model.OPTIMAL],
        )

        self.assertEqual(
            get_selected_direction(context, solver),
            "NE",
        )

    def test_18_indoor_reference(self):

        context = create_test_context(
            fixed_center=(700, 700)
        )

        add_vastu_optimization(
            context,
            preferences(),
        )

        solver, status = solve_context(context)

        self.assertIn(
            status,
            [cp_model.FEASIBLE, cp_model.OPTIMAL],
        )

        self.assertEqual(
            get_selected_direction(context, solver),
            "SE",
        )

    def test_19_outdoor_reference(self):

        context = create_test_context(
            room_type="Garden",
            outdoor=True,
            fixed_center=(700, 700),
        )

        add_vastu_optimization(
            context,
            preferences(),
        )

        solver, status = solve_context(context)

        self.assertIn(
            status,
            [cp_model.FEASIBLE, cp_model.OPTIMAL],
        )

        self.assertEqual(
            get_selected_direction(context, solver),
            "C",
        )

    def test_20_duplicate_initialization(self):

        context = create_test_context()

        add_vastu_optimization(
            context,
            preferences(),
        )

        with self.assertRaises(ValueError):

            add_vastu_optimization(
                context,
                preferences(),
            )

    def test_21_all_grid_positions(self):

        for facing in (
            "north", "south", "east", "west"
        ):

            matrix = get_direction_matrix(facing)

            for row in range(3):

                for column in range(3):

                    cx = 300 + column * 200

                    cy = 300 + row * 200

                    context = create_test_context(
                        facing=facing,
                        fixed_center=(cx, cy),
                    )

                    indicators = (
                        create_room_direction_indicators(
                            context,
                            "room_1",
                            facing,
                        )
                    )

                    solver = cp_model.CpSolver()

                    status = solver.solve(
                        context["model"]
                    )

                    self.assertIn(
                        status,
                        [
                            cp_model.FEASIBLE,
                            cp_model.OPTIMAL,
                        ],
                    )

                    self.assertEqual(
                        solver.value(
                            indicators[
                                matrix[row][column]
                            ]
                        ),
                        1,
                    )

    def test_22_boundary_classification(self):

        context = create_test_context(
            fixed_center=(400, 400)
        )

        add_vastu_optimization(
            context,
            preferences(),
        )

        solver, status = solve_context(context)

        self.assertIn(
            status,
            [cp_model.FEASIBLE, cp_model.OPTIMAL],
        )

        self.assertEqual(
            get_selected_direction(context, solver),
            "C",
        )

    def test_23_bathroom_remains_soft(self):

        context = create_test_context(
            room_type="Bathroom",
            fixed_center=(500, 500),
        )

        add_vastu_optimization(
            context,
            preferences("strict"),
        )

        self.assertFalse(
            context["vastu_records"][0][
                "strict_applied"
            ]
        )

        _, status = solve_context(context)

        self.assertIn(
            status,
            [cp_model.FEASIBLE, cp_model.OPTIMAL],
        )

    def test_24_facing_mismatch(self):

        context = create_test_context(
            facing="north"
        )

        with self.assertRaises(ValueError):

            add_vastu_optimization(
                context,
                preferences(facing="south"),
            )


if __name__ == "__main__":

    print("=" * 65)
    print("HOUSEPLAN AI - VASTU SPATIAL OPTIMIZER")
    print("=" * 65)

    unittest.main(verbosity=2)
