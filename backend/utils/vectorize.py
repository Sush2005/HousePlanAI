"""
Turn a T2D floor plan RGB image into a list of room bounding boxes + type labels.

T2D ships rendered floor plan images with distinct fill colors per room category
(this is the same convention RPlan-derived datasets use, and it's what T2D was
built on top of). We exploit that: cluster pixels by color, take connected
components per color as candidate rooms, and filter tiny noise blobs.

This is a classical-CV approximation, not ground truth — expect to tune the
color map and area thresholds against your actual downloaded T2D images. The
approach mirrors the OpenCV contour pipeline already used for the Indian floor
plan JSON extraction, just swapped to T2D's rendering convention.
"""
from __future__ import annotations

import cv2
import numpy as np
from dataclasses import dataclass
from typing import List, Tuple


@dataclass
class RoomBox:
    room_type: str
    center_x: float   # normalized [0, 1]
    center_y: float
    width: float       # normalized [0, 1]
    height: float
    angle: float        # radians, 0 for axis-aligned boxes (T2D plans are ~axis-aligned)


# Approximate RGB fill colors used in RPlan-style renderings. Verify / recalibrate
# these against a handful of actual T2D images before trusting the pipeline —
# print unique colors from a sample image first (see `inspect_palette` below).
DEFAULT_COLOR_MAP: dict[Tuple[int, int, int], str] = {
    (255, 224, 128): "LivingRoom",
    (128, 192, 255): "MasterRoom",
    (255, 160, 160): "Kitchen",
    (160, 255, 160): "Bathroom",
    (200, 160, 255): "Bedroom",
    (255, 255, 160): "Balcony",
    (160, 255, 255): "DiningRoom",
    (192, 192, 192): "Storage",
    (224, 224, 224): "Hallway",
}

MIN_ROOM_AREA_FRAC = 0.005  # ignore connected components smaller than 0.5% of image area


def inspect_palette(image_path: str, top_k: int = 20) -> List[Tuple[Tuple[int, int, int], int]]:
    """Utility: print the most common colors in an image, to help calibrate
    DEFAULT_COLOR_MAP against your actual downloaded T2D renderings."""
    img = cv2.imread(image_path)
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    pixels = img.reshape(-1, 3)
    colors, counts = np.unique(pixels, axis=0, return_counts=True)
    order = np.argsort(-counts)[:top_k]
    return [(tuple(colors[i]), int(counts[i])) for i in order]


def _closest_color(pixel: np.ndarray, palette: dict) -> str | None:
    best_type, best_dist = None, float("inf")
    for rgb, room_type in palette.items():
        dist = np.sum((np.array(rgb) - pixel) ** 2)
        if dist < best_dist:
            best_dist, best_type = dist, room_type
    return best_type if best_dist < 4000 else None  # reject if nothing close enough


def vectorize_floorplan(
    image_path: str,
    color_map: dict = None,
    min_area_frac: float = MIN_ROOM_AREA_FRAC,
) -> List[RoomBox]:
    """Extract RoomBox list from a single T2D floor plan image."""
    color_map = color_map or DEFAULT_COLOR_MAP
    img = cv2.imread(image_path)
    if img is None:
        raise FileNotFoundError(image_path)
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    h, w = img.shape[:2]
    min_area = min_area_frac * h * w

    rooms: List[RoomBox] = []
    # Cluster image into a small palette via k-means to denoise anti-aliased edges,
    # then match each cluster center to the nearest known room color.
    z = img.reshape(-1, 3).astype(np.float32)
    k = min(12, len(color_map) + 2)
    _, labels, centers = cv2.kmeans(
        z, k, None,
        (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0),
        3, cv2.KMEANS_PP_CENTERS,
    )
    label_img = labels.reshape(h, w)

    for cluster_id, center in enumerate(centers):
        room_type = _closest_color(center, color_map)
        if room_type is None:
            continue
        mask = (label_img == cluster_id).astype(np.uint8) * 255
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < min_area:
                continue
            x, y, bw, bh = cv2.boundingRect(cnt)
            rooms.append(RoomBox(
                room_type=room_type,
                center_x=(x + bw / 2) / w,
                center_y=(y + bh / 2) / h,
                width=bw / w,
                height=bh / h,
                angle=0.0,
            ))
    return rooms
