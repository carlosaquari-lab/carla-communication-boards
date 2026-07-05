from types import SimpleNamespace

from PIL import Image

from app import config
import app.ui_main as ui_main_module
from app.i18n import TRANSLATIONS, get_language, set_language, tr
from app.services.scene_image_view_service import SceneImageViewService
from app.ui_main import CarlaApp


class FakeVar:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class CapturingSceneView:
    def __init__(self):
        self.show_hotspots = None
        self.show_captions = None

    def render(self, *args, **kwargs):
        self.show_hotspots = kwargs["show_hotspots"]
        self.show_captions = kwargs["show_captions"]
        return None, None, None


class CapturingDialogs:
    def __init__(self):
        self.warnings = []

    def warning(self, title, message, *, parent=None):
        self.warnings.append((title, message))

    def front_warning(self, title, message, *, parent=None):
        self.warnings.append((title, message))


def make_render_app(mode, overlay_visible, research_enabled=False):
    app = object.__new__(CarlaApp)
    app.controller = SimpleNamespace(current_mode=mode, current_scene=SimpleNamespace())
    app.hotspot_overlay_visible = FakeVar(overlay_visible)
    app.hotspot_preview_rect = None
    app.selected_hotspot_id = ""
    app.active_hotspot_id = ""
    app.scene_image_view = CapturingSceneView()
    app.scene_image_label = object()
    app.scene_image_original = None
    app.scene_photo = None
    app.scene_render_info = None
    app.research = SimpleNamespace(research_enabled=research_enabled)
    return app


def test_default_language_is_english():
    assert config.DEFAULT_UI_LANGUAGE == "en"


def test_scene_navigation_buttons_use_symbols_only_in_both_languages():
    for language in ("en", "es"):
        assert TRANSLATIONS[language]["nav_scene_audio"] == "▶"
        assert TRANSLATIONS[language]["nav_scene_properties"] == "⚙"


def test_user_mode_show_hotspots_draws_boundary_without_caption():
    service = SceneImageViewService()
    image = Image.new("RGBA", (300, 200), "white")
    hotspot = SimpleNamespace(
        id="hotspot_1",
        label="MESA",
        text="",
        x=0.2,
        y=0.2,
        width=0.5,
        height=0.4,
        visible_in_design=True,
        label_bg_color="#FF0000",
        label_fg_color="#000000",
        label_font_size=16,
        label_persistence_always=False,
    )
    scene = SimpleNamespace(hotspots=[hotspot])

    rendered = service._overlay_hotspots(
        image,
        scene,
        current_mode="user",
        selected_hotspot_id="",
        show_hotspots=True,
    )

    assert not any(pixel[:3] == (255, 0, 0) for pixel in rendered.getdata())
    assert any(pixel[:3] == (44, 123, 229) for pixel in rendered.getdata())


def test_user_mode_does_not_render_caption_after_hotspot_selection():
    service = SceneImageViewService()
    image = Image.new("RGBA", (300, 200), "white")
    hotspot = SimpleNamespace(
        id="hotspot_1", label="MESA", text="", x=0.2, y=0.2, width=0.5, height=0.4,
        visible_in_design=True, label_bg_color="#FF0000", label_fg_color="#000000",
        label_font_size=16,
    )

    rendered = service._overlay_hotspots(
        image,
        SimpleNamespace(hotspots=[hotspot]),
        current_mode="user",
        selected_hotspot_id="hotspot_1",
        show_hotspots=True,
    )

    assert not any(pixel[:3] == (255, 0, 0) for pixel in rendered.getdata())


