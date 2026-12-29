"""
Stage 1 of the pipeline: turn a free-text house description into a rough
initial layout ("Layout-Init") using Chain-of-Thought prompting on an LLM.

No training happens here — this stage is pure inference against an LLM API.
It exists to give the diffusion model (Stage 2) a sensible starting point
instead of pure noise, which is what makes the two-stage approach avoid the
"scattered rooms" failure mode of unconditional diffusion alone.
"""
from __future__ import annotations

import json
import os
import re

import numpy as np

from utils.vectorize import RoomBox

SYSTEM_PROMPT = """You are an architectural layout assistant. Given a natural \
language description of a house, think step by step about:
1. Which rooms are mentioned and their approximate room type (choose from: \
{room_types}).
2. Their approximate relative position in the house (use a 0-1 coordinate \
system where (0,0) is northwest/top-left and (1,1) is southeast/bottom-right).
3. Their approximate relative size (also 0-1, as a fraction of the whole house \
footprint's width/height).
4. Adjacency/connectivity constraints mentioned in the text.

After reasoning, output ONLY a JSON object of this exact shape (no prose, no \
markdown fences):
{{"rooms": [{{"room_type": "...", "center_x": 0.0, "center_y": 0.0, "width": 0.0, \
"height": 0.0}}, ...]}}
"""


class LayoutLLM:
    def __init__(self, cfg: dict, room_types: list[str]):
        self.cfg = cfg["layout_llm"]
        self.room_types = room_types
        self._client = None

    def _get_client(self):
        if self._client is None:
            if self.cfg["provider"] == "anthropic":
                import anthropic
                self._client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
            else:
                raise ValueError(f"Unsupported provider: {self.cfg['provider']}")
        return self._client

    def _parse_response(self, text: str) -> list[RoomBox]:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            raise ValueError(f"Could not find JSON in LLM response: {text[:200]}")
        payload = json.loads(match.group(0))
        rooms = []
        for r in payload["rooms"]:
            room_type = r["room_type"] if r["room_type"] in self.room_types else "Unknown"
            rooms.append(RoomBox(
                room_type=room_type,
                center_x=float(np.clip(r["center_x"], 0, 1)),
                center_y=float(np.clip(r["center_y"], 0, 1)),
                width=float(np.clip(r["width"], 0.05, 1)),
                height=float(np.clip(r["height"], 0.05, 1)),
                angle=0.0,
            ))
        return rooms

    def generate_layout_init(self, description: str) -> list[RoomBox]:
        client = self._get_client()
        system = SYSTEM_PROMPT.format(room_types=", ".join(self.room_types))
        response = client.messages.create(
            model=self.cfg["model"],
            max_tokens=self.cfg["max_tokens"],
            temperature=self.cfg["temperature"],
            system=system,
            messages=[{"role": "user", "content": description}],
        )
        text = "".join(block.text for block in response.content if block.type == "text")
        return self._parse_response(text)
