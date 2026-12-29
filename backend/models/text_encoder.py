"""Frozen T5 text encoder that turns a T2D natural-language description into a
sequence of token embeddings used for cross-attention conditioning in the
diffusion model. T5 matches the encoder T2D's own Seq2Seq baseline uses, which
keeps this comparable if you want to benchmark against their reported numbers.
"""
from __future__ import annotations

import torch
import torch.nn as nn
from transformers import T5EncoderModel, T5Tokenizer


class TextEncoder(nn.Module):
    def __init__(self, model_name: str = "t5-base", max_text_tokens: int = 256, freeze: bool = True):
        super().__init__()
        self.tokenizer = T5Tokenizer.from_pretrained(model_name)
        self.encoder = T5EncoderModel.from_pretrained(model_name)
        self.max_tokens = max_text_tokens
        self.hidden_dim = self.encoder.config.d_model
        if freeze:
            for p in self.encoder.parameters():
                p.requires_grad = False
            self.encoder.eval()

    @torch.no_grad()
    def encode(self, texts: list[str], device: torch.device) -> tuple[torch.Tensor, torch.Tensor]:
        """Returns (token_embeddings [B, T, D], attention_mask [B, T])."""
        tok = self.tokenizer(
            texts, padding=True, truncation=True,
            max_length=self.max_tokens, return_tensors="pt",
        ).to(device)
        out = self.encoder(**tok)
        return out.last_hidden_state, tok.attention_mask

    def forward(self, texts: list[str], device: torch.device):
        return self.encode(texts, device)