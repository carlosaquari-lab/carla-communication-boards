from __future__ import annotations

import os

from PIL import Image, ImageDraw, ImageFont, ImageTk

from app import config
from app.i18n import tr


def _safe_color(value: str | None, fallback: str) -> str:
    text = str(value or "").strip()
    if len(text) == 7 and text.startswith("#"):
        return text
    return fallback


def _hotspot_font(size: int):
    try:
        size = max(8, min(int(size), 32))
    except Exception:
        size = 16
    for name in ("DejaVuSans-Bold.ttf", "Arial.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            pass
    return ImageFont.load_default()


class SceneImageViewService:
    """Handles scene image preview loading, scaling and hotspot overlay rendering."""

    @staticmethod
    def hotspots_overlap(first, second) -> bool:
        if first is None or second is None:
            return False
        first_left = float(getattr(first, "x", 0.0))
        first_top = float(getattr(first, "y", 0.0))
        first_right = first_left + float(getattr(first, "width", 0.0))
        first_bottom = first_top + float(getattr(first, "height", 0.0))
        second_left = float(getattr(second, "x", 0.0))
        second_top = float(getattr(second, "y", 0.0))
        second_right = second_left + float(getattr(second, "width", 0.0))
        second_bottom = second_top + float(getattr(second, "height", 0.0))
        overlap_width = min(first_right, second_right) - max(first_left, second_left)
        overlap_height = min(first_bottom, second_bottom) - max(first_top, second_top)
        return overlap_width > 1e-9 and overlap_height > 1e-9

    @classmethod
    def overlaps_any(cls, hotspot, hotspots) -> bool:
        hotspot_id = str(getattr(hotspot, "id", "") or "")
        return any(
            item is not hotspot
            and (not hotspot_id or str(getattr(item, "id", "") or "") != hotspot_id)
            and cls.hotspots_overlap(hotspot, item)
            for item in list(hotspots or [])
        )

    def load_original(self, background_image: str | None):
        if background_image and os.path.exists(background_image):
            try:
                return Image.open(background_image).convert("RGBA")
            except Exception:
                return None
        return None

    def hotspot_hit_test(self, hotspots, render_info: dict | None, event_x: int, event_y: int):
        if not render_info:
            return None
        image_x = int(render_info.get("image_x", 0))
        image_y = int(render_info.get("image_y", 0))
        display_w = int(render_info.get("display_width", 0))
        display_h = int(render_info.get("display_height", 0))
        if display_w <= 0 or display_h <= 0:
            return None
        local_x = event_x - image_x
        local_y = event_y - image_y
        if local_x < 0 or local_y < 0 or local_x > display_w or local_y > display_h:
            return None
        for hotspot in reversed(list(hotspots or [])):
            left = int(float(getattr(hotspot, "x", 0.0)) * display_w)
            top = int(float(getattr(hotspot, "y", 0.0)) * display_h)
            width = int(float(getattr(hotspot, "width", 0.0)) * display_w)
            height = int(float(getattr(hotspot, "height", 0.0)) * display_h)
            if left <= local_x <= left + width and top <= local_y <= top + height:
                return hotspot
        return None

    def hotspot_rect_px(self, hotspot, render_info: dict | None):
        if not render_info:
            return None
        display_w = int(render_info.get("display_width", 0))
        display_h = int(render_info.get("display_height", 0))
        if display_w <= 0 or display_h <= 0:
            return None
        left = int(float(getattr(hotspot, "x", 0.0)) * display_w)
        top = int(float(getattr(hotspot, "y", 0.0)) * display_h)
        width = max(18, int(float(getattr(hotspot, "width", 0.0)) * display_w))
        height = max(18, int(float(getattr(hotspot, "height", 0.0)) * display_h))
        return left, top, width, height

    def hotspot_handle_hit_test(self, hotspot, render_info: dict | None, event_x: int, event_y: int):
        if not render_info or hotspot is None:
            return None
        image_x = int(render_info.get("image_x", 0))
        image_y = int(render_info.get("image_y", 0))
        rect = self.hotspot_rect_px(hotspot, render_info)
        if rect is None:
            return None
        left, top, width, height = rect
        right = left + width
        bottom = top + height
        local_x = event_x - image_x
        local_y = event_y - image_y
        hs = 8
        handles = {
            "nw": (left, top),
            "ne": (right, top),
            "sw": (left, bottom),
            "se": (right, bottom),
        }
        for name, (hx, hy) in handles.items():
            if abs(local_x - hx) <= hs and abs(local_y - hy) <= hs:
                return name
        return None

    def _overlay_hotspots(self, image: Image.Image, scene, current_mode: str, preview_rect: dict | None = None, selected_hotspot_id: str = "", active_hotspot_id: str = "", show_hotspots: bool = True, show_captions: bool = False) -> Image.Image:
        draw = ImageDraw.Draw(image, "RGBA")
        disp_w, disp_h = image.size
        if show_hotspots or active_hotspot_id:
            visible_hotspots = []
            for hotspot in list(getattr(scene, "hotspots", []) or []):
                # In Design mode all hotspots are drawn so the therapist can edit them.
                # In User mode only hotspots marked as visible for the user are drawn.
                is_active = active_hotspot_id and str(getattr(hotspot, "id", "")) == str(active_hotspot_id)
                visible = current_mode == "design" or (bool(getattr(hotspot, "visible_in_design", True)) and (show_hotspots or is_active))
                if not visible:
                    continue
                left = int(float(getattr(hotspot, "x", 0.0)) * disp_w)
                top = int(float(getattr(hotspot, "y", 0.0)) * disp_h)
                width = max(18, int(float(getattr(hotspot, "width", 0.0)) * disp_w))
                height = max(18, int(float(getattr(hotspot, "height", 0.0)) * disp_h))
                right = min(disp_w - 1, left + width)
                bottom = min(disp_h - 1, top + height)
                visible_hotspots.append((hotspot, left, top, right, bottom))

            if current_mode == "design":
                for index, (_, left, top, right, bottom) in enumerate(visible_hotspots):
                    for _, other_left, other_top, other_right, other_bottom in visible_hotspots[index + 1:]:
                        overlap = (
                            max(left, other_left),
                            max(top, other_top),
                            min(right, other_right),
                            min(bottom, other_bottom),
                        )
                        if overlap[0] < overlap[2] and overlap[1] < overlap[3]:
                            draw.rectangle(overlap, fill=(245, 166, 35, 48), outline=(196, 112, 0, 190), width=2)

            selected_rect = None
            for hotspot, left, top, right, bottom in visible_hotspots:
                is_selected = selected_hotspot_id and str(getattr(hotspot, "id", "")) == str(selected_hotspot_id)
                outline = (44, 123, 229, 255) if not is_selected else (22, 86, 191, 255)
                if show_hotspots:
                    draw.rounded_rectangle((left, top, right, bottom), radius=10, outline=outline, width=5 if is_selected else 3)
                if current_mode == "design" and is_selected:
                    selected_rect = (left, top, right, bottom)

                label_text = str(getattr(hotspot, "label", "") or getattr(hotspot, "text", "") or "").strip().upper()
                is_active = active_hotspot_id and str(getattr(hotspot, "id", "")) == str(active_hotspot_id)
                show_label = (
                    current_mode == "design" and (bool(show_captions) or bool(is_selected))
                ) or (
                    current_mode == "user" and bool(is_active)
                )
                if label_text and show_label:
                    font_size = getattr(hotspot, "label_font_size", 16)
                    font = _hotspot_font(font_size)
                    bg_color = _safe_color(getattr(hotspot, "label_bg_color", "#FFFFFF"), "#FFFFFF")
                    fg_color = _safe_color(getattr(hotspot, "label_fg_color", "#000000"), "#000000")
                    text_bbox = draw.textbbox((0, 0), label_text, font=font)
                    text_w = max(1, text_bbox[2] - text_bbox[0])
                    text_h = max(1, text_bbox[3] - text_bbox[1])
                    pad_x, pad_y = 7, 3
                    max_box_w = max(28, disp_w - 4)
                    while text_w + 2 * pad_x > max_box_w and font_size > 8:
                        font_size -= 1
                        font = _hotspot_font(font_size)
                        text_bbox = draw.textbbox((0, 0), label_text, font=font)
                        text_w = max(1, text_bbox[2] - text_bbox[0])
                        text_h = max(1, text_bbox[3] - text_bbox[1])
                    box_w = min(text_w + 2 * pad_x, max_box_w)
                    box_h = text_h + 2 * pad_y
                    centered_left = max(2, min(disp_w - box_w - 2, left + ((right - left) - box_w) // 2))
                    below_top = bottom + 2
                    above_top = max(2, top - box_h - 2)
                    box_left = centered_left
                    box_top = below_top if below_top + box_h <= disp_h - 2 else above_top
                    box_bottom = box_top + box_h
                    outline_color = (22, 86, 191, 255) if is_selected else (44, 123, 229, 255)
                    draw.rounded_rectangle(
                        (box_left, box_top, box_left + box_w, box_bottom),
                        radius=5,
                        fill=bg_color,
                        outline=outline_color,
                        width=2,
                    )
                    draw.text(
                        (box_left + box_w / 2, box_top + box_h / 2),
                        label_text,
                        fill=fg_color,
                        font=font,
                        anchor="mm",
                    )

            if selected_rect is not None:
                left, top, right, bottom = selected_rect
                draw.rounded_rectangle((left, top, right, bottom), radius=10, outline=(22, 86, 191, 255), width=5)
                handle_r = 6
                for hx, hy in ((left, top), (right, top), (left, bottom), (right, bottom)):
                    draw.ellipse((hx-handle_r, hy-handle_r, hx+handle_r, hy+handle_r), outline=(22, 86, 191, 255), width=3, fill=(255,255,255,255))
        if preview_rect:
            left = int(float(preview_rect.get("x", 0.0)) * disp_w)
            top = int(float(preview_rect.get("y", 0.0)) * disp_h)
            width = max(8, int(float(preview_rect.get("width", 0.0)) * disp_w))
            height = max(8, int(float(preview_rect.get("height", 0.0)) * disp_h))
            right = min(disp_w - 1, left + width)
            bottom = min(disp_h - 1, top + height)
            draw.rounded_rectangle((left, top, right, bottom), radius=10, outline=(44, 123, 229, 255), width=2)
        return image

    def render(self, scene, current_mode: str, label, current_original=None, preview_rect: dict | None = None, selected_hotspot_id: str = "", active_hotspot_id: str = "", show_hotspots: bool = True, show_captions: bool = False):
        scene_original = self.load_original(getattr(scene, "background_image", None))
        width = max(min(label.winfo_width(), config.MAX_SCENE_IMAGE_DISPLAY[0]), 220)
        height = max(min(label.winfo_height(), config.MAX_SCENE_IMAGE_DISPLAY[1]), 220)

        if scene_original is None:
            if current_mode == "design":
                # Sara 0.1.28: v0.1.18 base + large grey central plus.
                # The plus is part of the placeholder image, not a Tk overlay.
                placeholder = Image.new("RGBA", (width, height), (242, 242, 242, 255))
                draw = ImageDraw.Draw(placeholder, "RGBA")
                msg = tr("scene_no_image_click")
                plus_size = 92
                plus_w = plus_h = plus_size
                plus_x = (width - plus_w) // 2
                plus_y = max(18, (height // 2) - plus_h - 6)
                icon_path = config.ASSETS_ICONS_DIR / "hotspot_add.png"
                pasted = False
                try:
                    if icon_path.exists():
                        plus_icon = Image.open(str(icon_path)).convert("RGBA")
                        plus_icon.thumbnail((plus_size, plus_size), Image.LANCZOS)
                        px = plus_icon.load()
                        for yy in range(plus_icon.height):
                            for xx in range(plus_icon.width):
                                r, g, b, a = px[xx, yy]
                                if a == 0:
                                    continue
                                if max(r, g, b) > 100:
                                    px[xx, yy] = (170, 170, 170, a)
                                elif max(r, g, b) > 25 and abs(r - g) + abs(g - b) > 20:
                                    px[xx, yy] = (90, 90, 90, a)
                        plus_w, plus_h = plus_icon.width, plus_icon.height
                        plus_x = (width - plus_w) // 2
                        plus_y = max(18, (height // 2) - plus_h - 6)
                        placeholder.paste(plus_icon, (plus_x, plus_y), plus_icon)
                        pasted = True
                except Exception:
                    pasted = False
                if not pasted:
                    cx = width // 2
                    cy = max(18 + plus_size // 2, (height // 2) - 6)
                    half_arm = plus_size // 3
                    line_w = max(8, plus_size // 9)
                    draw.ellipse((cx - plus_size//2, cy - plus_size//2, cx + plus_size//2, cy + plus_size//2), fill=(170,170,170,255))
                    draw.line((cx - half_arm, cy, cx + half_arm, cy), fill=(0,0,0,255), width=line_w)
                    draw.line((cx, cy - half_arm, cx, cy + half_arm), fill=(0,0,0,255), width=line_w)
                    plus_x = cx - plus_size // 2
                    plus_y = cy - plus_size // 2
                    plus_w = plus_h = plus_size

                try:
                    font = ImageFont.truetype("Arial.ttf", 11)
                    font_bold = ImageFont.truetype("Arial.ttf", 12)
                except Exception:
                    font = ImageFont.load_default()
                    font_bold = font
                lines = [line for line in msg.split("\n") if line.strip()]
                total_h = 0
                metrics = []
                for i, line in enumerate(lines):
                    f = font_bold if i == 0 else font
                    bbox = draw.textbbox((0, 0), line, font=f)
                    line_h = bbox[3] - bbox[1]
                    metrics.append((line, f, bbox, line_h))
                    total_h += line_h + 4
                y = plus_y + plus_h + 12
                if y + total_h > height - 14:
                    y = max(14, height - total_h - 14)
                text_top = y
                for line, f, bbox, line_h in metrics:
                    tx = (width - (bbox[2] - bbox[0])) // 2
                    draw.text((tx, y), line, fill=(25, 25, 25, 255), font=f)
                    y += line_h + 4
                scene_photo = ImageTk.PhotoImage(placeholder)
                label.configure(image=scene_photo, text="")
                render_info = {
                    "label_width": width,
                    "label_height": height,
                    "display_width": width,
                    "display_height": height,
                    "image_x": 0,
                    "image_y": 0,
                    "no_scene_image": True,
                    "empty_plus_size": plus_size,
                    "empty_plus_rect": (plus_x, plus_y, plus_w, plus_h),
                    "empty_text_rect": (0, text_top, width, max(0, y - text_top)),
                }
                return None, scene_photo, render_info
            msg = tr("scene_no_image")
            label.configure(image="", text=msg)
            return None, None, None

        image = scene_original.copy()
        image.thumbnail((max(width - 12, 120), max(height - 12, 120)), Image.LANCZOS)
        image = self._overlay_hotspots(
            image,
            scene,
            current_mode,
            preview_rect=preview_rect,
            selected_hotspot_id=(selected_hotspot_id or active_hotspot_id),
            active_hotspot_id=active_hotspot_id,
            show_hotspots=show_hotspots,
            show_captions=show_captions,
        )
        scene_photo = ImageTk.PhotoImage(image)
        label.configure(image=scene_photo, text="")
        render_info = {
            "label_width": width,
            "label_height": height,
            "display_width": image.width,
            "display_height": image.height,
            "image_x": max(0, (width - image.width) // 2),
            "image_y": max(0, (height - image.height) // 2),
        }
        return scene_original, scene_photo, render_info
