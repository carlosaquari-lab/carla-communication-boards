from app.models import CellData, HotspotData, Scene, StoryProject


def test_story_project_round_trip_preserves_scene_cells_and_hotspots():
    cell = CellData(
        id="cell_custom",
        position=0,
        text="agua",
        image_path="images/agua.png",
        audio_path="audio/agua.wav",
        tts_enabled=False,
        discourse_function="request",
        key_typology="noun",
    )
    hotspot = HotspotData(
        id="hotspot_custom",
        label="Ir",
        text="baño",
        x=0.25,
        y=0.35,
        width=0.2,
        height=0.15,
        target_scene_id="scene_2",
    )
    scene = Scene(
        id="scene_1",
        title="Rutina",
        scene_topic="Higiene",
        background_image="images/scene.png",
        scene_audio="audio/scene.wav",
        cells=[cell],
        hotspots=[hotspot],
    )
    project = StoryProject(project_name="TEST", grid_rows=2, grid_cols=2, scenes=[scene])

    restored = StoryProject.from_dict(project.to_dict())

    assert restored.project_name == "TEST"
    assert restored.grid_rows == 2
    assert restored.grid_cols == 2
    assert len(restored.scenes) == 1
    assert len(restored.scenes[0].cells) == 4
    assert restored.scenes[0].scene_topic == "Higiene"
    assert restored.scenes[0].cells[0].text == "agua"
    assert restored.scenes[0].cells[0].audio_path == "audio/agua.wav"
    assert restored.scenes[0].hotspots[0].text == "baño"
    assert restored.scenes[0].hotspots[0].target_scene_id == "scene_2"


def test_hotspot_serialization_clamps_geometry():
    hotspot = HotspotData(id="h1", x=-1, y=2, width=0.001, height=3)

    payload = hotspot.to_dict()

    assert payload["x"] == 0.0
    assert payload["y"] == 1.0
    assert payload["width"] == 0.02
    assert payload["height"] == 1.0


def test_scene_topic_defaults_to_empty_string_for_old_payloads():
    scene = Scene.from_dict({"id": "scene_1", "title": "Antigua"})

    assert scene.scene_topic == ""
