import torch
import yaml

from models.diffusion_v21 import GeometryRoomDiffusion


# -------------------------------------------------
# 1. Load configuration
# -------------------------------------------------

CONFIG_PATH = "configs/colab_config_v21.yaml"
CHECKPOINT_PATH = "models/epoch_20.pt"

with open(CONFIG_PATH, "r") as f:
    cfg = yaml.safe_load(f)

print("Configuration loaded")


# -------------------------------------------------
# 2. Device
# -------------------------------------------------

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

print("Device:", device)


# -------------------------------------------------
# 3. Create V2.1 model
# -------------------------------------------------

# T5-base hidden dimension used during training
TEXT_DIM = 768

model = GeometryRoomDiffusion(
    cfg=cfg,
    text_dim=TEXT_DIM
).to(device)

print("Model architecture created")


# -------------------------------------------------
# 4. Load checkpoint
# -------------------------------------------------

checkpoint = torch.load(
    CHECKPOINT_PATH,
    map_location=device,
    weights_only=False
)

model.load_state_dict(
    checkpoint["model"],
    strict=True
)

model.eval()


# -------------------------------------------------
# 5. Information
# -------------------------------------------------

total_params = sum(
    p.numel() for p in model.parameters()
)

print()
print("=" * 50)
print("HOUSE PLAN MODEL LOADED SUCCESSFULLY")
print("=" * 50)

print("Version:", checkpoint.get("version"))
print("Saved epoch index:", checkpoint.get("epoch"))
print("Parameters:", f"{total_params:,}")
print("Device:", device)
print("Max rooms:", cfg["data"]["max_rooms"])
print("Diffusion timesteps:", cfg["diffusion"]["timesteps"])
print("Max refinement t:", model.max_refinement_t)

print("=" * 50)