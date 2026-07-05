from __future__ import annotations

from app import config


class UIStateService:
    """Keeps view state updates out of the main tkinter window class."""

    def __init__(self, controller):
        self.controller = controller

    def build_header_state(self, users_manager, research) -> dict:
        status = self.controller.project_status(
            current_user=users_manager.get_current_user_name() or "—",
            research_enabled=research.research_enabled,
        )
        return {
            "project": status["project"],
            "scene_title": "",
            "scene": status["scene"],
            "mode": status["mode"],
            "grid": status["grid"],
            "user": status["user"],
            "research": status["research"],
        }

    def refresh_scene_controls(self, scene_controls, project, current_scene_index: int, current_mode: str) -> None:
        scene_controls.set_scene_values(self.controller.scene_selector_values(), current_scene_index)
        scene_controls.set_grid_value(f"{project.grid_rows}x{project.grid_cols}")
        scene_controls.set_visible(True)
        scene_controls.set_design_mode(current_mode == "design")
        current_scene = project.scenes[current_scene_index]
        scene_controls.set_mode_context(
            current_mode == "design",
            len(project.scenes),
            bool(getattr(current_scene, "scene_audio", "")),
        )

    def update_navigation_buttons(self, prev_button, next_button, current_scene_index: int, total_scenes: int) -> None:
        if current_scene_index == 0:
            prev_button.state(["disabled"])
        else:
            prev_button.state(["!disabled"])

        if current_scene_index >= total_scenes - 1:
            next_button.state(["disabled"])
        else:
            next_button.state(["!disabled"])

    def resize_main_panel(
        self,
        main,
        left_panel,
        right_panel,
        scene_controls,
        thumbnail_bar,
        scene_image_frame,
        render_scene_image,
        render_scene_thumbnails,
        thumbnail_bar_visible: bool = True,
        reserve_thumbnail_space: bool | None = None,
    ) -> None:
        total_w = max(main.winfo_width(), 900)
        total_h = max(main.winfo_height(), 620)
        left_w = int(total_w * (config.LEFT_PANEL_WEIGHT / (config.LEFT_PANEL_WEIGHT + config.RIGHT_PANEL_WEIGHT)))
        left_w = max(config.MIN_LEFT_PANEL_WIDTH, min(config.MAX_LEFT_PANEL_WIDTH, left_w))
        right_w = max(340, total_w - left_w - 12)

        controls_h = max(scene_controls.winfo_reqheight(), scene_controls.layout_height_hint())
        reserve_thumbnail_space = thumbnail_bar_visible if reserve_thumbnail_space is None else reserve_thumbnail_space
        thumbnail_h = 96 if reserve_thumbnail_space else 0
        spacing_h = 12 if reserve_thumbnail_space else 6
        image_h = max(260, total_h - controls_h - thumbnail_h - spacing_h)

        left_panel.configure(width=left_w)
        right_panel.configure(width=right_w)
        if thumbnail_bar_visible:
            thumbnail_bar.configure(width=total_w, height=thumbnail_h)
            render_scene_thumbnails()
        scene_image_frame.configure(height=image_h)
        render_scene_image()
