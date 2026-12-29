
import json
from pathlib import Path


BACKEND = Path(__file__).resolve().parents[1]

REPORT_PATH = (
    BACKEND
    / "generated"
    / "vastu_pipeline_comparison_v1.json"
)


def main():

    results = json.loads(
        REPORT_PATH.read_text(
            encoding="utf-8"
        )
    )

    print("=" * 70)
    print("HOUSEPLAN AI - VASTU SCORE COMPARISON")
    print("=" * 70)

    scores = {}

    for result in results:

        name = result["name"]

        print("\n" + "=" * 70)
        print(name.upper())
        print("=" * 70)

        if not result["success"]:

            print("Generation failed.")
            continue

        scores[name] = {}

        for stage, evaluation in result[
            "vastu_evaluations"
        ].items():

            summary = evaluation["summary"]

            score = summary["overall_score"]

            scores[name][stage] = score

            print(f"\n{stage.upper()}")

            print("Vastu score:", score)

            print(
                "Compatibility:",
                summary["compliance_level"],
            )

            print(
                "Evaluated rooms:",
                summary["evaluated_rooms"],
            )

            print(
                "Rooms needing improvement:",
                summary["rooms_needing_improvement"],
            )

        print("\nFINAL ROOM-WISE EVALUATION")
        print("-" * 70)

        final = result["vastu_evaluations"]["final"]

        for room in final["room_evaluations"]:

            print(
                room["room_id"],
                "| Centre:",
                room.get("center_direction"),
                "| Dominant:",
                room.get("dominant_direction"),
                "| Preferred:",
                room.get("preferred_directions"),
            )

            print(
                "  Score:",
                room.get(
                    "compatibility_score",
                    room.get("score")
                ),
            )

    print("\n" + "=" * 70)
    print("STAGE-WISE COMPARISON")
    print("=" * 70)

    standard = scores["Standard generation"]

    vastu = scores["Balanced Vastu generation"]

    print(
        f"{'Stage':<18}"
        f"{'Standard':>12}"
        f"{'Vastu':>12}"
        f"{'Difference':>14}"
    )

    for stage in [
        "hybrid",
        "compact",
        "accessibility",
        "final",
    ]:

        difference = (
            vastu[stage] - standard[stage]
        )

        print(
            f"{stage:<18}"
            f"{standard[stage]:>12.2f}"
            f"{vastu[stage]:>12.2f}"
            f"{difference:>+14.2f}"
        )

    print("\nVASTU PRESERVATION")

    print(
        "Compactness score change:",
        round(
            vastu["compact"]
            - vastu["hybrid"],
            2,
        ),
    )

    print(
        "Accessibility score change:",
        round(
            vastu["accessibility"]
            - vastu["compact"],
            2,
        ),
    )

    print(
        "Overall refinement score change:",
        round(
            vastu["final"]
            - vastu["hybrid"],
            2,
        ),
    )

    print(
        "Final improvement over standard:",
        round(
            vastu["final"]
            - standard["final"],
            2,
        ),
    )


if __name__ == "__main__":

    main()
