import tkinter as tk
import inspect
from types import SimpleNamespace

from app.ui_main import CarlaApp


class FakeWidget:
    def __init__(self):
        self.visible = True
        self.grid_calls = []
        self.state_calls = []
        self.place_calls = []

    def grid(self, *args, **kwargs):
        self.visible = True
        self.grid_calls.append((args, kwargs))

    def grid_remove(self):
        self.visible = False

    def state(self, value):
        self.state_calls.append(value)

    def configure(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)

    def rowconfigure(self, row, **kwargs):
        self.row_config = (row, kwargs)

    def columnconfigure(self, column, **kwargs):
        self.column_config = (column, kwargs)

    def place(self, *args, **kwargs):
        self.visible = True
        self.place_calls.append((args, kwargs))

    def place_forget(self):
        self.visible = False

    def lift(self):
        pass


class FakeVar:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class FakeMenu:
    def __init__(self, entries=2):
        self.entries = entries
        self.states = {}

    def index(self, value):
        assert value == "end"
        return self.entries - 1

    def entryconfig(self, idx, state):
        self.states[idx] = state


def make_app_like(mode):
    app = object.__new__(CarlaApp)
    app.controller = SimpleNamespace(current_mode=mode)
    app.research = SimpleNamespace(research_enabled=False)
    app.user_label = FakeWidget()
    app.research_label = FakeWidget()
    app.thumbnail_toggle = FakeWidget()
    app.thumbnail_bar = FakeWidget()
    app.thumbnail_add_tile = FakeWidget()
    app.main = FakeWidget()
    app.thumbnail_bar_visible = FakeVar(True)
    app.hotspot_overlay_toggle = FakeWidget()
    app.project_status_label = FakeWidget()
    app.scene_status_label = FakeWidget()
    app.mode_status_label = FakeWidget()
    app.grid_status_label = FakeWidget()
    app.research_quick_button = FakeWidget()
    app.mode_quick_button = FakeWidget()
    app.professional_annotation_bar = FakeWidget()
    app.professional_annotation_buttons = {
        "communicative_turn": FakeWidget(),
        "correct_response": FakeWidget(),
        "incorrect_response": FakeWidget(),
        "undo_professional_annotation": FakeWidget(),
    }
    app.scene_image_frame = FakeWidget()
    app.right_panel = FakeWidget()
    app.output_text = FakeWidget()
    app.message_speak_button = FakeWidget()
    app.message_backspace_button = FakeWidget()
    app.message_clear_button = FakeWidget()
    app.research_menu = FakeMenu(entries=3)
    return app


def test_user_mode_hides_technical_toolbar_controls_but_keeps_mode_access():
    app = make_app_like("user")

    CarlaApp._apply_mode_visibility(app)

    assert not app.user_label.visible
    assert not app.thumbnail_toggle.visible
    assert app.thumbnail_bar.visible
    assert not app.thumbnail_add_tile.visible
    assert not app.hotspot_overlay_toggle.visible
    assert not app.project_status_label.visible
    assert not app.scene_status_label.visible
    assert not app.mode_status_label.visible
    assert not app.grid_status_label.visible
    assert not app.research_quick_button.visible
    assert app.mode_quick_button.visible
    assert app.professional_annotation_bar.visible
    assert all(button.state == tk.DISABLED for button in app.professional_annotation_buttons.values())
    assert app.scene_image_frame.visible
    assert app.right_panel.visible
    assert app.output_text.visible
    assert app.message_speak_button.visible
    assert app.message_backspace_button.visible
    assert app.message_clear_button.visible
    assert app.research_menu.states == {0: tk.DISABLED, 1: tk.DISABLED, 2: tk.DISABLED}


def test_design_mode_restores_professional_toolbar_controls():
    app = make_app_like("design")
    for widget in (
        app.user_label,
        app.thumbnail_toggle,
        app.hotspot_overlay_toggle,
        app.project_status_label,
        app.scene_status_label,
        app.mode_status_label,
        app.grid_status_label,
        app.research_quick_button,
        app.mode_quick_button,
        app.professional_annotation_bar,
    ):
        widget.visible = False

    CarlaApp._apply_mode_visibility(app)

    assert app.user_label.visible
    assert app.thumbnail_toggle.visible
    assert app.thumbnail_bar.visible
    assert app.thumbnail_add_tile.visible
    assert app.hotspot_overlay_toggle.visible
    assert app.project_status_label.visible
    assert app.scene_status_label.visible
    assert app.mode_status_label.visible
    assert app.grid_status_label.visible
    assert app.research_quick_button.visible
    assert app.mode_quick_button.visible
    assert not app.professional_annotation_bar.visible
    assert app.research_menu.states == {0: tk.NORMAL, 1: tk.NORMAL, 2: tk.NORMAL}


