
import torch


@torch.no_grad()
def refine_layout_direct(
    model,
    layout_init,
    text_emb,
    text_mask,
    room_mask,
    inference_t=25,
    noise=None,
):
    """
    Final V2.1 refinement method.

    Method:
        One-pass direct clean-residual prediction.

    Final validated setting:
        inference_t = 25

    Input layout representation:
        [cx, cy, w, h, cos, sin, 8 room-type values]

    Only geometry [cx, cy, w, h] is refined.

    Orientation and room semantics are copied exactly from
    Layout-Init.

    Parameters
    ----------
    model:
        Trained GeometryRoomDiffusion.

    layout_init:
        Tensor [B, R, 14].

    text_emb:
        Encoded T5 text features.

    text_mask:
        T5 attention mask.

    room_mask:
        Tensor [B, R].

    inference_t:
        Diffusion timestep used for mild corruption.
        Final validated value = 25.

    noise:
        Optional geometry noise [B, R, 4].
        Supplying this is useful for deterministic evaluation.

    Returns
    -------
    refined:
        Tensor [B, R, 14].

    predicted_offset:
        Tensor [B, R, 4].
    """

    model.eval()

    device = layout_init.device

    B, R, D = layout_init.shape


    if D != 14:
        raise ValueError(
            f"Expected room-vector dimension 14, got {D}"
        )


    if inference_t < 0:
        raise ValueError(
            "inference_t must be >= 0"
        )


    if inference_t > model.max_refinement_t:
        raise ValueError(
            f"inference_t={inference_t} exceeds "
            f"model.max_refinement_t="
            f"{model.max_refinement_t}"
        )


    # ========================================================
    # ORIGINAL LAYOUT-INIT
    # ========================================================

    layout_geometry = (
        layout_init[:, :, 0:4]
    )

    semantics = (
        layout_init[:, :, 4:14]
    )


    # ========================================================
    # MILD DIFFUSION CORRUPTION AROUND LAYOUT-INIT
    #
    # At inference we do not know ground-truth correction.
    # Therefore the noisy state is centered at Layout-Init.
    # ========================================================

    if noise is None:

        noise = torch.randn_like(
            layout_geometry
        )

    else:

        noise = noise.to(
            device=device,
            dtype=layout_geometry.dtype
        )

        if noise.shape != layout_geometry.shape:

            raise ValueError(
                "noise must have shape "
                f"{tuple(layout_geometry.shape)}, "
                f"got {tuple(noise.shape)}"
            )


    t = torch.full(
        (B,),
        int(inference_t),
        device=device,
        dtype=torch.long
    )


    sqrt_1mac = (
        model.sqrt_one_minus_alphas_cumprod[t]
        [:, None, None]
    )


    noisy_geometry = (
        layout_geometry
        +
        sqrt_1mac * noise
    )


    # ========================================================
    # DIRECT CLEAN-RESIDUAL PREDICTION
    # ========================================================

    predicted_offset = model.net(
        noisy_geometry,
        layout_geometry,
        semantics,
        t,
        text_emb,
        text_mask,
        room_mask,
    )


    # Padded rooms should not receive a correction.
    mask = (
        room_mask
        .to(
            dtype=predicted_offset.dtype
        )
        .unsqueeze(-1)
    )

    predicted_offset = (
        predicted_offset
        * mask
    )


    refined_geometry = (
        layout_geometry
        + predicted_offset
    )


    # ========================================================
    # GEOMETRIC SAFETY CLAMPS
    # ========================================================

    refined_geometry = (
        refined_geometry.clone()
    )


    # cx, cy
    refined_geometry[
        :, :, 0:2
    ] = refined_geometry[
        :, :, 0:2
    ].clamp(
        0.0,
        1.0
    )


    # width, height
    refined_geometry[
        :, :, 2:4
    ] = refined_geometry[
        :, :, 2:4
    ].clamp(
        0.02,
        1.0
    )


    # ========================================================
    # PRESERVE SEMANTICS EXACTLY
    # ========================================================

    refined = (
        layout_init.clone()
    )

    refined[
        :, :, 0:4
    ] = refined_geometry


    # Restore padded slots exactly.
    refined = (
        refined * mask
        +
        layout_init * (1.0 - mask)
    )


    return (
        refined,
        predicted_offset
    )