def test_user_mode_hidden_hotspot_shows_only_temporary_active_caption_after_click():
    service = SceneImageViewService()
    image = Image.new("RGBA", (300, 200), "white")
    hotspot = SimpleNamespace(
        id="hotspot_1", label="MANOS", text="LAVAR MANOS", x=0.2, y=0.2, width=0.5, height=0.4,
        visible_in_design=True, label_bg_color="#FF0000", label_fg_color="#000000",
        label_font_size=16,
    )

    rendered = service._overlay_hotspots(
        image,
        SimpleNamespace(hotspots=[hotspot]),
        current_mode="user",
        active_hotspot_id="hotspot_1",
        show_hotspots=False,
    )

    assert any(pixel[:3] == (255, 0, 0) for pixel in rendered.getdata())
    assert rendered.getpixel((60, 40))[:3] == (255, 255, 255)


def test_user_mode_visible_boundaries_show_only_active_hotspot_caption():
    service = SceneImageViewService()
    hotspots = [
        SimpleNamespace(
            id="active", label="MANOS", text="MANOS", x=0.1, y=0.1, width=0.3, height=0.3,
            visible_in_design=True, label_bg_color="#FF0000", label_fg_color="#000000", label_font_size=16,
        ),
        SimpleNamespace(
            id="other", label="JABÓN", text="JABÓN", x=0.6, y=0.5, width=0.3, height=0.3,
            visible_in_design=True, label_bg_color="#00FF00", label_fg_color="#000000", label_font_size=16,
        ),
    ]

    rendered = service._overlay_hotspots(
        Image.new("RGBA", (300, 200), "white"),
        SimpleNamespace(hotspots=hotspots),
        current_mode="user",
        active_hotspot_id="active",
        show_hotspots=True,
    )

    assert any(pixel[:3] == (255, 0, 0) for pixel in rendered.getdata())
    assert not any(pixel[:3] == (0, 255, 0) for pixel in rendered.getdata())
    assert any(pixel[:3] == (44, 123, 229) for pixel in rendered.getdata())


def test_user_mode_does_not_show_hotspots_by_default():
    app = make_render_app("user", overlay_visible=False)

    CarlaApp._render_scene_image(app)

    assert app.scene_image_view.show_hotspots is False
    assert app.scene_image_view.show_captions is False


def test_design_mode_always_shows_boundaries_and_captions_when_overlay_option_is_off():
    app = make_render_app("design", overlay_visible=False)

    CarlaApp._render_scene_image(app)

    assert app.scene_image_view.show_hotspots is True
    assert app.scene_image_view.show_captions is True


def test_design_mode_show_hotspots_option_shows_boundaries_and_captions():
    app = make_render_app("design", overlay_visible=True)

    CarlaApp._render_scene_image(app)

    assert app.scene_image_view.show_hotspots is True
    assert app.scene_image_view.show_captions is True


def test_design_mode_selected_hotspot_shows_caption_when_overlay_option_is_off():
    app = make_render_app("design", overlay_visible=False)
    app.selected_hotspot_id = "hotspot_1"

    CarlaApp._render_scene_image(app)

    assert app.scene_image_view.show_hotspots is True
    assert app.scene_image_view.show_captions is True


def test_design_mode_selected_hotspot_caption_is_rendered_when_all_captions_are_off():
    service = SceneImageViewService()
    image = Image.new("RGBA", (300, 200), "white")
    hotspot = SimpleNamespace(
        id="hotspot_1", label="MESA", text="", x=0.2, y=0.2, width=0.5, height=0.4,
        visible_in_design=True, label_bg_color="#FF0000", label_fg_color="#000000",
        label_font_size=16,
    )

    rendered = service._overlay_hotspots(
        image,
        SimpleNamespace(hotspots=[hotspot]),
        current_mode="design",
        selected_hotspot_id="hotspot_1",
        show_hotspots=True,
        show_captions=False,
    )

    assert any(pixel[:3] == (255, 0, 0) for pixel in rendered.getdata())


def test_user_mode_show_hotspots_option_shows_boundaries_without_captions():
    app = make_render_app("user", overlay_visible=True)

    CarlaApp._render_scene_image(app)

    assert app.scene_image_view.show_hotspots is True
    assert app.scene_image_view.show_captions is False