def test_thumbnail_navigation_bar_follows_definitive_mode_rule():
    app = make_app_like("design")

    CarlaApp._sync_thumbnail_bar_visibility(app)
    assert app.thumbnail_bar.visible
    assert app.thumbnail_bar.height == 96

    app.thumbnail_bar_visible.value = False
    CarlaApp._sync_thumbnail_bar_visibility(app)
    assert not app.thumbnail_bar.visible
    assert app.main.row_config == (0, {"minsize": 0})

    app.thumbnail_bar_visible.value = True
    app.current_mode = "user"
    CarlaApp._sync_thumbnail_bar_visibility(app)
    assert app.thumbnail_bar.visible
    assert app.thumbnail_bar.height == 96

    app.thumbnail_bar_visible.value = False
    CarlaApp._sync_thumbnail_bar_visibility(app)
    assert not app.thumbnail_bar.visible
    assert app.main.row_config == (0, {"minsize": 0})

    app.thumbnail_bar_visible.value = True
    app.current_mode = "design"
    CarlaApp._sync_thumbnail_bar_visibility(app)
    assert app.thumbnail_bar.visible
    assert app.thumbnail_bar.height == 96
    assert app.main.row_config == (0, {"minsize": 96})


def test_thumbnail_bar_contains_design_add_scene_tile_and_visible_scene_names():
    layout_source = inspect.getsource(CarlaApp._build_layout)
    render_source = inspect.getsource(CarlaApp._render_scene_thumbnails)

    assert "self.thumbnail_add_tile" in layout_source
    assert 'text="+"' in layout_source
    assert "widget.bind(\"<Button-1>\", lambda _e: self.add_scene())" in layout_source
    assert "getattr(scene, \"title\"" in render_source
    assert 'compound="top"' in render_source
    assert "column=visible_scene_count" in render_source
    assert "width=thumb_width, height=thumb_height" in render_source


def test_scene_audio_overlay_uses_proportional_asset_loader_with_fallback():
    source = inspect.getsource(CarlaApp._build_layout)

    assert '_load_plain_icon("altavoz_scene", 30, 36)' in source
    assert '_load_plain_icon("altavoz", 30, 36)' in source
    assert "relief=tk.FLAT" in source


def test_message_block_dimensions_are_not_part_of_scene_layout_changes():
    source = inspect.getsource(CarlaApp._build_layout)

    assert 'height=4' in source
    assert 'self.message_speak_button.grid(row=0, column=0' in source
    assert 'self.message_backspace_button.grid(row=0, column=1' in source
    assert 'self.message_clear_button.grid(row=0, column=2' in source


def test_professional_annotation_bar_visible_only_in_user_mode_with_research_enabled():
    app = make_app_like("user")
    app.research.research_enabled = True

    CarlaApp._refresh_professional_annotation_bar(app)

    assert app.professional_annotation_bar.visible
    assert all(button.state == tk.NORMAL for button in app.professional_annotation_buttons.values())

    app.current_mode = "design"
    CarlaApp._refresh_professional_annotation_bar(app)

    assert not app.professional_annotation_bar.visible


def test_scene_audio_overlay_is_visible_only_in_user_mode_with_audio():
    app = object.__new__(CarlaApp)
    app.scene_audio_overlay_button = FakeWidget()
    app.scene_properties_overlay_button = FakeWidget()
    app.controller = SimpleNamespace(current_mode="user", current_scene=SimpleNamespace(scene_audio="scene.wav"))

    CarlaApp._refresh_scene_audio_overlay(app)
    assert app.scene_audio_overlay_button.visible
    assert not app.scene_properties_overlay_button.visible

    app.current_scene.scene_audio = ""
    CarlaApp._refresh_scene_audio_overlay(app)
    assert not app.scene_audio_overlay_button.visible

    app.current_mode = "design"
    CarlaApp._refresh_scene_audio_overlay(app)
    assert not app.scene_audio_overlay_button.visible
    assert app.scene_properties_overlay_button.visible

    app.current_scene.scene_audio = "scene.wav"
    CarlaApp._refresh_scene_audio_overlay(app)
    assert not app.scene_audio_overlay_button.visible
    assert app.scene_properties_overlay_button.visible
    assert app.scene_properties_overlay_button.place_calls[-1][1]["y"] == -12

    app.current_mode = "user"
    CarlaApp._refresh_scene_audio_overlay(app)
    assert app.scene_audio_overlay_button.visible
    assert app.scene_audio_overlay_button.state == tk.NORMAL
    assert app.scene_audio_overlay_button.cursor == "hand2"
    assert app.scene_audio_overlay_button.place_calls[-1][1]["y"] == -12
    assert not app.scene_properties_overlay_button.visible


