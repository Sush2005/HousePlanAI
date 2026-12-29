"""
Stage 2 of the pipeline: a Transformer-based denoising diffusion model that
operates on a *set* of room vectors (one token per room) rather than pixels.

Each room is represented as:
    [center_x, center_y, width, height, cos(theta), sin(theta), room_type_onehot...]

Conditioning:
  - Text embedding (from TextEncoder) via cross-attention, at every denoising step.
  - Layout-Init (from the Stage-1 LLM) used as the *starting point* of the forward
    noising process instead of pure Gaussian noise ("prior-preserving" diffusion,
    per the HouseTune idea of conditioning in both forward and reverse passes) —
    plus concatenated as an extra conditioning signal in the reverse network.

This keeps the reverse process focused on *correcting* the LLM's rough guess
rather than inventing a full layout from scratch, which is the mechanism the
HouseTune paper credits for avoiding the scattered-room failure mode you saw
with plain HouseDiffusion.
"""
from __future__ import annotations

import math
import torch
import torch.nn as nn
import torch.nn.functional as F


def cosine_beta_schedule(timesteps: int, s: float = 0.008) -> torch.Tensor:
    steps = timesteps + 1
    t = torch.linspace(0, timesteps, steps) / timesteps
    alphas_cumprod = torch.cos((t + s) / (1 + s) * math.pi * 0.5) ** 2
    alphas_cumprod = alphas_cumprod / alphas_cumprod[0]
    betas = 1 - (alphas_cumprod[1:] / alphas_cumprod[:-1])
    return betas.clamp(1e-5, 0.999)


class TimestepEmbedding(nn.Module):
    def __init__(self, dim: int):
        super().__init__()
        self.dim = dim
        self.mlp = nn.Sequential(nn.Linear(dim, dim * 4), nn.SiLU(), nn.Linear(dim * 4, dim))

    def forward(self, t: torch.Tensor) -> torch.Tensor:
        half = self.dim // 2
        freqs = torch.exp(-math.log(10000) * torch.arange(half, device=t.device) / half)
        args = t.float()[:, None] * freqs[None]
        emb = torch.cat([torch.sin(args), torch.cos(args)], dim=-1)
        return self.mlp(emb)


class DenoiseTransformer(nn.Module):
    """Predicts the noise added to a batch of room-vector sets, conditioned on
    a timestep, a Layout-Init room-vector set, and a text token sequence."""

    def __init__(self, room_vector_dim: int, max_rooms: int, hidden_dim: int,
                 num_layers: int, num_heads: int, text_dim: int, dropout: float = 0.1):
        super().__init__()
        self.room_vector_dim = room_vector_dim
        self.max_rooms = max_rooms

        self.room_in = nn.Linear(room_vector_dim, hidden_dim)
        self.layout_init_in = nn.Linear(room_vector_dim, hidden_dim)
        self.pos_embed = nn.Parameter(torch.randn(1, max_rooms, hidden_dim) * 0.02)
        self.time_embed = TimestepEmbedding(hidden_dim)
        self.text_proj = nn.Linear(text_dim, hidden_dim)

        layer = nn.TransformerDecoderLayer(
            d_model=hidden_dim, nhead=num_heads, dim_feedforward=hidden_dim * 4,
            dropout=dropout, batch_first=True,
        )
        self.decoder = nn.TransformerDecoder(layer, num_layers=num_layers)
        self.room_out = nn.Linear(hidden_dim, room_vector_dim)

    def forward(self, noisy_rooms: torch.Tensor, layout_init: torch.Tensor, t: torch.Tensor,
                text_emb: torch.Tensor, text_mask: torch.Tensor,
                room_mask: torch.Tensor) -> torch.Tensor:
        """
        noisy_rooms: [B, N, D]   (N = max_rooms, D = room_vector_dim)
        layout_init: [B, N, D]
        t:           [B]
        text_emb:    [B, T, H_text]
        text_mask:   [B, T]  (1 = valid token)
        room_mask:   [B, N]  (1 = real room, 0 = padding)
        returns predicted noise: [B, N, D]
        """
        h = self.room_in(noisy_rooms) + self.layout_init_in(layout_init) + self.pos_embed
        h = h + self.time_embed(t)[:, None, :]

        text_kv = self.text_proj(text_emb)
        pad_mask = room_mask == 0  # True where padded -> ignored by attention
        memory_key_padding_mask = text_mask == 0

        out = self.decoder(
            tgt=h, memory=text_kv,
            tgt_key_padding_mask=pad_mask,
            memory_key_padding_mask=memory_key_padding_mask,
        )
        return self.room_out(out)


