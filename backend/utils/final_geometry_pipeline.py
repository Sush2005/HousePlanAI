
from utils.final_refinement import final_refine_layout
from utils.connectivity_v2 import connect_room_components


def generate_final_geometry(
    model,
    layout_init,
    text_emb,
    text_mask,
    room_mask,
    inference_t=25,
    noise=None,
    min_room_size=0.02,
    connectivity_threshold=0.02,
):
    """
    FINAL VALIDATED GEOMETRY PIPELINE

    1. V2.1 direct residual refinement
    2. Boundary containment
    3. Conservative component connectivity correction

    No ground truth or Structural V1 information is used.
    """

    refinement = final_refine_layout(
        model=model,
        layout_init=layout_init,
        text_emb=text_emb,
        text_mask=text_mask,
        room_mask=room_mask,
        inference_t=inference_t,
        noise=noise,
        min_room_size=min_room_size,
    )

    connected_layout, connectivity_info = connect_room_components(
        refinement["final_layout"],
        room_mask,
        threshold=connectivity_threshold,
    )

    return {
        "layout_init":
            refinement["layout_init"],

        "ml_refined":
            refinement["ml_refined"],

        "boundary_valid_layout":
            refinement["final_layout"],

        "final_geometry":
            connected_layout,

        "predicted_offset":
            refinement["predicted_offset"],

        "connectivity_info":
            connectivity_info,
    }