def test_scene_audio_overlay_without_audio_does_not_call_audio_logic():
    app = object.__new__(CarlaApp)
    app.controller = SimpleNamespace(current_scene=SimpleNamespace(scene_audio=""))
    played = []
    app.play_scene_audio = lambda: played.append(True)

    CarlaApp._handle_scene_audio_overlay(app)

    assert played == []


def test_scene_audio_overlay_with_audio_only_calls_playback():
    app = object.__new__(CarlaApp)
    app.controller = SimpleNamespace(current_scene=SimpleNamespace(scene_audio="scene.wav"))
    played = []
    app.play_scene_audio = lambda: played.append(True)

    CarlaApp._handle_scene_audio_overlay(app)

    assert played == [True]


def test_scene_image_redraw_resynchronizes_scene_overlays():
    app = object.__new__(CarlaApp)
    calls = []
    app._render_scene_image = lambda: calls.append("render")
    app._refresh_scene_audio_overlay = lambda: calls.append("overlay")

    CarlaApp._on_scene_image_configure(app)

    assert calls == ["render", "overlay"]


def test_scene_overlay_buttons_keep_separate_actions():
    source = inspect.getsource(CarlaApp._build_layout)

    assert "command=self._handle_scene_audio_overlay" in source
    assert "command=self.edit_scene" in source


def test_hotspot_tool_buttons_use_a_separate_design_rail():
    layout_source = inspect.getsource(CarlaApp._build_layout)
    build_source = inspect.getsource(CarlaApp._build_hotspot_tool_buttons)
    visibility_source = inspect.getsource(CarlaApp._refresh_hotspot_tools_visibility)

    assert "self.hotspot_tools_rail" in layout_source
    assert "self.scene_image_label.grid(row=0, column=1" in layout_source
    assert "self.hotspot_tools_rail" in build_source
    assert "btn.grid(" in build_source
    assert "self.hotspot_tools_rail.grid_remove()" in visibility_source
    assert "self.scene_image_frame.columnconfigure(0, minsize=0)" in visibility_source


def test_hotspot_tool_rail_exists_only_in_design_mode():
    app = object.__new__(CarlaApp)
    app.scene_image_frame = FakeWidget()
    app.hotspot_tools_rail = FakeWidget()
    app.controller = SimpleNamespace(current_mode="design")

    CarlaApp._refresh_hotspot_tools_visibility(app)
    assert app.hotspot_tools_rail.visible
    assert app.scene_image_frame.column_config == (0, {"minsize": 58})

    app.current_mode = "user"
    CarlaApp._refresh_hotspot_tools_visibility(app)
    assert not app.hotspot_tools_rail.visible
    assert app.scene_image_frame.column_config == (0, {"minsize": 0})


def test_entering_user_mode_starts_from_first_scene():
    app = object.__new__(CarlaApp)
    calls = []
    app.controller = SimpleNamespace(current_mode="design")
    app.controller.set_mode = lambda mode: setattr(app.controller, "current_mode", mode)
    app.scene_workflow = SimpleNamespace(go_to_scene=lambda index: calls.append(index))
    app.hotspot_edit_enabled_var = SimpleNamespace(set=lambda _value: None)
    app.hotspot_edit_mode = True
    app.hotspot_drag_start = object()
    app.hotspot_drag_state = object()
    app.hotspot_preview_rect = object()
    app.selected_hotspot_id = "hotspot"
    app.active_hotspot_id = "hotspot"
    app._active_hotspot_after_id = object()
    app._build_menu = lambda: None
    app._sync_research_context = lambda: None
    app._refresh_all = lambda: None

    CarlaApp.set_mode(app, "user")

    assert calls == [0]
    assert app.selected_hotspot_id == ""
    assert app.active_hotspot_id == ""