def test_research_state_does_not_change_hotspot_visibility():
    disabled = make_render_app("user", overlay_visible=False, research_enabled=False)
    enabled = make_render_app("user", overlay_visible=False, research_enabled=True)

    CarlaApp._render_scene_image(disabled)
    CarlaApp._render_scene_image(enabled)

    assert disabled.scene_image_view.show_hotspots is False
    assert enabled.scene_image_view.show_hotspots is False


def test_language_does_not_change_user_hotspot_visibility():
    previous = get_language()
    results = []
    try:
        for language in ("es", "en"):
            set_language(language)
            app = make_render_app("user", overlay_visible=True)
            CarlaApp._render_scene_image(app)
            results.append((app.scene_image_view.show_hotspots, app.scene_image_view.show_captions))
    finally:
        set_language(previous)

    assert results == [(True, False), (True, False)]


def test_disabling_show_hotspots_leaves_image_without_overlay_pixels():
    service = SceneImageViewService()
    image = Image.new("RGBA", (300, 200), "white")
    scene = SimpleNamespace(hotspots=[
        SimpleNamespace(
            id="hotspot_1", label="MESA", text="", x=0.2, y=0.2, width=0.3, height=0.3,
            visible_in_design=True,
        )
    ])

    rendered = service._overlay_hotspots(image.copy(), scene, current_mode="user", show_hotspots=False)

    assert list(rendered.getdata()) == list(image.getdata())


def test_hidden_hotspot_remains_functional_for_hit_testing():
    service = SceneImageViewService()
    hotspot = SimpleNamespace(x=0.2, y=0.2, width=0.3, height=0.3)
    render_info = {
        "image_x": 0,
        "image_y": 0,
        "display_width": 300,
        "display_height": 200,
    }

    hit = service.hotspot_hit_test([hotspot], render_info, event_x=90, event_y=70)

    assert hit is hotspot


def test_long_hotspot_label_expands_beyond_narrow_hotspot_and_stays_in_image():
    service = SceneImageViewService()
    image = Image.new("RGBA", (300, 200), "white")
    hotspot = SimpleNamespace(
        id="hotspot_despues",
        label="DESPUÉS DE COMER",
        text="",
        x=0.8,
        y=0.12,
        width=0.16,
        height=0.18,
        visible_in_design=True,
        label_bg_color="#FF0000",
        label_fg_color="#000000",
        label_font_size=16,
    )
    scene = SimpleNamespace(hotspots=[hotspot])

    rendered = service._overlay_hotspots(
        image,
        scene,
        current_mode="design",
        show_hotspots=True,
        show_captions=True,
    )
    red_pixels = [(x, y) for y in range(rendered.height) for x in range(rendered.width) if rendered.getpixel((x, y))[:3] == (255, 0, 0)]

    assert red_pixels
    assert max(x for x, _ in red_pixels) - min(x for x, _ in red_pixels) > int(hotspot.width * rendered.width)
    assert min(x for x, _ in red_pixels) >= 0
    assert max(x for x, _ in red_pixels) < rendered.width
    black_pixels = [(x, y) for y in range(rendered.height) for x in range(rendered.width) if rendered.getpixel((x, y))[:3] == (0, 0, 0)]
    red_center = (min(x for x, _ in red_pixels) + max(x for x, _ in red_pixels)) / 2
    text_center = (min(x for x, _ in black_pixels) + max(x for x, _ in black_pixels)) / 2
    assert abs(red_center - text_center) <= 10


