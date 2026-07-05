from __future__ import annotations

from typing import Tuple

from PIL import Image

from app import config


def cell_render_preset(mode: str) -> tuple[float, float]:
    if mode == "user":
        return config.CELL_MARGIN_RATIO_USER, config.CELL_MAX_UPSCALE_USER
    return config.CELL_MARGIN_RATIO_DESIGN, config.CELL_MAX_UPSCALE_DESIGN


def fitted_image_for_cell(src: Image.Image, width: int, height: int, mode: str) -> Image.Image:
    margin_ratio, max_upscale = cell_render_preset(mode)
    avail_w = max(int(width * (1.0 - margin_ratio * 2)), 48)
    avail_h = max(int(height * (1.0 - margin_ratio * 2)), 48)
    image = src.copy()
    image.thumbnail((avail_w, avail_h), Image.LANCZOS)
    iw, ih = image.size
    upscale = min(avail_w / max(iw, 1), avail_h / max(ih, 1), max_upscale)
    if upscale > 1.03:
        new_size = (max(1, int(iw * upscale)), max(1, int(ih * upscale)))
        new_size = (min(new_size[0], avail_w), min(new_size[1], avail_h))
        image = image.resize(new_size, Image.LANCZOS)
    return image


def scene_preview_size() -> Tuple[int, int]:
    return config.MAX_SCENE_IMAGE_DISPLAY
