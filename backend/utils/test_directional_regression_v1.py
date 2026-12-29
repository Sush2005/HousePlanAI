
"""
Directional Regression Test Runner
==================================

Stage 4 - Milestone 5 - Step 5.8.6

Runs fundamental and directional regression
tests and generates a structured JSON report.
"""

import json
import re
import subprocess
import sys
import time

from pathlib import Path
from datetime import datetime, timezone


# ============================================================
# 1. CONFIGURATION
# ============================================================

REGRESSION_VERSION = "1.0"

BACKEND_DIRECTORY = (
    Path(__file__).resolve().parents[1]
)

GENERATED_DIRECTORY = (
    BACKEND_DIRECTORY / "generated"
)

REPORT_PATH = (
    GENERATED_DIRECTORY
    / "directional_regression_report_v1.json"
)

MODULE_TIMEOUT_SECONDS = 300

FUNDAMENTAL_TIMEOUT_SECONDS = 1200


# ============================================================
# 2. REGRESSION TEST GROUPS
# ============================================================

TEST_GROUPS = {
    "Fundamental geometry regression": [
        "utils.test_fundamental_regression_v1",
    ],

    "Directional foundations": [
        "utils.test_directional_preparation_v1",
    ],

    "Horizontal and vertical constraints": [
        "utils.test_horizontal_constraints_v1",
        "utils.test_vertical_constraints_v1",
    ],

    "Regional and geographic constraints": [
        "utils.test_regional_constraints_v1",
        "utils.test_geographic_constraints_v1",
    ],

    "Central constraints": [
        "utils.test_central_constraints_v1",
    ],

    "Independent directional verification": [
        "utils.test_directional_geometry_evaluation_v1",
        "utils.test_directional_verification_report_v1",
        "utils.test_solved_directional_verification_v1",
        "utils.test_diverse_directional_verification_v1",
    ],

    "Location specification consistency": [
        "utils.test_location_consistency_v2",
    ],

    "Directional model integration": [
        "utils.test_directional_coverage_v1",
        "utils.test_directional_model_builder_v1",
        "utils.test_directional_solver_execution_v1",
        "utils.test_safe_directional_solver_v1",
    ],
    "Diverse and contradictory relationship testing": [
    "utils.test_multiple_directional_requirements_v1",
    "utils.test_central_reference_frames_v1",
    "utils.test_inclusive_regional_boundaries_v1",
    "utils.test_complex_geographic_requirements_v1",
    "utils.test_specification_contradictions_v1",
    "utils.test_solver_level_contradictions_v1",
],
}


# ============================================================
# 3. OUTPUT PROCESSING
# ============================================================

def extract_passed_test_count(output):

    # Recognize different test summary formats.

    patterns = [
        r"Tests passed:\s*(\d+)",
        r"Total tests passed:\s*(\d+)",
        r"Passed tests:\s*(\d+)",
        r"Total passed:\s*(\d+)",
        r"All\s+(\d+)\s+tests passed",
        r"Passed:\s*(\d+)\s*/\s*\d+",
    ]

    for pattern in patterns:

        matches = re.findall(
            pattern,
            output,
            flags=re.IGNORECASE,
        )

        if matches:

            return int(matches[-1])

    # Fallback: Count individually numbered
    # successful test assertions.

    passed_test_numbers = re.findall(
        r"^\s*Test\s+(\d+)\s*:.*?\bPASS\s*$",
        output,
        flags=re.IGNORECASE | re.MULTILINE,
    )

    if passed_test_numbers:

        return len(set(passed_test_numbers))

    # Unknown output format.

    return None


def normalize_subprocess_output(output):

    if output is None:

        return ""

    if isinstance(output, bytes):

        return output.decode(
            "utf-8",
            errors="replace",
        )

    return output


# ============================================================
# 4. EXECUTE INDIVIDUAL MODULE
# ============================================================

def run_test_module(module_name):

    start_time = time.perf_counter()

    timeout = (
        FUNDAMENTAL_TIMEOUT_SECONDS
        if module_name
        == "utils.test_fundamental_regression_v1"
        else MODULE_TIMEOUT_SECONDS
    )

    command = [
        sys.executable,
        "-m",
        module_name,
    ]

    try:

        process = subprocess.run(
            command,

            cwd=str(BACKEND_DIRECTORY),

            capture_output=True,

            text=True,

            encoding="utf-8",

            errors="replace",

            timeout=timeout,
        )

        duration = (
            time.perf_counter()
            - start_time
        )

        success = process.returncode == 0

        return {
            "module": module_name,

            "success": success,

            "status": (
                "PASS" if success else "FAIL"
            ),

            "return_code": process.returncode,

            "duration_seconds": round(
                duration,
                4,
            ),

            "tests_passed": (
                extract_passed_test_count(
                    process.stdout
                )
            ),

            "stdout": process.stdout,

            "stderr": process.stderr,

            "error": None,
        }

    except subprocess.TimeoutExpired as error:

        return {
            "module": module_name,

            "success": False,

            "status": "TIMEOUT",

            "return_code": None,

            "duration_seconds": round(
                time.perf_counter()
                - start_time,
                4,
            ),

            "tests_passed": None,

            "stdout": (
                normalize_subprocess_output(
                    error.stdout
                )
            ),

            "stderr": (
                normalize_subprocess_output(
                    error.stderr
                )
            ),

            "error": (
                f"Module exceeded {timeout} seconds."
            ),
        }

    except Exception as error:

        return {
            "module": module_name,

            "success": False,

            "status": "ERROR",

            "return_code": None,

            "duration_seconds": round(
                time.perf_counter()
                - start_time,
                4,
            ),

            "tests_passed": None,

            "stdout": "",

            "stderr": "",

            "error": str(error),
        }