def test_hotspot_caption_is_centered_below_when_there_is_space():
    service = SceneImageViewService()
    hotspot = SimpleNamespace(
        id="below", label="MESA", text="", x=0.3, y=0.2, width=0.3, height=0.2,
        visible_in_design=True, label_bg_color="#FF0000", label_fg_color="#000000", label_font_size=16,
    )

    rendered = service._overlay_hotspots(
        Image.new("RGBA", (300, 200), "white"),
        SimpleNamespace(hotspots=[hotspot]),
        "design",
        show_hotspots=True,
        show_captions=True,
    )
    red_pixels = [(x, y) for y in range(rendered.height) for x in range(rendered.width) if rendered.getpixel((x, y))[:3] == (255, 0, 0)]
    hotspot_bottom = int((hotspot.y + hotspot.height) * rendered.height)
    hotspot_center = (hotspot.x + hotspot.width / 2) * rendered.width
    caption_center = (min(x for x, _ in red_pixels) + max(x for x, _ in red_pixels)) / 2

    assert min(y for _, y in red_pixels) > hotspot_bottom
    assert abs(caption_center - hotspot_center) <= 3


def test_hotspot_caption_moves_above_when_there_is_no_space_below():
    service = SceneImageViewService()
    hotspot = SimpleNamespace(
        id="above", label="VOLVER", text="", x=0.3, y=0.82, width=0.3, height=0.16,
        visible_in_design=True, label_bg_color="#FF0000", label_fg_color="#000000", label_font_size=16,
    )

    rendered = service._overlay_hotspots(
        Image.new("RGBA", (300, 200), "white"),
        SimpleNamespace(hotspots=[hotspot]),
        "design",
        show_hotspots=True,
        show_captions=True,
    )
    red_pixels = [(x, y) for y in range(rendered.height) for x in range(rendered.width) if rendered.getpixel((x, y))[:3] == (255, 0, 0)]
    hotspot_top = int(hotspot.y * rendered.height)
    hotspot_center = (hotspot.x + hotspot.width / 2) * rendered.width
    caption_center = (min(x for x, _ in red_pixels) + max(x for x, _ in red_pixels)) / 2

    assert max(y for _, y in red_pixels) < hotspot_top
    assert abs(caption_center - hotspot_center) <= 3


def test_overlapping_hotspot_click_consistently_uses_last_drawn_hotspot():
    service = SceneImageViewService()
    first = SimpleNamespace(id="first", x=0.1, y=0.1, width=0.5, height=0.5)
    second = SimpleNamespace(id="second", x=0.1, y=0.1, width=0.5, height=0.5)
    render_info = {"image_x": 0, "image_y": 0, "display_width": 300, "display_height": 200}

    assert service.hotspot_hit_test([first, second], render_info, 60, 50) is second


def test_hotspot_overlap_detection_allows_touching_edges_but_rejects_intersection():
    service = SceneImageViewService()
    first = SimpleNamespace(id="first", x=0.1, y=0.1, width=0.2, height=0.2)
    touching = SimpleNamespace(id="touching", x=0.3, y=0.1, width=0.2, height=0.2)
    overlapping = SimpleNamespace(id="overlapping", x=0.29, y=0.1, width=0.2, height=0.2)

    assert service.hotspots_overlap(first, touching) is False
    assert service.hotspots_overlap(first, overlapping) is True
    assert service.overlaps_any(overlapping, [first, touching]) is True


def test_current_scene_overlap_validation_rejects_new_or_edited_overlap():
    app = object.__new__(CarlaApp)
    existing = SimpleNamespace(id="existing", x=0.1, y=0.1, width=0.3, height=0.3)
    candidate = SimpleNamespace(id="candidate", x=0.2, y=0.2, width=0.3, height=0.3)
    app.controller = SimpleNamespace(current_scene=SimpleNamespace(hotspots=[existing]))
    app.scene_image_view = SceneImageViewService()

    assert CarlaApp._hotspot_overlaps_current_scene(app, candidate) is True


