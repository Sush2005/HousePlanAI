import json
import yaml
import torch

from models.text_encoder import TextEncoder
from models.diffusion_v21 import GeometryRoomDiffusion

from utils.automatic_layout_init_v1 import generate_layout_init
from utils.semantic_layout_init_v2 import arrange_semantic_layout_v2
from utils.final_geometry_pipeline import generate_final_geometry


# ============================================================
# 1. USER REQUEST
# ============================================================

USER_REQUEST = """
Generate a 2BHK house with one living room, one master bedroom,
one common bedroom, one kitchen, two bathrooms and one balcony.
The living room should be central.
The kitchen should be near the living room.
The master bedroom should have an attached bathroom.
The common bedroom should be near the second bathroom.
The balcony should be connected to the living room.
""".strip()


# ============================================================
# 2. STRUCTURED HOUSE SPEC
# ============================================================

house_spec = {
    "house_type": "2BHK",

    "rooms": [
        {"id": "living_1", "type": "LivingRoom", "size": "large"},
        {"id": "master_1", "type": "MasterRoom", "size": "medium"},
        {"id": "common_1", "type": "CommonRoom", "size": "medium"},
        {"id": "kitchen_1", "type": "Kitchen", "size": "medium"},
        {"id": "bathroom_1", "type": "Bathroom", "size": "small"},
        {"id": "bathroom_2", "type": "Bathroom", "size": "small"},
        {"id": "balcony_1", "type": "Balcony", "size": "small"}
    ],

    "relationships": [
        {"room_a": "living_1", "relation": "central", "room_b": None},
        {"room_a": "kitchen_1", "relation": "near", "room_b": "living_1"},
        {"room_a": "master_1", "relation": "access", "room_b": "bathroom_1"},
        {"room_a": "common_1", "relation": "near", "room_b": "bathroom_2"},
        {"room_a": "balcony_1", "relation": "connected", "room_b": "living_1"}
    ]
}


# ============================================================
# 3. DEVICE
# ============================================================

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

print()
print("Device:", device)


# ============================================================
# 4. LOAD CONFIGURATION
# ============================================================

with open(
    "configs/colab_config_v21.yaml",
    "r",
    encoding="utf-8"
) as f:
    cfg = yaml.safe_load(f)

print("Configuration loaded")


# ============================================================
# 5. LOAD ROOM GEOMETRY PRIORS
# ============================================================

with open(
    "configs/room_geometry_priors.json",
    "r",
    encoding="utf-8"
) as f:
    ROOM_GEOMETRY_PRIORS = json.load(f)

print("Room geometry priors loaded")


# ============================================================
# 6. AUTOMATIC LAYOUT-INIT
# ============================================================

init_result = generate_layout_init(
    house_spec,
    ROOM_GEOMETRY_PRIORS
)

layout_init = init_result["layout_init"]
room_mask = init_result["room_mask"]
slot_to_room = init_result["slot_to_room"]

print(
    "Automatic Layout-Init:",
    tuple(layout_init.shape)
)


# ============================================================
# 7. SEMANTIC LAYOUT INIT V2
# ============================================================

semantic_result = arrange_semantic_layout_v2(
    layout_init,
    room_mask,
    house_spec,
    slot_to_room
)

semantic_layout = semantic_result["layout_init"]

print(
    "Semantic Layout Init V2:",
    semantic_result["success"]
)


# ============================================================
# 8. LOAD T5 TEXT ENCODER
# ============================================================

print()
print("Loading T5-base text encoder...")

text_encoder = TextEncoder(
    model_name="t5-base",
    max_text_tokens=256,
    freeze=True
).to(device)

text_encoder.eval()

print(
    "T5 loaded. Hidden dimension:",
    text_encoder.hidden_dim
)


# ============================================================
# 9. LOAD V2.1 MODEL
# ============================================================

print()
print("Loading V2.1 model...")

model = GeometryRoomDiffusion(
    cfg,
    text_dim=text_encoder.hidden_dim
).to(device)


checkpoint = torch.load(
    "models/epoch_20.pt",
    map_location=device,
    weights_only=False
)

model.load_state_dict(
    checkpoint["model"],
    strict=True
)

model.eval()

print(
    "V2.1 checkpoint loaded. Epoch index:",
    checkpoint.get("epoch")
)


# ============================================================
# 10. MOVE INPUTS TO DEVICE
# ============================================================

semantic_layout = semantic_layout.to(device)
room_mask = room_mask.to(device)


# ============================================================
# 11. TEXT ENCODING
# ============================================================

print()
print("Encoding natural-language request...")

with torch.no_grad():

    text_emb, text_mask = text_encoder(
        [USER_REQUEST],
        device
    )

print(
    "Text embedding shape:",
    tuple(text_emb.shape)
)

print(
    "Text mask shape:",
    tuple(text_mask.shape)
)


# ============================================================
# 12. RUN FROZEN FINAL GEOMETRY PIPELINE
# ============================================================

print()
print("Running trained V2.1 refinement...")

with torch.no_grad():

    geometry_result = generate_final_geometry(
        model=model,
        layout_init=semantic_layout,
        text_emb=text_emb,
        text_mask=text_mask,
        room_mask=room_mask,
        inference_t=25,
        min_room_size=0.02,
        connectivity_threshold=0.02
    )


final_geometry = geometry_result["final_geometry"]


# ============================================================
# 13. VALIDATION
# ============================================================

print()
print("=" * 65)
print("V2.1 TRAINED REFINEMENT RESULT")
print("=" * 65)

print(
    "Final geometry shape:",
    tuple(final_geometry.shape)
)

print(
    "Finite:",
    bool(torch.isfinite(final_geometry).all())
)

print(
    "Active rooms:",
    int(room_mask.sum().item())
)


# ============================================================
# 14. PRINT REFINED ROOM GEOMETRY
# ============================================================

print()
print("REFINED ROOM GEOMETRY")
print("-" * 65)

for slot, room in slot_to_room.items():

    geometry = final_geometry[0, slot, :4].detach().cpu()

    print(
        f"{slot:2d} "
        f"{room['id']:12s} "
        f"{room['type']:12s} "
        f"cx={geometry[0].item():.4f} "
        f"cy={geometry[1].item():.4f} "
        f"w={geometry[2].item():.4f} "
        f"h={geometry[3].item():.4f}"
    )


# ============================================================
# 15. CHECK SEMANTICS PRESERVED
# ============================================================

semantic_before = semantic_layout[:, :, 4:]
semantic_after = final_geometry[:, :, 4:]

semantic_difference = (
    semantic_before - semantic_after
).abs().max().item()

print()
print(
    "Maximum semantic change:",
    semantic_difference
)


# ============================================================
# 16. CHECK GEOMETRY ACTUALLY CHANGED
# ============================================================

active = room_mask.bool().unsqueeze(-1)

geometry_change = (
    final_geometry[:, :, :4]
    - semantic_layout[:, :, :4]
).abs()

active_geometry_change = (
    geometry_change
    * active
).sum().item() / (
    active.sum().item() * 4
)

print(
    "Mean absolute geometry change:",
    active_geometry_change
)


# ============================================================
# FINAL STATUS
# ============================================================

print()
print("=" * 65)

if (
    torch.isfinite(final_geometry).all()
    and semantic_difference < 1e-6
):

    print("TRAINED V2.1 LOCAL INFERENCE: PASS")

else:

    print("TRAINED V2.1 LOCAL INFERENCE: CHECK REQUIRED")

print("=" * 65)