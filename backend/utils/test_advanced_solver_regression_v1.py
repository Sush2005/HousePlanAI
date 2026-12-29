
"""
Advanced Spatial Solver Regression Runner
Stage 4 - Milestone 7
"""

import json
import re
import subprocess
import sys
import time

from pathlib import Path


BACKEND_DIRECTORY = Path(__file__).resolve().parents[1]


TEST_MODULES = [
    # Specification and input preparation
    "test_diverse_specs_v2",
    "test_solver_input_preparation_v1",
    "test_diverse_solver_inputs_v1",

    # Previous constraint regression
    "test_connectivity_regression_v1",

    # Advanced spatial preparation
    "test_advanced_spatial_foundations_v1",
    "test_advanced_relationship_validation_v1",
    "test_advanced_relationship_preparation_v1",
    "test_diverse_advanced_preparation_v1",

    # Distance geometry
    "test_rectangle_distance_geometry_v1",
    "test_cp_sat_distance_variables_v1",
    "test_distance_cross_verification_v1",

    # Near constraints
    "test_individual_near_constraints_v1",
    "test_batch_near_constraints_v1",
    "test_near_verification_v1",
    "test_diverse_near_constraints_v1",

    # Advanced relationships
    "test_far_from_constraints_v1",
    "test_between_constraints_v1",
    "test_sequence_constraints_v1",

    # Unified solver integration
    "test_advanced_solver_integration_v1",
]


def main():

    started = time.perf_counter()

    results = []

    print("\n===== ADVANCED SOLVER REGRESSION =====")

    print("Total modules:", len(TEST_MODULES))

    # Check whether all required test files exist.

    missing_modules = [
        module
        for module in TEST_MODULES
        if not (
            BACKEND_DIRECTORY
            / "utils"
            / f"{module}.py"
        ).exists()
    ]

    if missing_modules:

        print("\nMissing test modules:")

        for module in missing_modules:
            print(f" - {module}.py")

        print(
            "\nPlease check the filenames before "
            "running the regression."
        )

        sys.exit(1)

    print("All required test files found.")

    # Execute each regression module.

    for index, module in enumerate(TEST_MODULES, 1):

        print(
            f"\n[{index}/{len(TEST_MODULES)}] "
            f"Running {module}...",
            flush=True,
        )

        module_started = time.perf_counter()

        try:

            process = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    f"utils.{module}",
                ],
                cwd=BACKEND_DIRECTORY,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=900,
            )

            matches = re.findall(
                r"Tests passed:\s*(\d+)",
                process.stdout,
            )

            result = {
                "module": module,
                "success": process.returncode == 0,
                "return_code": process.returncode,
                "reported_assertions": (
                    int(matches[-1])
                    if matches else None
                ),
                "duration_seconds": round(
                    time.perf_counter()
                    - module_started,
                    3,
                ),
            }

            if process.returncode != 0:

                result["stdout"] = process.stdout
                result["stderr"] = process.stderr

                print(process.stdout)
                print(process.stderr)

        except subprocess.TimeoutExpired:

            result = {
                "module": module,
                "success": False,
                "status": "TIMEOUT",
                "duration_seconds": round(
                    time.perf_counter()
                    - module_started,
                    3,
                ),
            }

        results.append(result)

        status = (
            "PASS"
            if result["success"]
            else "FAIL"
        )

        print(
            f"{module}: {status} "
            f"({result['duration_seconds']} seconds)",
            flush=True,
        )

    # Prepare consolidated regression report.

    successful = sum(
        result["success"]
        for result in results
    )

    failed = [
        result["module"]
        for result in results
        if not result["success"]
    ]

    report = {
        "version": "1.0",
        "success": not failed,
        "total_modules": len(TEST_MODULES),
        "passed_modules": successful,
        "failed_modules": len(failed),
        "failed_module_names": failed,
        "missing_modules": missing_modules,
        "duration_seconds": round(
            time.perf_counter() - started,
            3,
        ),
        "results": results,
    }

    # Save the regression report.

    output_directory = (
        BACKEND_DIRECTORY / "generated"
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path = (
        output_directory
        / "advanced_solver_regression_report_v1.json"
    )

    report_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8",
    )

    # Print final summary.

    print("\n===== REGRESSION SUMMARY =====")

    print(
        f"Modules passed: "
        f"{successful}/{len(TEST_MODULES)}"
    )

    print("Failed modules:", failed)

    print("Missing modules:", missing_modules)

    print(
        "Total duration:",
        report["duration_seconds"],
        "seconds",
    )

    print("Report saved:", report_path)

    if failed:

        print("\nRegression testing failed.")

        sys.exit(1)

    print(
        "\nAll advanced solver regression modules passed!"
    )


if __name__ == "__main__":

    main()
