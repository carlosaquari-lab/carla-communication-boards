import json

from PIL import Image

from app.storage import load_project, new_project, save_project


def test_save_and_load_project_round_trip(tmp_path):
    project_path = tmp_path / "rutina.json"
    project = new_project("RUTINA", grid_rows=2, grid_cols=2)
    project.scenes[0].title = "Escena inicial"
    project.scenes[0].scene_topic = "Lavado de manos"
    project.scenes[0].cells[0].text = "hola"

    save_project(project, str(project_path))
    loaded = load_project(str(project_path))

    assert project_path.exists()
    assert loaded.project_name == "RUTINA"
    assert loaded.grid_rows == 2
    assert loaded.grid_cols == 2
    assert loaded.scenes[0].title == "Escena inicial"
    assert loaded.scenes[0].scene_topic == "Lavado de manos"
    assert loaded.scenes[0].cells[0].text == "hola"
    assert loaded.file_path == str(project_path)


def test_asset_paths_are_saved_relative_and_resolved_on_load(tmp_path):
    source_dir = tmp_path / "external"
    source_dir.mkdir()
    source_image = source_dir / "pictogram.png"
    Image.new("RGBA", (8, 8), (255, 0, 0, 255)).save(source_image)

    project_path = tmp_path / "projects" / "comunicacion.json"
    project_path.parent.mkdir()
    project = new_project("COMUNICACION", grid_rows=2, grid_cols=2)
    project.scenes[0].background_image = str(source_image)
    project.scenes[0].cells[0].image_path = str(source_image)

    save_project(project, str(project_path))

    payload = json.loads(project_path.read_text(encoding="utf-8"))
    saved_scene = payload["scenes"][0]
    saved_cell = saved_scene["cells"][0]

    assert saved_scene["background_image"] == "comunicacion_assets\\images\\pictogram.png" or saved_scene["background_image"] == "comunicacion_assets/images/pictogram.png"
    assert saved_cell["image_path"] == "comunicacion_assets\\images\\pictogram.png" or saved_cell["image_path"] == "comunicacion_assets/images/pictogram.png"

    loaded = load_project(str(project_path))

    assert loaded.scenes[0].background_image.endswith("comunicacion_assets\\images\\pictogram.png") or loaded.scenes[0].background_image.endswith("comunicacion_assets/images/pictogram.png")
    assert loaded.scenes[0].cells[0].image_path.endswith("comunicacion_assets\\images\\pictogram.png") or loaded.scenes[0].cells[0].image_path.endswith("comunicacion_assets/images/pictogram.png")


def test_load_resolves_legacy_windows_relative_asset_paths(tmp_path):
    project_path = tmp_path / "projects" / "legacy.json"
    image_path = project_path.parent / "legacy_assets" / "images" / "photo.jpg"
    image_path.parent.mkdir(parents=True)
    image_path.write_bytes(b"legacy image")
    project_path.write_text(
        json.dumps(
            {
                "project_name": "LEGACY",
                "grid_rows": 1,
                "grid_cols": 1,
                "initial_scene_id": "scene_1",
                "current_scene_index": 0,
                "scenes": [
                    {
                        "id": "scene_1",
                        "title": "Legacy scene",
                        "background_image": r"legacy_assets\images\photo.jpg",
                        "scene_audio": "",
                        "cells": [],
                        "hotspots": [],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    loaded = load_project(str(project_path))

    resolved = loaded.scenes[0].background_image
    assert resolved == str(image_path.resolve())
    assert image_path.exists()


def test_load_old_project_without_scene_topic_defaults_to_empty_string(tmp_path):
    project_path = tmp_path / "antiguo.json"
    project_path.write_text(
        json.dumps(
            {
                "project_name": "ANTIGUO",
                "grid_rows": 1,
                "grid_cols": 1,
                "initial_scene_id": "scene_1",
                "current_scene_index": 0,
                "scenes": [
                    {
                        "id": "scene_1",
                        "title": "Escena antigua",
                        "background_image": "",
                        "scene_audio": "",
                        "cells": [],
                        "hotspots": [],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    loaded = load_project(str(project_path))

    assert loaded.scenes[0].scene_topic == ""