class RoomDiffusion(nn.Module):
    def __init__(self, cfg: dict, text_dim: int):
        super().__init__()
        d = cfg["diffusion"]
        self.timesteps = d["timesteps"]
        self.prior_preserving = d.get("prior_preserving", True)
        betas = cosine_beta_schedule(self.timesteps) if d["beta_schedule"] == "cosine" \
            else torch.linspace(1e-4, 0.02, self.timesteps)
        alphas = 1.0 - betas
        alphas_cumprod = torch.cumprod(alphas, dim=0)
        self.register_buffer("betas", betas)
        self.register_buffer("alphas_cumprod", alphas_cumprod)
        self.register_buffer("sqrt_alphas_cumprod", torch.sqrt(alphas_cumprod))
        self.register_buffer("sqrt_one_minus_alphas_cumprod", torch.sqrt(1 - alphas_cumprod))

        self.net = DenoiseTransformer(
            room_vector_dim=d["room_vector_dim"],
            max_rooms=cfg["data"]["max_rooms"],
            hidden_dim=d["hidden_dim"],
            num_layers=d["num_layers"],
            num_heads=d["num_heads"],
            text_dim=text_dim,
            dropout=d["dropout"],
        )

    def q_sample(self, x0: torch.Tensor, layout_init: torch.Tensor, t: torch.Tensor,
                 noise: torch.Tensor) -> torch.Tensor:
        """Forward diffusion. If prior_preserving, we noise the *offset* from
        Layout-Init rather than from zero, so at t=T the sample degrades toward
        a noised Layout-Init instead of pure noise."""
        sqrt_ac = self.sqrt_alphas_cumprod[t][:, None, None]
        sqrt_1mac = self.sqrt_one_minus_alphas_cumprod[t][:, None, None]
        base = (x0 - layout_init) if self.prior_preserving else x0
        noised = sqrt_ac * base + sqrt_1mac * noise
        return noised + layout_init if self.prior_preserving else noised

    def training_loss(self, x0: torch.Tensor, layout_init: torch.Tensor,
                       text_emb: torch.Tensor, text_mask: torch.Tensor,
                       room_mask: torch.Tensor) -> torch.Tensor:
        b = x0.shape[0]
        t = torch.randint(0, self.timesteps, (b,), device=x0.device)
        noise = torch.randn_like(x0)
        x_t = self.q_sample(x0, layout_init, t, noise)
        pred_noise = self.net(x_t, layout_init, t, text_emb, text_mask, room_mask)
        loss = F.mse_loss(pred_noise, noise, reduction="none")
        loss = (loss.mean(-1) * room_mask).sum() / room_mask.sum().clamp(min=1)
        return loss

    @torch.no_grad()
    def sample(self, layout_init: torch.Tensor, text_emb: torch.Tensor, text_mask: torch.Tensor,
               room_mask: torch.Tensor, sampling_steps: int = 50, guidance_scale: float = 1.0) -> torch.Tensor:
        """DDIM-style sampling, starting from a noised Layout-Init (prior-preserving)
        rather than pure Gaussian noise, with classifier-free guidance on the text."""
        device = layout_init.device
        b = layout_init.shape[0]
        step_indices = torch.linspace(
            self.timesteps - 1,
            0,
            sampling_steps,
            device=device
        ).long()

        x = layout_init + torch.randn_like(layout_init) if self.prior_preserving \
            else torch.randn_like(layout_init)
        null_text_emb = torch.zeros_like(text_emb)

        for i, t_val in enumerate(step_indices):
            t = torch.full((b,), t_val, device=device, dtype=torch.long)
            eps_cond = self.net(
                x,
                layout_init,
                t,
                text_emb,
                text_mask,
                room_mask
            )

            # V2 model is trained only with conditional text.
            # Therefore guidance_scale=1.0 uses the conditional
            # prediction directly. Classifier-free guidance should
            # only be used after training with conditioning dropout.
            if guidance_scale == 1.0:
                eps = eps_cond
            else:
                eps_uncond = self.net(
                    x,
                    layout_init,
                    t,
                    null_text_emb,
                    text_mask,
                    room_mask
                )

                eps = (
                    eps_uncond
                    + guidance_scale
                    * (eps_cond - eps_uncond)
                )

            alpha_t = self.alphas_cumprod[t][:, None, None]
            alpha_prev = self.alphas_cumprod[step_indices[i + 1]] if i + 1 < len(step_indices) \
                else torch.tensor(1.0, device=device)
            base = (x - layout_init) if self.prior_preserving else x
            x0_pred = (base - torch.sqrt(1 - alpha_t) * eps) / torch.sqrt(alpha_t)
            dir_xt = torch.sqrt(1 - alpha_prev) * eps
            base = torch.sqrt(alpha_prev) * x0_pred + dir_xt
            x = base + layout_init if self.prior_preserving else base

        return x * room_mask.unsqueeze(-1)
