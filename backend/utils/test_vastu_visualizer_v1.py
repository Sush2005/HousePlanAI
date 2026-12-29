
"""
HousePlan AI - Vastu Visualization Test
"""

import argparse
import hashlib
import json
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from utils.vastu_visualizer_v1 import (
    inches_to_feet,
    rectangle_to_feet,
    get_compatibility_color,
    generate_vastu_visualization,
    COMPATIBILITY_COLORS,
)


BACKEND = Path(
    __file__
).resolve().parents[1]


DEFAULT_FLOORPLAN = (
    BACKEND
    / "generated"
    / "diverse_prompt_tests_v2"
    / "test_20261202_201435_276227"
    / "architectural_floorplan.json"
)


def file_hash(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


class TestVastuVisualizer(unittest.TestCase):

    def test_01_unit_conversion(self):

        self.assertEqual(
            inches_to_feet(120),
            10,
        )

    def test_02_rectangle_conversion(self):

        result = rectangle_to_feet({
            "x": 12,
            "y": 24,
            "width": 120,
            "length": 144,
        })

        self.assertEqual(
            result,
            {
                "x": 1,
                "y": 2,
                "width": 10,
                "length": 12,
            },
        )

    def test_03_excellent_color(self):

        self.assertEqual(
            get_compatibility_color(95),
            COMPATIBILITY_COLORS[
                "excellent_match"
            ],
        )

    def test_04_good_color(self):

        self.assertEqual(
            get_compatibility_color(80),
            COMPATIBILITY_COLORS[
                "good_match"
            ],
        )

    def test_05_partial_color(self):

        self.assertEqual(
            get_compatibility_color(60),
            COMPATIBILITY_COLORS[
                "partial_match"
            ],
        )

    def test_06_low_color(self):

        self.assertEqual(
            get_compatibility_color(30),
            COMPATIBILITY_COLORS[
                "low_match"
            ],
        )

    def test_07_not_evaluated_color(self):

        self.assertEqual(
            get_compatibility_color(None),
            COMPATIBILITY_COLORS[
                "not_evaluated"
            ],
        )

    def test_08_threshold_90(self):

        self.assertEqual(
            get_compatibility_color(90),
            COMPATIBILITY_COLORS[
                "excellent_match"
            ],
        )

    def test_09_threshold_75(self):

        self.assertEqual(
            get_compatibility_color(75),
            COMPATIBILITY_COLORS[
                "good_match"
            ],
        )

    def test_10_threshold_50(self):

        self.assertEqual(
            get_compatibility_color(50),
            COMPATIBILITY_COLORS[
                "partial_match"
            ],
        )


def run_integration_test(
    floorplan_path,
    facing,
):

    floorplan_path = Path(
        floorplan_path
    ).resolve()

    if not floorplan_path.is_file():

        raise FileNotFoundError(
            floorplan_path
        )

    print("\n" + "=" * 65)

    print("VASTU VISUALIZATION INTEGRATION")

    print("=" * 65)

    print(
        "Floorplan:",
        floorplan_path,
    )

    before_hash = file_hash(
        floorplan_path
    )

    original_png = (
        floorplan_path.parent
        / "architectural_floorplan.png"
    )

    original_png_hash = (
        file_hash(original_png)
        if original_png.exists()
        else None
    )

    output_directory = (
        floorplan_path.parent
        / "vastu_visualization"
    )

    result = generate_vastu_visualization(
        floorplan=floorplan_path,
        output_directory=output_directory,
        plot_facing=facing,
    )

    assert result["success"]

    print("\nVisualization: PASS")

    print(
        "Overall Vastu score:",
        result["overall_score"],
    )

    print(
        "Plot facing:",
        result["plot_facing"],
    )

    print("\nGenerated files:")

    for file_type, file_path in (
        result["files"].items()
    ):

        path = Path(file_path)

        assert path.is_file()

        assert path.stat().st_size > 0

        print(
            f"{file_type.upper()}:",
            path,
        )

    # Verify actual export formats.

    png_path = Path(
        result["files"]["png"]
    )

    assert png_path.read_bytes().startswith(
        b"\x89PNG\r\n\x1a\n"
    )

    svg_path = Path(
        result["files"]["svg"]
    )

    assert "<svg" in svg_path.read_text(
        encoding="utf-8"
    )

    report_path = Path(
        result["files"]["json"]
    )

    report = json.loads(
        report_path.read_text(
            encoding="utf-8"
        )
    )

    assert report["success"]

    assert report["summary"][
        "overall_score"
    ] == result["overall_score"]

    print("\nPNG format: PASS")

    print("SVG format: PASS")

    print("JSON report: PASS")

    # Verify original files are untouched.

    assert before_hash == file_hash(
        floorplan_path
    )

    print(
        "Original floorplan JSON preserved: PASS"
    )

    if original_png_hash is not None:

        assert original_png_hash == file_hash(
            original_png
        )

        print(
            "Original floorplan PNG preserved: PASS"
        )

    # Verify output room coverage.

    geometry = json.loads(
        floorplan_path.read_text(
            encoding="utf-8-sig"
        )
    )["geometry"]

    original_ids = {

        room["room_id"]

        for room in geometry["rooms"]
    }

    evaluated_ids = {

        room["room_id"]

        for room in report[
            "room_evaluations"
        ]
    }

    assert original_ids == evaluated_ids

    print("Room preservation: PASS")

    print(
        "Evaluated rooms:",
        len(evaluated_ids),
    )

    # Verify orientation handling.

    expected_bottom = {
        "north": "N",
        "east": "E",
        "south": "S",
        "west": "W",
    }

    assert report["compass"]["bottom"] == (
        expected_bottom[
            result["plot_facing"]
        ]
    )

    print("Compass orientation: PASS")

    assert report[
        "scientifically_validated"
    ] is False

    assert report[
        "engineering_verified"
    ] is False

    print("Advisory flags: PASS")

    print("\n" + "=" * 65)

    print(
        "ALL VISUALIZATION CHECKS PASSED"
    )

    print("=" * 65)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--floorplan",
        default=str(DEFAULT_FLOORPLAN),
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

    print("=" * 65)

    print(
        "HOUSEPLAN AI - VASTU VISUALIZER"
    )

    print("=" * 65)

    suite = (
        unittest.defaultTestLoader
        .loadTestsFromTestCase(
            TestVastuVisualizer
        )
    )

    result = unittest.TextTestRunner(
        verbosity=2
    ).run(suite)

    if not result.wasSuccessful():

        raise SystemExit(1)

    run_integration_test(
        args.floorplan,
        args.facing,
    )


if __name__ == "__main__":

    main()
