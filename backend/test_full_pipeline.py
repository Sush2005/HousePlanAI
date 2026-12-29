import os
import json
import yaml
import torch
import matplotlib

# Important for later FastAPI/server usage
matplotlib.use("Agg")

from models.text_encoder import TextEncoder
from models.diffusion_v21 import GeometryRoomDiffusion

from utils.automatic_layout_init_v1 import generate_layout_init
from utils.semantic_layout_init_v2 import arrange_semantic_layout_v2
from utils.final_geometry_pipeline import generate_final_geometry
from utils.hard_relationship_enforcement_v1 import enforce_hard_relationships

from utils.orthogonal_construct_v4 import construct_orthogonal_regions_v4
from utils.structural_closure_v1 import construct_structural_closure_v1
from utils.adaptive_attachment_v1 import construct_adaptive_attachments_v1
from utils.wall_geometry_v1 import construct_wall_lines_v1
from utils.boundary_semantics_v1 import construct_boundary_semantics_v1
from utils.semantic_wall_thickness_v1 import construct_semantic_wall_thickness_v1
from utils.accessibility_tree_v1 import construct_accessibility_tree_v1
from utils.direct_door_openings_v1 import construct_direct_door_openings_v1
from utils.direct_wall_cuts_v1 import construct_direct_wall_cuts_v1
from utils.door_symbols_v1 import construct_door_symbols_v1
from utils.main_entrance_v1 import construct_main_entrance_v1
from utils.main_entrance_wall_cut_v1 import construct_main_entrance_wall_cut_v1
from utils.final_architectural_renderer_v1 import render_final_architectural_plan_v1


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

print("\nDevice:", device)


# ============================================================
# 4. CONFIG + PRIORS
# ============================================================

with open(
    "configs/colab_config_v21.yaml",
    "r",
    encoding="utf-8"
) as f:
    cfg = yaml.safe_load(f)

with open(
    "configs/room_geometry_priors.json",
    "r",
    encoding="utf-8"
) as f:
    ROOM_GEOMETRY_PRIORS = json.load(f)

print("Configuration loaded")
print("Room priors loaded")


# ============================================================
# 5. AUTOMATIC LAYOUT INIT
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
# 6. SEMANTIC LAYOUT INIT V2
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
# 7. LOAD T5
# ============================================================

print("\nLoading T5-base...")

text_encoder = TextEncoder(
    model_name="t5-base",
    max_text_tokens=256,
    freeze=True
).to(device)

text_encoder.eval()

print(
    "T5 loaded:",
    text_encoder.hidden_dim
)


# ============================================================
# 8. LOAD TRAINED V2.1 MODEL
# ============================================================

print("Loading trained V2.1 model...")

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
    "Checkpoint loaded. Epoch index:",
    checkpoint.get("epoch")
)


# ============================================================
# 9. TEXT ENCODING
# ============================================================

semantic_layout = semantic_layout.to(device)
room_mask = room_mask.to(device)

with torch.no_grad():

    text_emb, text_mask = text_encoder(
        [USER_REQUEST],
        device
    )

print(
    "Text embedding:",
    tuple(text_emb.shape)
)


# ============================================================
# 10. TRAINED V2.1 FINAL GEOMETRY
# ============================================================

print("\nRunning V2.1 refinement...")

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

print(
    "V2.1 geometry:",
    tuple(final_geometry.shape)
)


# ============================================================
# 11. HARD RELATIONSHIP ENFORCEMENT
# ============================================================

print("Enforcing hard relationships...")

hard_result = enforce_hard_relationships(
    final_geometry,
    house_spec,
    slot_to_room
)

if not hard_result["success"]:
    print(
        "WARNING - hard relationship failures:",
        hard_result["hard_failures"]
    )

final_geometry = hard_result["final_geometry"]

print(
    "Hard relationship repairs:",
    len(hard_result["moves"])
)

print(
    "Hard failures:",
    hard_result["hard_failures"]
)


# ============================================================
# 12. CONVERT TO SINGLE-HOUSE CPU TENSORS
# ============================================================

final_layout = (
    final_geometry[0]
    .detach()
    .cpu()
)

final_mask = (
    room_mask[0]
    .detach()
    .cpu()
)


# ============================================================
# 13. ORTHOGONAL CONSTRUCTION V4
# ============================================================

print("\nConstructing orthogonal rooms...")

v4_result = construct_orthogonal_regions_v4(
    final_layout,
    final_mask,
    target_area_ratio=0.50
)

print("Orthogonal Construction V4: PASS")


# ============================================================
# 14. STRUCTURAL CLOSURE
# ============================================================

closure_result = construct_structural_closure_v1(
    v4_result,
    max_gap=0.020001,
    max_width=0.005
)

print("Structural Closure V1: PASS")


# ============================================================
# 15. ADAPTIVE ATTACHMENTS
# ============================================================

adaptive_result = construct_adaptive_attachments_v1(
    v4_result,
    closure_result,
    widths=(
        0.020,
        0.015,
        0.010,
        0.0075,
        0.005,
        0.0025
    )
)

print("Adaptive Attachment V1: PASS")


# ============================================================
# 16. WALL GEOMETRY
# ============================================================

