from pathlib import Path
from types import SimpleNamespace
import inspect

from app import config
from app.i18n import TRANSLATIONS, get_language, set_language, tr
from app.services.settings_service import SettingsService
from app.ui_dialogs import CellEditorDialog, HotspotEditorDialog, SceneEditorDialog, _BaseDialog
from app.ui.ui_scene_manager import SceneManagerPanel


def test_english_and_spanish_translation_keys_match():
    assert set(TRANSLATIONS["en"]) == set(TRANSLATIONS["es"])


def test_main_hotspot_controls_have_english_translations():
    expected = {
        "navigation_bar": "Navigation bar",
        "show_hotspots": "Show hotspots",
        "hotspot_select_first": "Select a hotspot first by right-clicking it or clicking it in edit mode.",
        "hotspot_text_to_insert": "Message / spoken text",
        "hotspot_visible_caption": "Visible label on scene",
        "hotspot_text_label_help": "Message text is inserted, spoken and logged. The visible label is shown on the scene during design.",
        "annotation_turn_button": "● Turn",
        "delete_hotspot": "Delete hotspot",
        "copy_summary": "Copy summary",
        "hotspot_overlap_error": "Hotspots cannot overlap. Adjust the position or size.",
    }
    expected["annotation_turn_button"] = "Turn"
    for key, value in expected.items():
        assert TRANSLATIONS["en"][key] == value


def test_hotspot_delete_label_is_explicit_in_both_languages():
    assert TRANSLATIONS["en"]["delete_hotspot"] == "Delete hotspot"
    assert TRANSLATIONS["es"]["delete_hotspot"] == "Eliminar hotspot"


def test_professional_annotation_labels_are_clean_in_both_languages():
    keys = (
        "annotation_turn_button",
        "annotation_adequate_button",
        "annotation_review_button",
        "annotation_undo_button",
    )

    assert [TRANSLATIONS["en"][key] for key in keys] == ["Turn", "Adequate", "Review", "Undo"]
    assert [TRANSLATIONS["es"][key] for key in keys] == ["Turno", "Adecuada", "Revisar", "Deshacer"]


def test_clean_install_without_local_settings_defaults_to_english(tmp_path, monkeypatch):
    settings_path = tmp_path / "settings.json"
    monkeypatch.setattr(config, "SETTINGS_PATH", settings_path)

    assert SettingsService.get_ui_language() == "en"
    assert not settings_path.exists()


def test_language_preference_can_be_saved_locally(tmp_path, monkeypatch):
    settings_path = tmp_path / "settings.json"
    monkeypatch.setattr(config, "SETTINGS_PATH", settings_path)

    SettingsService.set_ui_language("es")

    assert SettingsService.get_ui_language() == "es"
    assert settings_path.exists()


def test_switching_languages_does_not_leave_main_visible_texts_mixed():
    previous = get_language()
    try:
        set_language("es")
        assert tr("navigation_bar") == "Barra de navegación"
        assert tr("show_hotspots") == "Mostrar hotspots"
        assert tr("delete_hotspot") == "Eliminar hotspot"
        assert tr("copy_summary") == "Copiar resumen"

        set_language("en")
        assert tr("navigation_bar") == "Navigation bar"
        assert tr("show_hotspots") == "Show hotspots"
        assert tr("delete_hotspot") == "Delete hotspot"
        assert tr("copy_summary") == "Copy summary"
    finally:
        set_language(previous)


def test_hotspot_editor_starts_hidden_until_final_position_is_ready():
    source = inspect.getsource(HotspotEditorDialog.__init__)

    assert "start_hidden=True" in source
    assert "_show_centered_above_master(600, 700)" in source
    assert "_set_dialog_right_of_widget" not in source


def test_centered_dialog_position_is_calculated_from_master_and_kept_on_screen():
    geometries = []
    shown = []
    fake = SimpleNamespace(
        master=SimpleNamespace(
            winfo_rootx=lambda: 100,
            winfo_rooty=lambda: 80,
            winfo_width=lambda: 1200,
            winfo_height=lambda: 800,
        ),
        update_idletasks=lambda: None,
        winfo_screenwidth=lambda: 1920,
        winfo_screenheight=lambda: 1080,
        geometry=geometries.append,
        deiconify=lambda: shown.append("deiconify"),
        lift=lambda: shown.append("lift"),
        focus_force=lambda: shown.append("focus"),
    )

    _BaseDialog._show_centered_above_master(fake, 600, 680)

    assert geometries == ["600x680+400+44"]
    assert shown == ["deiconify", "lift", "focus"]


def test_scene_properties_button_accepts_graphic_icon():
    configured = {}
    panel = object.__new__(SceneManagerPanel)
    panel.scene_properties_button = SimpleNamespace(configure=lambda **kwargs: configured.update(kwargs))
    photo = object()

    SceneManagerPanel.set_scene_properties_icon(panel, photo)

    assert panel._scene_properties_icon is photo
    assert configured == {"image": photo, "text": ""}


def test_scene_audio_button_accepts_graphic_speaker_icon():
    configured = {}
    panel = object.__new__(SceneManagerPanel)
    panel.play_scene_button = SimpleNamespace(configure=lambda **kwargs: configured.update(kwargs))
    photo = object()

    SceneManagerPanel.set_scene_audio_icon(panel, photo)

    assert panel._scene_audio_icon is photo
    assert configured == {"image": photo, "text": ""}


class FakeGridWidget:
    def __init__(self):
        self.visible = True
        self.grid_calls = []

    def grid(self, *args, **kwargs):
        self.visible = True
        self.grid_calls.append((args, kwargs))

    def grid_remove(self):
        self.visible = False


