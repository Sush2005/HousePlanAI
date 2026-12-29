import os
import sys
import subprocess
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent

GEOMETRY_SCRIPT = BASE_DIR / "test_plot_v21.py"
RENDER_SCRIPT = BASE_DIR / "test_entrance_aware_partition.py"

FINAL_IMAGE = (
    BASE_DIR
    / "generated"
    / "entrance_aware_partition_v1_preview.png"
)


def generate_house_plan(user_request: str):
    """
    Generate one complete house plan from a natural-language request.

    Flow:
    User Request
        -> Gemini
        -> 13-stage geometry pipeline
        -> architectural partition
        -> entrance/door planning
        -> final PNG
    """

    user_request = user_request.strip()

    if not user_request:
        raise ValueError(
            "House requirement cannot be empty."
        )

    env = os.environ.copy()

    # Automatically pass frontend input to test_plot_v21.py
    env["HOUSEPLAN_USER_REQUEST"] = user_request

    print("=" * 80)
    print("HOUSE PLAN GENERATION")
    print("=" * 80)
    print("User request:")
    print(user_request)
    print()

    # ---------------------------------------------------------
    # STAGE 1:
    # Gemini + Layout Init + HouseTune + 13-stage validation
    # ---------------------------------------------------------

    print("[1/2] Running architectural geometry pipeline...")

    geometry_process = subprocess.run(
        [sys.executable, str(GEOMETRY_SCRIPT)],
        cwd=str(BASE_DIR),
        env=env,
        text=True,
    )

    if geometry_process.returncode != 0:
        raise RuntimeError(
            "Architectural geometry generation failed."
        )

    # ---------------------------------------------------------
    # STAGE 2:
    # Architectural partition + entrance + doors + rendering
    # ---------------------------------------------------------

    print()
    print("[2/2] Creating final architectural plan...")

    render_process = subprocess.run(
        [sys.executable, str(RENDER_SCRIPT)],
        cwd=str(BASE_DIR),
        env=env,
        text=True,
    )

    if render_process.returncode != 0:
        raise RuntimeError(
            "Final architectural rendering failed."
        )

    if not FINAL_IMAGE.exists():
        raise RuntimeError(
            "Generation completed but final image was not created."
        )

    print()
    print("=" * 80)
    print("HOUSE PLAN GENERATION: PASS")
    print("=" * 80)
    print("Final image:")
    print(FINAL_IMAGE)

    return FINAL_IMAGE


if __name__ == "__main__":

    request = os.environ.get(
        "HOUSEPLAN_USER_REQUEST",
        ""
    ).strip()

    if not request:
        print(
            "No HOUSEPLAN_USER_REQUEST was supplied."
        )
        sys.exit(1)

    generate_house_plan(request)