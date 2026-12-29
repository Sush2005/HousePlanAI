
from utils.refine_v21 import refine_layout_direct
from utils.postprocess_v21 import enforce_boundary_containment


def final_refine_layout(
    model,
    layout_init,
    text_emb,
    text_mask,
    room_mask,
    inference_t=25,
    noise=None,
    min_room_size=0.02,
):
    """
    FINAL FROZEN V2.1 REFINEMENT PIPELINE.

    Pipeline:
        Layout-Init
            ↓
        V2.1 direct clean-residual prediction
            ↓
        deterministic boundary containment
            ↓
        final room-vector layout

    The ML stage modifies geometry only.

    Orientation and room-type semantics are preserved exactly.

    No ground-truth Structural V1 information is used.
    """

    # ========================================================
    # 1. V2.1 DIRECT RESIDUAL REFINEMENT
    # ========================================================

    refined, predicted_offset = refine_layout_direct(
        model=model,
        layout_init=layout_init,
        text_emb=text_emb,
        text_mask=text_mask,
        room_mask=room_mask,
        inference_t=inference_t,
        noise=noise,
    )


    # ========================================================
    # 2. DETERMINISTIC HARD-CONSTRAINT CORRECTION
    # ========================================================

    final_layout = enforce_boundary_containment(
        refined,
        room_mask,
        min_size=min_room_size,
    )


    return {
        "layout_init": layout_init,
        "ml_refined": refined,
        "final_layout": final_layout,
        "predicted_offset": predicted_offset,
    }