def make_scene_panel_like():
    panel = object.__new__(SceneManagerPanel)
    panel.nav = FakeGridWidget()
    panel.prev_button = FakeGridWidget()
    panel.play_scene_button = FakeGridWidget()
    panel.scene_properties_button = FakeGridWidget()
    panel.next_button = FakeGridWidget()
    panel.current_scene_label = FakeGridWidget()
    panel.scene_selector = FakeGridWidget()
    panel.design_frame = FakeGridWidget()
    panel.add_button = FakeGridWidget()
    panel.duplicate_button = FakeGridWidget()
    panel.delete_button = FakeGridWidget()
    panel.cells_label = FakeGridWidget()
    panel.grid_selector = FakeGridWidget()
    panel.text_style_button = FakeGridWidget()
    panel.storyboard_button = FakeGridWidget()
    panel.grid = lambda *args, **kwargs: setattr(panel, "visible", True)
    panel.grid_remove = lambda: setattr(panel, "visible", False)
    panel.visible = True
    return panel


def test_user_single_scene_without_audio_hides_entire_scene_control_row():
    panel = make_scene_panel_like()

    SceneManagerPanel.set_mode_context(panel, is_design=False, total_scenes=1, has_scene_audio=False)

    assert panel.visible is False
    assert panel.prev_button.visible is False
    assert panel.next_button.visible is False
    assert panel.play_scene_button.visible is False
    assert panel.scene_properties_button.visible is False
    assert panel.current_scene_label.visible is False
    assert panel.scene_selector.visible is False
    assert panel.design_frame.visible is False


def test_user_multiple_scenes_uses_thumbnail_navigation_without_scene_control_row():
    panel = make_scene_panel_like()

    SceneManagerPanel.set_mode_context(panel, is_design=False, total_scenes=2, has_scene_audio=True)

    assert panel.visible is False
    assert panel.prev_button.visible is False
    assert panel.next_button.visible is False
    assert panel.play_scene_button.visible is False
    assert panel.scene_properties_button.visible is False
    assert panel.current_scene_label.visible is False
    assert panel.scene_selector.visible is False
    assert panel.design_frame.visible is False


def test_design_mode_shows_only_compact_scene_design_controls():
    panel = make_scene_panel_like()
    SceneManagerPanel.set_mode_context(panel, is_design=False, total_scenes=1, has_scene_audio=False)

    SceneManagerPanel.set_mode_context(panel, is_design=True, total_scenes=1, has_scene_audio=False)

    assert panel.visible is True
    assert panel.design_frame.visible is True
    assert panel.cells_label.visible is True
    assert panel.grid_selector.visible is True
    assert panel.text_style_button.visible is True
    assert panel.storyboard_button.visible is True
    assert panel.prev_button.visible is False
    assert panel.next_button.visible is False
    assert panel.play_scene_button.visible is False
    assert panel.scene_properties_button.visible is False
    assert panel.current_scene_label.visible is False
    assert panel.scene_selector.visible is False
    assert panel.add_button.visible is False
    assert panel.duplicate_button.visible is False
    assert panel.delete_button.visible is False


def test_scene_control_height_reservation_is_stable_between_modes():
    panel = make_scene_panel_like()

    panel._compact_user_layout = False
    design_height = SceneManagerPanel.layout_height_hint(panel)
    panel._compact_user_layout = True
    user_height = SceneManagerPanel.layout_height_hint(panel)

    assert design_height == user_height == 44


def test_compact_design_panel_keeps_cells_text_and_panel_but_hides_scene_actions():
    source = inspect.getsource(SceneManagerPanel._show_compact_design_tools)

    assert "self.add_button.grid_remove()" in source
    assert "self.duplicate_button.grid_remove()" in source
    assert "self.delete_button.grid_remove()" in source
    assert "self.cells_label.grid(" in source
    assert "self.grid_selector.grid(" in source
    assert "self.text_style_button.grid(" in source
    assert "self.storyboard_button.grid(" in source


def test_scene_properties_button_keeps_dedicated_edit_scene_callback():
    source = inspect.getsource(SceneManagerPanel.__init__)

    assert 'command=self._callbacks["edit_scene"]' in source
    assert '"SceneNav.TButton"' in source
    assert "minsize=32" in source


def test_scene_settings_icon_is_available():
    icon = Path(__file__).resolve().parents[1] / "carla_data" / "assets" / "icons" / "gear_fine_36.png"

    assert icon.is_file()


def test_scene_audio_speaker_icon_is_available():
    icon = Path(__file__).resolve().parents[1] / "carla_data" / "assets" / "icons" / "altavoz.png"

    assert icon.is_file()


def test_scene_editor_is_built_hidden_centered_and_uses_fixed_preview():
    source = inspect.getsource(SceneEditorDialog.__init__)
    preview_source = inspect.getsource(SceneEditorDialog._update_preview)

    assert "start_hidden=True" in source
    assert "_show_centered_above_master(720, 760)" in source
    assert "self.preview_size = (540, 290)" not in source
    assert "width=self.preview_size[0]" in source
    assert "height=self.preview_size[1]" in source
    assert "grid_propagate(False)" in source
    assert "image.thumbnail(self.preview_size, Image.LANCZOS)" in preview_source


def test_cell_editor_is_built_hidden_before_being_shown():
    source = inspect.getsource(CellEditorDialog.__init__)

    assert "start_hidden=True" in source
    assert source.index("start_hidden=True") < source.index("self._show_centered_above_master")
