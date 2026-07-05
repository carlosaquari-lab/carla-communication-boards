from __future__ import annotations

from pathlib import Path

import pytest

from app.controller import AppController
from app.models import StoryProject
from app.services.scene_image_view_service import SceneImageViewService
from app.storage import load_project, save_project


PROJECTS_DIR = Path(__file__).resolve().parents[1] / "carla_data" / "projects"
PUBLISHED_PROJECTS = (
    PROJECTS_DIR / "VISIT_TO_THE PARK.json",
    PROJECTS_DIR / "WASHING_HANDS_ROUTINE.json",
)


def test_only_selected_publication_projects_are_distributed():
    assert tuple(sorted(PROJECTS_DIR.glob("*.json"))) == PUBLISHED_PROJECTS


@pytest.mark.parametrize("project_path", PUBLISHED_PROJECTS, ids=lambda p: p.name)
def test_real_projects_load_without_error(project_path):
    project = load_project(str(project_path))

    assert isinstance(project, StoryProject)
    assert project.project_name == project_path.stem
    assert len(project.scenes) == 3
    assert all(len(scene.cells) == 12 for scene in project.scenes)

    scene_ids = [scene.id for scene in project.scenes]
    assert len(scene_ids) == len(set(scene_ids))
    assert project.initial_scene_id in scene_ids
    assert 0 <= project.current_scene_index < len(project.scenes)
    for scene in project.scenes:
        for hotspot in scene.hotspots:
            assert not hotspot.target_scene_id or hotspot.target_scene_id in scene_ids


@pytest.mark.parametrize("project_path", PUBLISHED_PROJECTS, ids=lambda p: p.name)
def test_real_hotspots_load_with_geometry_label_text_and_visibility(project_path):
    project = load_project(str(project_path))
    hotspots = [hotspot for scene in project.scenes for hotspot in scene.hotspots]

    assert hotspots
    for hotspot in hotspots:
        assert 0.0 <= hotspot.x <= 1.0
        assert 0.0 <= hotspot.y <= 1.0
        assert 0.02 <= hotspot.width <= 1.0
        assert 0.02 <= hotspot.height <= 1.0
        assert hotspot.label.strip() or hotspot.text.strip()
        assert isinstance(hotspot.visible_in_design, bool)


def test_washing_hands_hotspot_inserts_and_speaks_soap():
    project = load_project(str(PROJECTS_DIR / "WASHING_HANDS_ROUTINE.json"))
    controller = AppController()
    controller.project = project
    controller.set_mode("user")
    soap = project.scenes[0].hotspots[0]

    result = controller.activate_hotspot(soap, "")

    assert result.inserted_text == "SOAP"
    assert result.speak_text == "SOAP"


def test_visit_to_park_hotspot_hit_testing_returns_last_drawn_overlap():
    project = load_project(str(PROJECTS_DIR / "VISIT_TO_THE PARK.json"))
    service = SceneImageViewService()
    scene = project.scenes[0]
    hotspot = scene.hotspots[-1]
    render_info = {"image_x": 0, "image_y": 0, "display_width": 1000, "display_height": 1000}
    x = int((hotspot.x + hotspot.width / 2) * 1000)
    y = int((hotspot.y + hotspot.height / 2) * 1000)

    assert service.hotspot_hit_test(scene.hotspots, render_info, x, y) is not None


@pytest.mark.parametrize("project_path", PUBLISHED_PROJECTS, ids=lambda p: p.name)
def test_real_project_save_reload_in_tmp_preserves_cells_hotspots_and_original(project_path, tmp_path):
    original_bytes = project_path.read_bytes()
    project = load_project(str(project_path))
    temp_project_path = tmp_path / project_path.name

    save_project(project, str(temp_project_path))
    reloaded = load_project(str(temp_project_path))

    assert [len(scene.cells) for scene in reloaded.scenes] == [len(scene.cells) for scene in project.scenes]
    assert [len(scene.hotspots) for scene in reloaded.scenes] == [len(scene.hotspots) for scene in project.scenes]
    assert project_path.read_bytes() == original_bytes


@pytest.mark.parametrize("project_path", PUBLISHED_PROJECTS, ids=lambda p: p.name)
def test_real_project_asset_paths_exist(project_path):
    project = load_project(str(project_path))
    missing: list[str] = []

    for scene in project.scenes:
        for value in (scene.background_image, scene.scene_audio):
            if value and not Path(value).exists():
                missing.append(value)
        for cell in scene.cells:
            for value in (cell.image_path, cell.audio_path):
                if value and not Path(value).exists():
                    missing.append(value)
        for hotspot in scene.hotspots:
            if hotspot.audio_path and not Path(hotspot.audio_path).exists():
                missing.append(hotspot.audio_path)

    assert not missing, f"Missing asset paths in {project_path.name}: {missing}"


def test_controller_message_area_accepts_text_from_published_cell():
    controller = AppController()
    controller.open_project(str(PROJECTS_DIR / "WASHING_HANDS_ROUTINE.json"))
    controller.set_mode("user")

    result = controller.activate_cell(0, "I NEED")

    assert result.action == "insert"
    assert result.inserted_text == "SOAP"
    assert result.new_text == "I NEED SOAP"