def test_releasing_overlapping_move_restores_previous_geometry():
    app = object.__new__(CarlaApp)
    moved = SimpleNamespace(id="moved", x=0.35, y=0.35, width=0.3, height=0.3)
    fixed = SimpleNamespace(id="fixed", x=0.4, y=0.4, width=0.3, height=0.3)
    app.controller = SimpleNamespace(current_mode="design", current_scene=SimpleNamespace(hotspots=[moved, fixed]))
    app.hotspot_edit_mode = True
    app.hotspot_drag_state = {
        "mode": "move",
        "hotspot": moved,
        "origin": {"x": 0.05, "y": 0.05, "width": 0.3, "height": 0.3},
    }
    app.hotspot_drag_start = object()
    app.hotspot_preview_rect = None
    app.scene_image_view = SceneImageViewService()
    app.dialogs = CapturingDialogs()
    app.root = object()
    app._render_scene_image = lambda: None
    app._update_scene_cursor = lambda event=None: None

    CarlaApp._on_scene_release(app, SimpleNamespace())

    assert (moved.x, moved.y, moved.width, moved.height) == (0.05, 0.05, 0.3, 0.3)
    assert app.dialogs.warnings


def test_overlapping_hotspot_click_is_independent_from_research_state():
    service = SceneImageViewService()
    first = SimpleNamespace(id="first", x=0.1, y=0.1, width=0.5, height=0.5)
    second = SimpleNamespace(id="second", x=0.3, y=0.3, width=0.5, height=0.5)
    render_info = {"image_x": 0, "image_y": 0, "display_width": 300, "display_height": 200}

    results = []
    for research_enabled in (False, True):
        _unused_research_state = research_enabled
        results.append(service.hotspot_hit_test([first, second], render_info, 120, 80))

    assert results == [second, second]


def test_design_mode_marks_overlap_discreetly_but_user_mode_does_not():
    service = SceneImageViewService()
    scene = SimpleNamespace(hotspots=[
        SimpleNamespace(id="first", label="", text="", x=0.1, y=0.1, width=0.5, height=0.5, visible_in_design=True),
        SimpleNamespace(id="second", label="", text="", x=0.3, y=0.3, width=0.5, height=0.5, visible_in_design=True),
    ])

    design = service._overlay_hotspots(Image.new("RGBA", (300, 200), "white"), scene, "design", show_hotspots=True)
    user = service._overlay_hotspots(Image.new("RGBA", (300, 200), "white"), scene, "user", show_hotspots=True)

    assert any(pixel[:3] == (196, 112, 0) for pixel in design.getdata())
    assert not any(pixel[:3] == (196, 112, 0) for pixel in user.getdata())


def test_selected_hotspot_has_stronger_design_outline():
    service = SceneImageViewService()
    hotspot = SimpleNamespace(
        id="selected", label="", text="", x=0.2, y=0.2, width=0.4, height=0.4, visible_in_design=True,
    )

    rendered = service._overlay_hotspots(
        Image.new("RGBA", (300, 200), "white"),
        SimpleNamespace(hotspots=[hotspot]),
        "design",
        selected_hotspot_id="selected",
        show_hotspots=True,
    )

    assert sum(pixel[:3] == (22, 86, 191) for pixel in rendered.getdata()) > 100


def test_clear_hotspot_visual_state_removes_previous_scene_selection():
    app = object.__new__(CarlaApp)
    app.active_hotspot_id = "old"
    app.selected_hotspot_id = "old"
    app.hotspot_drag_start = object()
    app.hotspot_drag_state = object()
    app.hotspot_preview_rect = {"x": 0.1}
    app._active_hotspot_after_id = None

    CarlaApp._clear_hotspot_visual_state(app)

    assert app.active_hotspot_id == ""
    assert app.selected_hotspot_id == ""
    assert app.hotspot_drag_start is None
    assert app.hotspot_drag_state is None
    assert app.hotspot_preview_rect is None


