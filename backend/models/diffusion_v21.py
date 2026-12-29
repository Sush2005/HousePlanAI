
"""
V2.1 Geometry-Only Layout Diffusion
===================================

Purpose:
    Refine the geometry of a rough Layout-Init while preserving
    semantic room information.

14-D room vector:
    [cx, cy, w, h, cos(angle), sin(angle), room_type_onehot...]

V2.1 diffusion operates ONLY on:
    [cx, cy, w, h]

Preserved from Layout-Init:
    - angle
    - room type
"""

import math

import torch
import torch.nn as nn
import torch.nn.functional as F


# ============================================================
# DIFFUSION SCHEDULE
# ============================================================

def cosine_beta_schedule(timesteps, s=0.008):

    steps = timesteps + 1

    x = torch.linspace(
        0,
        timesteps,
        steps
    )

    alphas_cumprod = torch.cos(
        ((x / timesteps) + s)
        / (1 + s)
        * math.pi
        * 0.5
    ) ** 2

    alphas_cumprod = (
        alphas_cumprod
        / alphas_cumprod[0]
    )

    betas = (
        1
        - (
            alphas_cumprod[1:]
            / alphas_cumprod[:-1]
        )
    )

    return torch.clip(
        betas,
        0.0001,
        0.9999
    )


# ============================================================
# TIME EMBEDDING
# ============================================================

class SinusoidalTimeEmbedding(nn.Module):

    def __init__(self, dim):

        super().__init__()

        self.dim = dim

    def forward(self, t):

        half = self.dim // 2

        device = t.device

        frequencies = torch.exp(
            -math.log(10000)
            * torch.arange(
                half,
                device=device
            )
            / max(half - 1, 1)
        )

        angles = (
            t.float()[:, None]
            * frequencies[None, :]
        )

        embedding = torch.cat(
            [
                torch.sin(angles),
                torch.cos(angles)
            ],
            dim=-1
        )

        return embedding


# ============================================================
# GEOMETRY DENOISER
# ============================================================

class GeometryDenoiseTransformer(nn.Module):

    def __init__(
        self,
        max_rooms,
        hidden_dim,
        num_layers,
        num_heads,
        text_dim,
        dropout,
        semantic_dim=10
    ):

        super().__init__()

        self.hidden_dim = hidden_dim

        # noisy geometry:
        # cx, cy, w, h
        self.geometry_in = nn.Linear(
            4,
            hidden_dim
        )

        # rough Layout-Init geometry
        self.layout_geometry_in = nn.Linear(
            4,
            hidden_dim
        )

        # preserved:
        # cos, sin + 8 room classes = 10
        self.semantic_in = nn.Linear(
            semantic_dim,
            hidden_dim
        )

        self.time_mlp = nn.Sequential(
            SinusoidalTimeEmbedding(
                hidden_dim
            ),
            nn.Linear(
                hidden_dim,
                hidden_dim
            ),
            nn.SiLU(),
            nn.Linear(
                hidden_dim,
                hidden_dim
            )
        )

        self.text_proj = nn.Linear(
            text_dim,
            hidden_dim
        )

        self.pos_embed = nn.Parameter(
            torch.randn(
                1,
                max_rooms,
                hidden_dim
            ) * 0.02
        )

        layer = nn.TransformerDecoderLayer(
            d_model=hidden_dim,
            nhead=num_heads,
            dim_feedforward=hidden_dim * 4,
            dropout=dropout,
            batch_first=True,
            norm_first=True
        )

        self.decoder = nn.TransformerDecoder(
            layer,
            num_layers=num_layers
        )

        # Predict noise ONLY for 4-D geometry
        self.geometry_out = nn.Linear(
            hidden_dim,
            4
        )

    def forward(
        self,
        noisy_geometry,
        layout_geometry,
        semantics,
        t,
        text_emb,
        text_mask,
        room_mask
    ):

        h = (
            self.geometry_in(
                noisy_geometry
            )
            +
            self.layout_geometry_in(
                layout_geometry
            )
            +
            self.semantic_in(
                semantics
            )
            +
            self.pos_embed
        )

        h = (
            h
            +
            self.time_mlp(t)[:, None, :]
        )

        memory = self.text_proj(
            text_emb
        )

        room_padding_mask = (
            room_mask == 0
        )

        text_padding_mask = (
            text_mask == 0
        )

        out = self.decoder(
            tgt=h,
            memory=memory,
            tgt_key_padding_mask=
                room_padding_mask,
            memory_key_padding_mask=
                text_padding_mask
        )

        return self.geometry_out(out)


# ============================================================
# V2.1 DIFFUSION MODEL
# ============================================================

