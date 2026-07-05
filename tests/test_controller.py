from app.controller import AppController
from app.models import HotspotData, StoryProject
from app.storage import save_project


def test_cell_activation_in_user_mode_appends_text_to_message():
    controller = AppController()
    controller.set_mode("user")
    controller.current_scene.cells[0].text = "agua"

    result = controller.activate_cell(0, "quiero")

    assert result.action == "insert"
    assert result.inserted_text == "AGUA"
    assert result.new_text == "quiero AGUA"
    assert result.speak_text == "AGUA"


def test_cell_activation_preserves_existing_manual_text():
    controller = AppController()
    controller.set_mode("user")
    controller.current_scene.cells[0].text = "ayuda"

    result = controller.activate_cell(0, "por favor")

    assert result.action == "insert"
    assert result.new_text == "por favor AYUDA"


def test_cell_activation_in_design_mode_requests_edit():
    controller = AppController()
    controller.set_mode("design")
    controller.current_scene.cells[0].text = "agua"

    result = controller.activate_cell(0, "")

    assert result.action == "edit"


def test_hotspot_activation_returns_text_and_target_scene_id():
    controller = AppController()
    controller.set_mode("user")
    hotspot = HotspotData(
        id="h1",
        label="Baño",
        text="ir al baño",
        target_scene_id="scene_2",
        tts_enabled=True,
    )

    result = controller.activate_hotspot(hotspot, "necesito")

    assert result.action == "insert"
    assert result.inserted_text == "IR AL BAÑO"
    assert result.new_text == "necesito IR AL BAÑO"
    assert result.speak_text == "IR AL BAÑO"
    assert result.target_scene_id == "scene_2"


def test_hotspot_activation_preserves_existing_manual_text():
    controller = AppController()
    controller.set_mode("user")
    hotspot = HotspotData(id="h1", label="Mesa", text="comer")

    result = controller.activate_hotspot(hotspot, "quiero")

    assert result.action == "insert"
    assert result.inserted_text == "COMER"
    assert result.new_text == "quiero COMER"


def test_backspace_output_removes_last_message_token():
    controller = AppController()

    assert controller.backspace_output("quiero beber agua") == "quiero beber"


def test_clear_output_clears_message():
    controller = AppController()

    assert controller.clear_output() == ""


def test_append_to_output_keeps_manual_text_and_adds_token():
    controller = AppController()

    assert controller.append_to_output("texto manual", "agua") == "texto manual agua"


def test_scene_index_from_hotspot_target_id():
    controller = AppController()
    controller.add_scene("Destino")

    assert controller.scene_index_from_id("scene_2") == 1
    assert controller.scene_index_from_id("missing") is None


def test_open_project_always_starts_on_first_scene(tmp_path):
    controller = AppController()
    controller.add_scene("Second")
    controller.project.current_scene_index = 1
    path = tmp_path / "project.json"
    save_project(controller.project, str(path))

    controller.open_project(str(path))

    assert controller.current_scene_index == 0
    assert controller.current_scene.id == "scene_1"