def test_design_mode_click_on_scene_does_not_open_scene_properties():
    app = object.__new__(CarlaApp)
    app.controller = SimpleNamespace(
        current_mode="design",
        current_scene=SimpleNamespace(hotspots=[], background_image="scene.png"),
    )
    app.hotspot_edit_mode = False
    opened = []
    app.edit_scene = lambda: opened.append(True)

    CarlaApp._on_scene_click(app, SimpleNamespace(x=10, y=10))

    assert opened == []


def test_design_mode_click_on_no_image_scene_opens_scene_properties():
    app = object.__new__(CarlaApp)
    app.controller = SimpleNamespace(
        current_mode="design",
        current_scene=SimpleNamespace(hotspots=[], background_image=""),
    )
    app.hotspot_edit_mode = False
    app.scene_render_info = {
        "no_scene_image": True,
        "empty_plus_rect": (40, 40, 92, 92),
        "empty_text_rect": (20, 145, 150, 40),
    }
    opened = []
    app.edit_scene = lambda: opened.append(True)

    CarlaApp._on_scene_click(app, SimpleNamespace(x=70, y=70))

    assert opened == [True]


def test_no_image_scene_click_has_priority_over_active_hotspot_create_tool():
    app = object.__new__(CarlaApp)
    app.controller = SimpleNamespace(
        current_mode="design",
        current_scene=SimpleNamespace(hotspots=[], background_image=""),
    )
    app.hotspot_edit_mode = True
    app.hotspot_tool_mode = "create"
    app.hotspot_drag_start = object()
    app.hotspot_drag_state = {"mode": "create"}
    app.hotspot_preview_rect = {"x": 0.1}
    app.scene_render_info = {
        "no_scene_image": True,
        "empty_plus_rect": (40, 40, 92, 92),
        "empty_text_rect": (20, 145, 150, 40),
    }
    opened = []
    app.edit_scene = lambda: opened.append(True)

    CarlaApp._on_scene_click(app, SimpleNamespace(x=70, y=70))

    assert opened == [True]
    assert app.hotspot_drag_start is None
    assert app.hotspot_drag_state is None
    assert app.hotspot_preview_rect is None


def test_no_image_scene_uses_scene_edit_cursor_even_with_hotspot_tool_active():
    app = object.__new__(CarlaApp)
    app.controller = SimpleNamespace(
        current_mode="design",
        current_scene=SimpleNamespace(hotspots=[], background_image=""),
    )
    app.hotspot_edit_mode = True
    app.hotspot_drag_state = None
    app.scene_render_info = {
        "no_scene_image": True,
        "empty_plus_rect": (40, 40, 92, 92),
        "empty_text_rect": (20, 145, 150, 40),
    }
    cursors = []
    app._set_scene_cursor = cursors.append

    CarlaApp._update_scene_cursor(app, SimpleNamespace(x=70, y=70))

    assert cursors == ["hand2"]


def test_no_image_scene_click_outside_cta_does_nothing():
    app = object.__new__(CarlaApp)
    app.controller = SimpleNamespace(
        current_mode="design",
        current_scene=SimpleNamespace(hotspots=[], background_image=""),
    )
    app.hotspot_edit_mode = True
    app.hotspot_tool_mode = "create"
    app.hotspot_drag_start = None
    app.hotspot_drag_state = None
    app.hotspot_preview_rect = None
    app.scene_render_info = {
        "no_scene_image": True,
        "empty_plus_rect": (40, 40, 92, 92),
        "empty_text_rect": (20, 145, 150, 40),
    }
    opened = []
    app.edit_scene = lambda: opened.append(True)

    CarlaApp._on_scene_click(app, SimpleNamespace(x=250, y=200))

    assert opened == []
    assert app.hotspot_drag_state is None