class GeometryRoomDiffusion(nn.Module):

    def __init__(
        self,
        cfg,
        text_dim
    ):

        super().__init__()

        d = cfg["diffusion"]

        self.timesteps = int(
            d["timesteps"]
        )

        # V2.1 maximum training noise.
        # Start conservatively at 250.
        self.max_refinement_t = int(
            d.get(
                "max_refinement_t",
                250
            )
        )

        if not (
            1 <= self.max_refinement_t
            < self.timesteps
        ):
            raise ValueError(
                "max_refinement_t must be "
                "between 1 and timesteps-1"
            )

        betas = cosine_beta_schedule(
            self.timesteps
        )

        alphas = 1.0 - betas

        alphas_cumprod = torch.cumprod(
            alphas,
            dim=0
        )

        self.register_buffer(
            "betas",
            betas
        )

        self.register_buffer(
            "alphas_cumprod",
            alphas_cumprod
        )

        self.register_buffer(
            "sqrt_alphas_cumprod",
            torch.sqrt(
                alphas_cumprod
            )
        )

        self.register_buffer(
            "sqrt_one_minus_alphas_cumprod",
            torch.sqrt(
                1 - alphas_cumprod
            )
        )

        self.net = GeometryDenoiseTransformer(
            max_rooms=cfg["data"]["max_rooms"],
            hidden_dim=d["hidden_dim"],
            num_layers=d["num_layers"],
            num_heads=d["num_heads"],
            text_dim=text_dim,
            dropout=d["dropout"],
            semantic_dim=10
        )

    # --------------------------------------------------------
    # FORWARD DIFFUSION
    # --------------------------------------------------------

    def q_sample_geometry(
        self,
        target_geometry,
        layout_geometry,
        t,
        noise
    ):
        """
        Prior-preserving geometry diffusion.

        Diffuse the OFFSET between:
            ground truth geometry
        and
            Layout-Init geometry.

        Semantics are not involved.
        """

        sqrt_ac = (
            self.sqrt_alphas_cumprod[t]
            [:, None, None]
        )

        sqrt_1mac = (
            self.sqrt_one_minus_alphas_cumprod[t]
            [:, None, None]
        )

        offset = (
            target_geometry
            - layout_geometry
        )

        noisy_offset = (
            sqrt_ac * offset
            +
            sqrt_1mac * noise
        )

        return (
            layout_geometry
            + noisy_offset
        )

    # --------------------------------------------------------
    # TRAINING LOSS
    # --------------------------------------------------------

    def training_loss(
        self,
        x0,
        layout_init,
        text_emb,
        text_mask,
        room_mask
    ):

        batch_size = x0.shape[0]

        # Ground-truth geometry
        target_geometry = x0[:, :, :4]

        # Rough geometry
        layout_geometry = (
            layout_init[:, :, :4]
        )

        # Preserve:
        # cos, sin, room-type one-hot
        semantics = (
            layout_init[:, :, 4:]
        )

        # IMPORTANT:
        # V2.1 trains only on moderate
        # refinement noise.
        t = torch.randint(
            low=0,
            high=self.max_refinement_t + 1,
            size=(batch_size,),
            device=x0.device
        )

        noise = torch.randn_like(
            target_geometry
        )

        noisy_geometry = (
            self.q_sample_geometry(
                target_geometry,
                layout_geometry,
                t,
                noise
            )
        )

        # Clean geometry correction that we actually want:
        #
        # Ground Truth - Layout Init
        #
        # Example:
        # GT cx     = 0.51
        # Init cx   = 0.54
        # correction = -0.03
        target_offset = (
            target_geometry
            - layout_geometry
        )

        predicted_offset = self.net(
            noisy_geometry,
            layout_geometry,
            semantics,
            t,
            text_emb,
            text_mask,
            room_mask
        )

        # V2.1 predicts the clean refinement correction
        # directly instead of Gaussian noise.
        loss = F.mse_loss(
            predicted_offset,
            target_offset,
            reduction="none"
        )

        # Average geometry dimensions
        loss = loss.mean(dim=-1)

        # Ignore padded room slots
        loss = (
            loss * room_mask
        ).sum() / room_mask.sum().clamp(
            min=1
        )

        return loss

    # --------------------------------------------------------
    # SAMPLING / REFINEMENT
    # --------------------------------------------------------

    @torch.no_grad()
    def sample(
        self,
        layout_init,
        text_emb,
        text_mask,
        room_mask,
        sampling_steps=30,
        start_t=None
    ):
        """
        V2.1 residual-prediction sampler.

        The network predicts the CLEAN geometry offset:

            GT_geometry - LayoutInit_geometry

        rather than Gaussian noise.

        At each timestep we recover the corresponding
        noise estimate and perform a deterministic
        DDIM-style reverse update.
        """

        device = layout_init.device

        batch_size = layout_init.shape[0]

        if start_t is None:
            start_t = self.max_refinement_t

        start_t = int(start_t)

        if not (
            0 <= start_t <= self.max_refinement_t
        ):
            raise ValueError(
                "start_t must be between 0 and "
                "max_refinement_t"
            )

        # ----------------------------------------------------
        # CONDITIONING
        # ----------------------------------------------------

        layout_geometry = (
            layout_init[:, :, :4]
        )

        # cos, sin + room-type one-hot
        # are preserved exactly.
        semantics = (
            layout_init[:, :, 4:]
        )

        # ----------------------------------------------------
        # REVERSE TIMESTEPS
        # ----------------------------------------------------

        step_indices = torch.linspace(
            start_t,
            0,
            sampling_steps,
            device=device
        ).long()

        step_indices = torch.unique_consecutive(
            step_indices
        )

        alpha_start = (
            self.alphas_cumprod[start_t]
        )

        # ----------------------------------------------------
        # INITIAL REFINEMENT STATE
        # ----------------------------------------------------

        noise = torch.randn_like(
            layout_geometry
        )

        # Prior is centered around Layout-Init.
        geometry = (
            layout_geometry
            +
            torch.sqrt(
                1 - alpha_start
            ) * noise
        )

        # Keep padded slots inactive.
        geometry = (
            geometry
            * room_mask.unsqueeze(-1)
        )

        # ----------------------------------------------------
        # DDIM-STYLE REVERSE PROCESS
        # ----------------------------------------------------

        for i, t_value in enumerate(
            step_indices
        ):

            t_int = int(
                t_value.item()
            )

            t = torch.full(
                (batch_size,),
                t_int,
                device=device,
                dtype=torch.long
            )

            # Network now predicts CLEAN offset,
            # not Gaussian noise.
            predicted_offset = self.net(
                geometry,
                layout_geometry,
                semantics,
                t,
                text_emb,
                text_mask,
                room_mask
            )

            # Ignore padded room predictions.
            predicted_offset = (
                predicted_offset
                * room_mask.unsqueeze(-1)
            )

            alpha_t = (
                self.alphas_cumprod[t_int]
            )

            sqrt_alpha_t = torch.sqrt(
                alpha_t
            )

            sqrt_one_minus_alpha_t = (
                torch.sqrt(
                    1 - alpha_t
                )
            )

            # Current state expressed relative
            # to Layout-Init.
            current_offset_state = (
                geometry
                - layout_geometry
            )

            # ------------------------------------------------
            # Recover epsilon from predicted clean offset:
            #
            # x_t =
            # sqrt(alpha_t) * x0
            # + sqrt(1-alpha_t) * epsilon
            #
            # therefore:
            #
            # epsilon =
            # (x_t - sqrt(alpha_t)*x0)
            # / sqrt(1-alpha_t)
            # ------------------------------------------------

            if t_int > 0:

                predicted_noise = (
                    current_offset_state
                    -
                    sqrt_alpha_t
                    * predicted_offset
                ) / (
                    sqrt_one_minus_alpha_t
                    .clamp(min=1e-8)
                )

            else:

                predicted_noise = (
                    torch.zeros_like(
                        predicted_offset
                    )
                )

            # ------------------------------------------------
            # NEXT TIMESTEP
            # ------------------------------------------------

            if i + 1 < len(step_indices):

                previous_t = int(
                    step_indices[
                        i + 1
                    ].item()
                )

                alpha_prev = (
                    self.alphas_cumprod[
                        previous_t
                    ]
                )

            else:

                # Clean endpoint
                previous_t = -1

                alpha_prev = torch.tensor(
                    1.0,
                    device=device,
                    dtype=geometry.dtype
                )

            previous_offset_state = (
                torch.sqrt(alpha_prev)
                * predicted_offset
                +
                torch.sqrt(
                    1 - alpha_prev
                )
                * predicted_noise
            )

            geometry = (
                layout_geometry
                +
                previous_offset_state
            )

            geometry = (
                geometry
                * room_mask.unsqueeze(-1)
            )

        # ----------------------------------------------------
        # VALID GEOMETRY BOUNDS
        # ----------------------------------------------------

        geometry[:, :, 0:2] = (
            geometry[:, :, 0:2]
            .clamp(0.0, 1.0)
        )

        geometry[:, :, 2:4] = (
            geometry[:, :, 2:4]
            .clamp(0.02, 1.0)
        )

        # ----------------------------------------------------
        # RECONSTRUCT ORIGINAL 14-D REPRESENTATION
        # ----------------------------------------------------

        output = torch.cat(
            [
                geometry,
                semantics
            ],
            dim=-1
        )

        output = (
            output
            * room_mask.unsqueeze(-1)
        )

        return output