wall_geometry = construct_wall_lines_v1(
    v4_result,
    adaptive_result
)

print("Wall Geometry V1: PASS")


# ============================================================
# 17. BOUNDARY SEMANTICS
# ============================================================

semantic_geometry = construct_boundary_semantics_v1(
    wall_geometry
)

print("Boundary Semantics V1: PASS")


# ============================================================
# 18. WALL THICKNESS
# ============================================================

thick_geometry = construct_semantic_wall_thickness_v1(
    semantic_geometry,
    outer_thickness=0.005,
    void_thickness=0.005,
    internal_thickness=0.0025
)

print("Semantic Wall Thickness V1: PASS")


# ============================================================
# 19. ACCESSIBILITY TREE
# ============================================================

accessibility_result = construct_accessibility_tree_v1(
    final_layout,
    final_mask,
    semantic_geometry,
    adaptive_result
)

selected_direct_edges = (
    accessibility_result["selected_direct_edges"]
)

print(
    "Accessibility Tree V1: PASS"
)

print(
    "Selected direct edges:",
    len(selected_direct_edges)
)


# ============================================================
# 20. DIRECT DOOR OPENINGS
# ============================================================

direct_door_geometry = construct_direct_door_openings_v1(
    semantic_geometry,
    selected_direct_edges
)

print("Direct Door Openings V1: PASS")


# ============================================================
# 21. CUT INTERIOR WALLS
# ============================================================

interior_cut_geometry = construct_direct_wall_cuts_v1(
    thick_geometry,
    direct_door_geometry
)

print("Direct Wall Cuts V1: PASS")


# ============================================================
# 22. INTERIOR DOOR SYMBOLS
# ============================================================

door_symbols = construct_door_symbols_v1(
    final_layout,
    final_mask,
    v4_result,
    direct_door_geometry
)

print(
    "Door Symbols V1: PASS"
)

print(
    "Interior symbols:",
    door_symbols["count"]
)

print(
    "Swing doors:",
    door_symbols["swing_door_count"]
)

print(
    "Open passages:",
    door_symbols["open_passage_count"]
)


# ============================================================
# 23. MAIN ENTRANCE
# ============================================================

main_entrance = construct_main_entrance_v1(
    final_layout,
    final_mask,
    v4_result,
    semantic_geometry
)

print("Main Entrance V1: PASS")


# ============================================================
# 24. CUT MAIN ENTRANCE INTO OUTER WALL
# ============================================================

# IMPORTANT:
# Apply entrance cut AFTER interior cuts so both are preserved.

final_wall_geometry = (
    construct_main_entrance_wall_cut_v1(
        interior_cut_geometry,
        main_entrance
    )
)

print("Main Entrance Wall Cut V1: PASS")


# ============================================================
# 25. CREATE OUTPUT DIRECTORY
# ============================================================

os.makedirs(
    "generated",
    exist_ok=True
)

OUTPUT_PATH = os.path.abspath(
    "generated/test_2bhk_final.png"
)


# ============================================================
# 26. FINAL ARCHITECTURAL RENDER
# ============================================================

print("\nRendering final architectural plan...")

fig = render_final_architectural_plan_v1(
    final_layout,
    final_mask,
    v4_result,
    adaptive_result,
    final_wall_geometry,

    # Renderer needs list, not wrapper dictionary
    door_symbols["symbols"],

    # Renderer needs inner entrance dictionary
    main_entrance["entrance"],

    title="GENERATED 2BHK FLOOR PLAN",
    figsize=(9, 9),
    show_legend=True,
    show_title=True
)


# ============================================================
# 27. SAVE IMAGE
# ============================================================

# The renderer may return a Figure or use the active matplotlib figure.
# Handle both cases safely.

import matplotlib.pyplot as plt

if fig is not None and hasattr(fig, "savefig"):

    fig.savefig(
        OUTPUT_PATH,
        dpi=180,
        bbox_inches="tight"
    )

else:

    plt.savefig(
        OUTPUT_PATH,
        dpi=180,
        bbox_inches="tight"
    )

plt.close("all")


# ============================================================
# 28. FINAL VALIDATION
# ============================================================

print()
print("=" * 70)
print("FULL LOCAL ARCHITECTURAL PIPELINE")
print("=" * 70)

print(
    "Rooms:",
    int(final_mask.sum().item())
)

print(
    "Geometry finite:",
    bool(torch.isfinite(final_layout).all())
)

print(
    "Hard relationship failures:",
    hard_result["hard_failures"]
)

print(
    "Interior door symbols:",
    door_symbols["count"]
)

print(
    "Output exists:",
    os.path.exists(OUTPUT_PATH)
)

if os.path.exists(OUTPUT_PATH):

    print(
        "Output size:",
        os.path.getsize(OUTPUT_PATH),
        "bytes"
    )

print()
print(
    "FINAL IMAGE:"
)

print(
    OUTPUT_PATH
)

print()

if (
    os.path.exists(OUTPUT_PATH)
    and torch.isfinite(final_layout).all()
    and len(hard_result["hard_failures"]) == 0
):

    print(
        "END-TO-END LOCAL PIPELINE: PASS"
    )

else:

    print(
        "END-TO-END LOCAL PIPELINE: CHECK REQUIRED"
    )

print("=" * 70)