# ============================================================
# 5. EXECUTE TEST GROUP
# ============================================================

def run_test_group(group_name, modules):

    print(f"\n--- {group_name} ---")

    results = []

    for module_name in modules:

        result = run_test_module(
            module_name
        )

        results.append(result)

        print(
            f"{result['status']} | "
            f"{module_name} | "
            f"{result['duration_seconds']:.4f}s"
        )

        if not result["success"]:

            print("\nFailure details:")

            print(
                result["stderr"]
                or result["error"]
                or result["stdout"]
            )

    passed_modules = sum(
        result["success"]
        for result in results
    )

    failed_modules = (
        len(results) - passed_modules
    )

    return {
        "group": group_name,

        "success": failed_modules == 0,

        "total_modules": len(results),

        "passed_modules": passed_modules,

        "failed_modules": failed_modules,

        "duration_seconds": round(
            sum(
                result["duration_seconds"]
                for result in results
            ),
            4,
        ),

        "results": results,
    }


# ============================================================
# 6. FUNDAMENTAL REPORT INTEGRATION
# ============================================================

def read_fundamental_regression_report():

    report_path = (
        GENERATED_DIRECTORY
        / "fundamental_regression_report_v1.json"
    )

    if not report_path.exists():

        return None

    try:

        with report_path.open(
            "r",
            encoding="utf-8",
        ) as file:

            return json.load(file)

    except (
        OSError,
        json.JSONDecodeError,
    ):

        return None


# ============================================================
# 7. BUILD REGRESSION SUMMARY
# ============================================================

def build_regression_summary(
    group_results,
    duration_seconds,
):

    all_results = [
        result

        for group in group_results

        for result in group["results"]
    ]

    directional_results = [
        result

        for result in all_results

        if result["module"]
        != "utils.test_fundamental_regression_v1"
    ]

    fundamental_result = next(
        result

        for result in all_results

        if result["module"]
        == "utils.test_fundamental_regression_v1"
    )

    passed_modules = sum(
        result["success"]
        for result in all_results
    )

    passed_groups = sum(
        group["success"]
        for group in group_results
    )

    failed_modules = [
        result["module"]

        for result in all_results

        if not result["success"]
    ]

    directional_tests_passed = sum(
        result["tests_passed"] or 0

        for result in directional_results

        if result["success"]
    )

    missing_test_counts = [
        result["module"]

        for result in directional_results

        if result["success"]
        and result["tests_passed"] is None
    ]

    fundamental_report = None

    if fundamental_result["success"]:

        fundamental_report = (
            read_fundamental_regression_report()
        )

    return {
        "version": REGRESSION_VERSION,

        "stage": "directional_regression",

        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "success": not failed_modules,

        "total_groups": len(group_results),

        "passed_groups": passed_groups,

        "failed_groups": (
            len(group_results) - passed_groups
        ),

        "total_direct_modules": len(all_results),

        "passed_direct_modules": passed_modules,

        "failed_direct_modules": len(
            failed_modules
        ),

        "direct_module_success_percentage": round(
            passed_modules
            / len(all_results)
            * 100,
            2,
        ),

        "directional_modules": len(
            directional_results
        ),

        "passed_directional_modules": sum(
            result["success"]
            for result in directional_results
        ),

        "directional_tests_passed": (
            directional_tests_passed
        ),

        "modules_without_test_counts": (
            missing_test_counts
        ),

        "fundamental_regression_passed": (
            fundamental_result["success"]
        ),

        "fundamental_report_available": (
            fundamental_report is not None
        ),

        "failed_modules": failed_modules,

        "duration_seconds": round(
            duration_seconds,
            4,
        ),

        "groups": group_results,

        "fundamental_regression_report": (
            fundamental_report
        ),
    }


# ============================================================
# 8. SAVE REGRESSION REPORT
# ============================================================

def save_regression_report(report):

    GENERATED_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    with REPORT_PATH.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
        )

    return REPORT_PATH


# ============================================================
# 9. MAIN REGRESSION EXECUTION
# ============================================================

def main():

    print(
        "\n===== DIRECTIONAL REGRESSION TESTS ====="
    )

    print(
        "Backend directory:",
        BACKEND_DIRECTORY,
    )

    start_time = time.perf_counter()

    group_results = []

    for group_name, modules in TEST_GROUPS.items():

        group_result = run_test_group(
            group_name,
            modules,
        )

        group_results.append(
            group_result
        )

    duration_seconds = (
        time.perf_counter()
        - start_time
    )

    report = build_regression_summary(
        group_results,
        duration_seconds,
    )

    report_path = save_regression_report(
        report
    )

    print(
        "\n===== DIRECTIONAL REGRESSION SUMMARY ====="
    )

    summary_keys = [
        "success",
        "total_groups",
        "passed_groups",
        "failed_groups",
        "total_direct_modules",
        "passed_direct_modules",
        "failed_direct_modules",
        "direct_module_success_percentage",
        "directional_modules",
        "passed_directional_modules",
        "directional_tests_passed",
        "modules_without_test_counts",
        "fundamental_regression_passed",
        "fundamental_report_available",
        "failed_modules",
        "duration_seconds",
    ]

    print(
        json.dumps({
            key: report[key]

            for key in summary_keys

        }, indent=4)
    )

    print(
        "\nRegression report saved to:",
        report_path,
    )

    if report["success"]:

        print(
            "\nAll directional regression tests passed!"
        )

        return 0

    print(
        "\nDirectional regression tests failed."
    )

    return 1


if __name__ == "__main__":

    sys.exit(main())
