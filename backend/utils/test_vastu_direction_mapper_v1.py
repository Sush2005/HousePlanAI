
import unittest

from utils.vastu_direction_mapper_v1 import (
    normalize_plot_facing,
    validate_rectangle,
    get_direction_matrix,
    get_compass_orientation,
    calculate_rectangle_center,
    rectangle_is_inside,
    normalize_point,
    get_grid_index,
    classify_normalized_point,
    classify_point,
    build_direction_zones,
    calculate_intersection_area,
    calculate_direction_coverage,
    map_room_direction,
    map_all_room_directions,
)


class TestVastuDirectionMapper(
    unittest.TestCase
):

    def setUp(self):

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

        self.kitchen = {

            "room_id": "kitchen_1",

            "room_type": "Kitchen",

            "is_outdoor_space": False,

            "geometry_inches": {

                "x": 310,
                "y": 310,
                "width": 80,
                "length": 80,

            },

        }

        self.garden = {

            "room_id": "garden_1",

            "room_type": "Garden",

            "is_outdoor_space": True,

            "geometry_inches": {

                "x": 450,
                "y": 20,
                "width": 100,
                "length": 100,

            },

        }

    # -----------------------------------------------------
    # Orientation validation
    # -----------------------------------------------------

    def test_01_normalize_facing(self):

        self.assertEqual(
            normalize_plot_facing(" EAST "),
            "east",
        )

    def test_02_invalid_facing(self):

        with self.assertRaises(ValueError):

            normalize_plot_facing("random")

    def test_03_missing_facing(self):

        with self.assertRaises(ValueError):

            normalize_plot_facing(None)

    def test_04_south_matrix(self):

        self.assertEqual(

            get_direction_matrix("south"),

            [
                ["NW", "N", "NE"],
                ["W", "C", "E"],
                ["SW", "S", "SE"],
            ],

        )

    def test_05_east_matrix(self):

        self.assertEqual(

            get_direction_matrix("east"),

            [
                ["SW", "W", "NW"],
                ["S", "C", "N"],
                ["SE", "E", "NE"],
            ],

        )

    def test_06_north_matrix(self):

        self.assertEqual(

            get_direction_matrix("north"),

            [
                ["SE", "S", "SW"],
                ["E", "C", "W"],
                ["NE", "N", "NW"],
            ],

        )

    def test_07_west_matrix(self):

        self.assertEqual(

            get_direction_matrix("west"),

            [
                ["NE", "E", "SE"],
                ["N", "C", "S"],
                ["NW", "W", "SW"],
            ],

        )

    def test_08_compass_orientation(self):

        expected = {

            "north": "N",

            "east": "E",

            "south": "S",

            "west": "W",

        }

        for facing, direction in expected.items():

            with self.subTest(facing=facing):

                compass = get_compass_orientation(
                    facing
                )

                self.assertEqual(
                    compass["bottom"],
                    direction,
                )

    # -----------------------------------------------------
    # Geometry validation
    # -----------------------------------------------------

    def test_09_rectangle_center(self):

        center = calculate_rectangle_center(
            self.building
        )

        self.assertEqual(
            center,
            {"x": 250, "y": 250},
        )

    def test_10_invalid_dimensions(self):

        with self.assertRaises(ValueError):

            validate_rectangle({

                "x": 0,
                "y": 0,
                "width": 0,
                "length": 100,

            })

    def test_11_missing_geometry_field(self):

        with self.assertRaises(ValueError):

            validate_rectangle({

                "x": 0,
                "y": 0,
                "width": 100,

            })

    def test_12_rectangle_containment(self):

        self.assertTrue(

            rectangle_is_inside(
                self.building,
                self.plot,
            )

        )

    def test_13_outside_rectangle(self):

        self.assertFalse(

            rectangle_is_inside(
                self.garden["geometry_inches"],
                self.building,
            )

        )

    def test_14_normalized_point(self):

        result = normalize_point(
            250,
            250,
            self.building,
        )

        self.assertEqual(
            result,
            {"u": 0.5, "v": 0.5},
        )

    def test_15_outside_point(self):

        with self.assertRaises(ValueError):

            normalize_point(
                500,
                500,
                self.building,
            )

    # -----------------------------------------------------
    # Grid classification
    # -----------------------------------------------------

    def test_16_grid_indices(self):

        for value, expected in [

            (0.0, 0),
            (0.2, 0),
            (1 / 3, 1),
            (0.5, 1),
            (2 / 3, 2),
            (0.9, 2),
            (1.0, 2),

        ]:

            with self.subTest(value=value):

                self.assertEqual(
                    get_grid_index(value),
                    expected,
                )

    def test_17_invalid_grid_index(self):

        with self.assertRaises(ValueError):

            get_grid_index(1.5)

    def test_18_center_all_orientations(self):

        for facing in [

            "north",
            "east",
            "south",
            "west",

        ]:

            result = classify_normalized_point(
                0.5,
                0.5,
                facing,
            )

            self.assertEqual(
                result["direction"],
                "C",
            )

    def test_19_all_36_zone_positions(self):

        expected_matrices = {

            "south": [
                ["NW", "N", "NE"],
                ["W", "C", "E"],
                ["SW", "S", "SE"],
            ],

            "east": [
                ["SW", "W", "NW"],
                ["S", "C", "N"],
                ["SE", "E", "NE"],
            ],

            "north": [
                ["SE", "S", "SW"],
                ["E", "C", "W"],
                ["NE", "N", "NW"],
            ],

            "west": [
                ["NE", "E", "SE"],
                ["N", "C", "S"],
                ["NW", "W", "SW"],
            ],

        }

        coordinates = [
            1 / 6,
            0.5,
            5 / 6,
        ]

        for facing, matrix in (
            expected_matrices.items()
        ):

            for row, v in enumerate(coordinates):

                for column, u in enumerate(coordinates):

                    with self.subTest(
                        facing=facing,
                        row=row,
                        column=column,
                    ):

                        result = (
                            classify_normalized_point(
                                u,
                                v,
                                facing,
                            )
                        )

                        self.assertEqual(

                            result["direction"],

                            matrix[row][column],

                        )

    def test_20_absolute_point(self):

        result = classify_point(

            350,

            350,

            self.building,

            "south",

        )

        self.assertEqual(
            result["direction"],
            "SE",
        )

    # -----------------------------------------------------
    # Directional zone geometry
    # -----------------------------------------------------

    def test_21_nine_zones(self):

        zones = build_direction_zones(
            self.building,
            "south",
        )

        self.assertEqual(
            len(zones),
            9,
        )

    def test_22_zone_area_conservation(self):

        zones = build_direction_zones(
            self.building,
            "east",
        )

        total_area = sum(

            zone["width"] * zone["length"]

            for zone in zones

        )

        self.assertAlmostEqual(
            total_area,
            90000,
        )

    def test_23_intersection_area(self):

        a = {

            "x": 0,
            "y": 0,
            "width": 100,
            "length": 100,

        }

        b = {

            "x": 50,
            "y": 50,
            "width": 100,
            "length": 100,

        }

        self.assertEqual(

            calculate_intersection_area(a, b),

            2500,

        )

    def test_24_single_zone_coverage(self):

        coverage = calculate_direction_coverage(

            self.kitchen["geometry_inches"],

            self.building,

            "south",

        )

        self.assertAlmostEqual(
            coverage["SE"],
            100,
        )

    def test_25_multiple_zone_coverage(self):

        rectangle = {

            "x": 310,
            "y": 260,
            "width": 80,
            "length": 100,

        }

        coverage = calculate_direction_coverage(

            rectangle,

            self.building,

            "south",

        )

        self.assertAlmostEqual(
            coverage["E"],
            40,
        )

        self.assertAlmostEqual(
            coverage["SE"],
            60,
        )

    def test_26_coverage_total(self):

        coverage = calculate_direction_coverage(

            self.building,

            self.building,

            "north",

        )

        self.assertAlmostEqual(

            sum(coverage.values()),

            100,

            places=4,

        )

    # -----------------------------------------------------
    # Room mapping
    # -----------------------------------------------------

    def test_27_kitchen_direction(self):

        result = map_room_direction(

            self.kitchen,

            self.building,

            "south",

        )

        self.assertEqual(
            result["center_direction"],
            "SE",
        )

        self.assertEqual(
            result["dominant_direction"],
            "SE",
        )

    def test_28_orientation_changes_direction(self):

        expected = {

            "south": "SE",

            "east": "NE",

            "north": "NW",

            "west": "SW",

        }

        for facing, direction in expected.items():

            with self.subTest(facing=facing):

                result = map_room_direction(

                    self.kitchen,

                    self.building,

                    facing,

                )

                self.assertEqual(

                    result["center_direction"],

                    direction,

                )

    def test_29_indoor_outdoor_reference(self):

        result = map_all_room_directions(

            [
                self.kitchen,
                self.garden,
            ],

            self.plot,

            self.building,

            "south",

        )

        self.assertEqual(
            result["room_count"],
            2,
        )

        kitchen, garden = result["rooms"]

        self.assertEqual(

            kitchen["reference_type"],

            "building_footprint",

        )

        self.assertEqual(

            garden["reference_type"],

            "plot_boundary",

        )

        self.assertEqual(

            garden["center_direction"],

            "NE",

        )

    def test_30_invalid_room_containment(self):

        with self.assertRaises(ValueError):

            map_room_direction(

                self.garden,

                self.building,

                "south",

            )

    def test_31_duplicate_room_ids(self):

        with self.assertRaises(ValueError):

            map_all_room_directions(

                [
                    self.kitchen,
                    self.kitchen,
                ],

                self.plot,

                self.building,

                "south",

            )

    def test_32_invalid_building_containment(self):

        with self.assertRaises(ValueError):

            map_all_room_directions(

                [],

                self.building,

                self.plot,

                "south",

            )

    def test_33_missing_room_geometry(self):

        with self.assertRaises(ValueError):

            map_room_direction(

                {
                    "room_id": "room_1",
                    "room_type": "Kitchen",
                },

                self.building,

                "south",

            )

    def test_34_non_finite_coordinate(self):

        with self.assertRaises(ValueError):

            normalize_point(

                float("nan"),

                250,

                self.building,

            )

    def test_35_dominant_zone_tie(self):

        room = {

            "room_id": "room_1",

            "room_type": "Kitchen",

            "geometry_inches": {

                "x": 310,
                "y": 250,
                "width": 80,
                "length": 100,

            },

        }

        result = map_room_direction(

            room,

            self.building,

            "south",

        )

        self.assertEqual(

            set(result["dominant_directions"]),

            {"E", "SE"},

        )

        self.assertEqual(

            result["dominant_direction"],

            result["center_direction"],

        )


if __name__ == "__main__":

    print("\n" + "=" * 65)

    print(
        "HOUSEPLAN AI - VASTU DIRECTION MAPPER"
    )

    print("=" * 65)

    for facing in [

        "north",
        "east",
        "south",
        "west",

    ]:

        print(
            f"\n{facing.upper()}-FACING PLOT"
        )

        matrix = get_direction_matrix(
            facing
        )

        for row in matrix:

            print(
                " | ".join(
                    f"{direction:^4}"
                    for direction in row
                )
            )

        print(
            "Compass:",
            get_compass_orientation(facing),
        )

    print("\nRUNNING DIRECTION MAPPING TESTS\n")

    unittest.main(
        verbosity=2,
    )