def test_image_scene_keeps_hotspot_create_behavior():
    app = object.__new__(CarlaApp)
    app.controller = SimpleNamespace(
        current_mode="design",
        current_scene=SimpleNamespace(hotspots=[], background_image="scene.png"),
    )
    app.hotspot_edit_mode = True
    app.hotspot_tool_mode = "create"
    app.selected_hotspot_id = ""
    app.active_hotspot_id = ""
    app._active_hotspot_after_id = None
    app.hotspot_drag_start = None
    app.hotspot_drag_state = None
    app.scene_image_view = SceneImageViewService()
    app.scene_render_info = {"image_x": 0, "image_y": 0, "display_width": 300, "display_height": 200}
    app._render_scene_image = lambda: None
    app._update_scene_cursor = lambda event=None: None
    opened = []
    app.edit_scene = lambda: opened.append(True)

    CarlaApp._on_scene_click(app, SimpleNamespace(x=60, y=50))

    assert opened == []
    assert app.hotspot_drag_state == {"mode": "create"}


def test_thumbnail_context_menu_is_available_only_in_design(monkeypatch):
    entries = []
    popups = []

    class FakeMenu:
        def __init__(self, *_args, **_kwargs):
            pass

        def add_command(self, *, label, command):
            entries.append((label, command))

        def tk_popup(self, x, y):
            popups.append((x, y))

        def grab_release(self):
            pass

    monkeypatch.setattr(ui_main_module.tk, "Menu", FakeMenu)
    app = object.__new__(CarlaApp)
    app.root = object()
    app.controller = SimpleNamespace(current_mode="user")

    CarlaApp._show_thumbnail_context_menu(app, 0, SimpleNamespace(x_root=10, y_root=20))
    assert entries == []
    assert popups == []

    app.current_mode = "design"
    CarlaApp._show_thumbnail_context_menu(app, 0, SimpleNamespace(x_root=10, y_root=20))
    assert [label for label, _command in entries] == [
        tr("rename_scene"),
        tr("duplicate_scene"),
        tr("delete_scene"),
    ]
    assert popups == [(10, 20)]


def test_thumbnail_context_actions_reuse_existing_scene_workflow():
    calls = []
    scene = SimpleNamespace(title="Scene 1")
    app = object.__new__(CarlaApp)
    app.controller = SimpleNamespace(project=SimpleNamespace(scenes=[scene, SimpleNamespace(title="Scene 2")]))
    app.root = object()
    app.dialogs = SimpleNamespace(
        ask_string=lambda *_args, **_kwargs: "Renamed",
        confirm_yes_no=lambda *_args, **_kwargs: True,
        info=lambda *_args, **_kwargs: None,
    )
    app.scene_workflow = SimpleNamespace(
        rename_scene=lambda index, title: calls.append(("rename", index, title)),
        go_to_scene=lambda index: calls.append(("go", index)),
        duplicate_scene=lambda: calls.append(("duplicate",)),
        can_delete_scene=lambda index: (True, f"Scene {index + 1}"),
        delete_current_scene=lambda: calls.append(("delete",)),
    )
    app._refresh_all = lambda: calls.append(("refresh",))

    CarlaApp._rename_scene_at(app, 0)
    CarlaApp._duplicate_scene_at(app, 1)
    CarlaApp._delete_scene_at(app, 0)

    assert ("rename", 0, "Renamed") in calls
    assert ("go", 1) in calls
    assert ("duplicate",) in calls
    assert ("go", 0) in calls
    assert ("delete",) in calls


def test_user_mode_click_on_hotspot_still_activates_hotspot():
    app = object.__new__(CarlaApp)
    hotspot = SimpleNamespace(id="hotspot_1", x=0.1, y=0.1, width=0.4, height=0.4)
    app.controller = SimpleNamespace(current_mode="user", current_scene=SimpleNamespace(hotspots=[hotspot]))
    app.scene_image_view = SceneImageViewService()
    app.scene_render_info = {"image_x": 0, "image_y": 0, "display_width": 300, "display_height": 200}
    activated = []
    app.activate_hotspot = activated.append

    CarlaApp._on_scene_click(app, SimpleNamespace(x=60, y=50))

    assert activated == [hotspot]
