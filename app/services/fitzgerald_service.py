from __future__ import annotations

from app import config
from app.models import CellData


def category_for_typology(typology: str | None) -> str:
    return config.TYPOLOGY_TO_FITZGERALD.get((typology or "none").strip(), "none")


def apply_typology_to_cell(cell: CellData) -> CellData:
    cell.fitzgerald_category = category_for_typology(cell.key_typology)
    return cell


def background_for_cell(cell: CellData) -> str:
    if cell.fitzgerald_enabled and not getattr(cell, "image_path", ""):
        return config.FITZGERALD_COLORS.get(cell.fitzgerald_category, config.FITZGERALD_COLORS["none"])
    return "white"


def border_for_cell(cell: CellData) -> tuple[str, int]:
    if cell.fitzgerald_enabled and getattr(cell, "image_path", ""):
        color = config.FITZGERALD_BORDER_COLORS.get(
            cell.fitzgerald_category,
            config.FITZGERALD_BORDER_COLORS["none"],
        )
        return color, 4
    return "#B5B5B5", 1
