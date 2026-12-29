
"""
HousePlan AI - Vastu Visualization Bundle Test
"""

import json
import hashlib
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from utils.vastu_visualizer_v1 import (
    generate_vastu_visualization_bundle,
)


BACKEND = Path(__file__).resolve().parents[1]

FLOORPLAN = (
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


def main():

    print("=" * 65)
    print("HOUSEPLAN AI - VASTU VISUALIZATION BUNDLE")
    print("=" * 65)

    original_hash = file_hash(FLOORPLAN)

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    output_directory = (
        FLOORPLAN.parent
        / f"vastu_visualization_{timestamp}"
    )

    print("Output directory:", output_directory)

    result = generate_vastu_visualization_bundle(
        floorplan=FLOORPLAN,
        output_directory=output_directory,
        plot_facing="south",
    )

    assert result["success"]

    print("Visualization bundle: PASS")

    for name, file_path in result["files"].items():

        path = Path(file_path)

        assert path.is_file()
        assert path.stat().st_size > 0

        print(f"{name}: PASS")

    clean_report = json.loads(
        Path(result["files"]["json"]).read_text(
            encoding="utf-8"
        )
    )

    grid_report = json.loads(
        Path(result["files"]["grid_json"]).read_text(
            encoding="utf-8"
        )
    )

    assert clean_report["visualization"][
        "building_zones_displayed"
    ] is False

    print("Clean visualization metadata: PASS")

    assert grid_report["visualization"][
        "building_zones_displayed"
    ] is True

    print("Grid visualization metadata: PASS")

    assert clean_report["summary"] == (
        grid_report["summary"]
    )

    print("Score consistency: PASS")

    assert clean_report["room_evaluations"] == (
        grid_report["room_evaluations"]
    )

    print("Room evaluation consistency: PASS")

    assert file_hash(
        Path(result["files"]["png"])
    ) != file_hash(
        Path(result["files"]["grid_png"])
    )

    print("Distinct visualization images: PASS")

    assert original_hash == file_hash(FLOORPLAN)

    print("Original geometry preserved: PASS")

    assert result["default_view"] == "clean"

    print("Default clean view: PASS")

    print("\nOverall score:", result["overall_score"])

    print("\nGenerated files:")

    for name, path in result["files"].items():

        print(f"{name}: {path}")

    print("\n" + "=" * 65)
    print("ALL VISUALIZATION BUNDLE CHECKS PASSED")
    print("=" * 65)


if __name__ == "__main__":

    main()
