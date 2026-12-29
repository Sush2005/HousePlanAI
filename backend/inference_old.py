"""
Full pipeline, text in, floor plan image out.

Usage:
    python inference.py --checkpoint checkpoints/latest.pt \\
        --text "A 3 bedroom house with a master bedroom in the northeast..." \\
        --out outputs/sample.png
"""
from __future__ import annotations

import argparse
import os

import torch

from models.text_encoder import TextEncoder
from models.diffusion import RoomDiffusion
from models.layout_llm import LayoutLLM
from utils.room_vector import rooms_to_tensor, tensor_to_rooms
from utils.visualize import render_floorplan


def run_pipeline(text: str, checkpoint_path: str, out_path: str):
    ckpt = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    cfg = ckpt["config"]
    device = torch.device(cfg["train"]["device"] if torch.cuda.is_available() else "cpu")

    room_types = cfg["data"]["room_types"]
    max_rooms = cfg["data"]["max_rooms"]

    text_encoder = TextEncoder(**cfg["text_encoder"]).to(device)
    model = RoomDiffusion(cfg, text_dim=text_encoder.hidden_dim).to(device)
    model.load_state_dict(ckpt["model"])
    model.eval()

    # --- Stage 1: LLM Layout-Init ---
    layout_llm = LayoutLLM(cfg, room_types)
    print("Stage 1: generating Layout-Init from text via LLM...")
    init_rooms = layout_llm.generate_layout_init(text)
    print(f"  -> {len(init_rooms)} rooms proposed: {[r.room_type for r in init_rooms]}")
    init_vec_np, init_mask_np = rooms_to_tensor(init_rooms, room_types, max_rooms)
    layout_init = torch.from_numpy(init_vec_np).unsqueeze(0).to(device)
    room_mask = torch.from_numpy(init_mask_np).unsqueeze(0).to(device)

    # --- Stage 2: diffusion refinement ---
    print("Stage 2: refining layout with diffusion sampling...")
    with torch.no_grad():
        text_emb, text_mask = text_encoder([text], device)
        refined = model.sample(
            layout_init, text_emb, text_mask, room_mask,
            sampling_steps=cfg["inference"]["sampling_steps"],
            guidance_scale=cfg["inference"]["guidance_scale"],
        )

    refined_rooms = tensor_to_rooms(refined[0].cpu().numpy(), room_mask[0].cpu().numpy(), room_types)

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    render_floorplan(refined_rooms, out_path, title=text[:60] + ("..." if len(text) > 60 else ""))
    print(f"Saved floor plan to {out_path}")

    # Also dump the intermediate Layout-Init render, useful for debugging Stage 1
    # separately from Stage 2's contribution.
    init_out_path = out_path.replace(".png", "_layout_init.png")
    render_floorplan(init_rooms, init_out_path, title="Layout-Init (Stage 1, before diffusion)")
    print(f"Saved Layout-Init render to {init_out_path}")

    return refined_rooms


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--text", required=True)
    parser.add_argument("--out", default="outputs/sample.png")
    args = parser.parse_args()
    run_pipeline(args.text, args.checkpoint, args.out)
