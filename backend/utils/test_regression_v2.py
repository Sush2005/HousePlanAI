
import subprocess
import sys
import time

from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]


TEST_MODULES = [

    "utils.test_architectural_spec_v2",

    "utils.test_diverse_specs_v2",

    "utils.test_gemini_house_parser_v2",

    "utils.test_gemini_processing_v2",

    "utils.test_prompt_handling_v2",

    "utils.test_gemini_reliability_v2",

    "utils.test_gemini_error_classification_v2",

    "utils.test_gemini_retry_v2",

    "utils.test_gemini_fallback_v2",

    "utils.test_gemini_integration_v2",

]


print("\n===== HOUSEPLAN AI V2 REGRESSION TESTS =====")

passed = 0

failed = 0

results = []

start_time = time.perf_counter()


for index, module in enumerate(TEST_MODULES, start=1):

    print("\n" + "=" * 60)

    print(
        f"Running suite {index}/{len(TEST_MODULES)}"
    )

    print("Module:", module)

    result = subprocess.run(

        [sys.executable, "-m", module],

        cwd=BACKEND_DIR,

        capture_output=True,

        text=True,

        encoding="utf-8",

        errors="replace",

    )

    if result.returncode == 0:

        passed += 1

        status = "PASS"

    else:

        failed += 1

        status = "FAIL"

        print(result.stdout)

        print(result.stderr)

    results.append((module, status))

    print("Result:", status)


elapsed = time.perf_counter() - start_time


print("\n" + "=" * 60)

print("===== REGRESSION SUMMARY =====")


for module, status in results:

    print(f"{module}: {status}")


print("\nTotal test suites:", len(TEST_MODULES))

print("Passed:", passed)

print("Failed:", failed)

print(f"Execution time: {elapsed:.2f} seconds")


if failed == 0:

    print("\nAll regression test suites passed!")

else:

    print("\nSome regression tests require investigation.")

    sys.exit(1)
