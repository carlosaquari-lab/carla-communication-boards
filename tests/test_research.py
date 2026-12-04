import csv
import json
from collections import Counter

from app.research import ResearchLogger


def test_research_logger_writes_event_files_without_tkinter(tmp_path):
    logger = ResearchLogger(
        logs_dir=str(tmp_path),
        schema_version="test-schema",
        ui_language="es",
        app_name="CARLA",
        app_version="4.0.0",
    )
    logger.set_session_context(
        mode="User",
        layout_file="test_project.json",
        project_title="TEST",
        scene_id="scene_1",
        scene_title="Escena 1",
        scene_topic="Higiene de manos",
        scene_index=0,
    )
    logger.set_enabled(True)

    logger.log_event(
        action="key_press",
        key_raw="AGUA",
        key_type="story_cell",
        text_inserted="AGUA",
        representation_type="text_only",
        visual_source="none",
    )

    assert logger.global_log_path.exists()
    assert logger.session_events_path.exists()
    assert logger.session_summary_path.exists()

    with logger.session_events_path.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))

    assert len(rows) == 1
    assert rows[0]["action"] == "key_press"
    assert rows[0]["key_raw"] == "AGUA"
    assert rows[0]["key_type"] == "story_cell"
    assert rows[0]["project_title"] == "TEST"
    assert rows[0]["scene_topic"] == "Higiene de manos"
    assert "user_id" not in rows[0]
    assert "user_name" not in rows[0]

    with logger.global_log_path.open("r", encoding="utf-8", newline="") as fh:
        global_rows = list(csv.DictReader(fh))

    assert global_rows[0]["scene_title"] == "Escena 1"
    assert global_rows[0]["scene_topic"] == "Higiene de manos"

    logger.write_session_summary(reason="test")

    with logger.session_summary_path.open("r", encoding="utf-8", newline="") as fh:
        summary_rows = list(csv.DictReader(fh))

    assert summary_rows[0]["current_scene_topic"] == "Higiene de manos"

    payload = json.loads((tmp_path / f"session_summary_{logger.session_id}.json").read_text(encoding="utf-8"))
    assert payload["current_scene"]["scene_topic"] == "Higiene de manos"
    assert payload["visited_scenes"][0]["scene_topic"] == "Higiene de manos"


def test_consecutive_sessions_write_rows_to_files_named_with_the_same_session_id(tmp_path):
    for restart_method in ("reset_session", "start_new_session"):
        logger = ResearchLogger(logs_dir=str(tmp_path / restart_method), schema_version="test-schema")
        logger.set_enabled(True)
        observed = []

        for index in range(2):
            getattr(logger, restart_method)()
            logger.log_event(action="key_press", key_raw=f"KEY-{index}", key_type="story_cell")
            with logger.session_events_path.open("r", encoding="utf-8", newline="") as handle:
                row = next(csv.DictReader(handle))
            observed.append((logger.session_id, logger.session_events_path.name, row["session_id"]))

        assert observed[0][0] != observed[1][0]
        for session_id, filename, row_session_id in observed:
            assert filename == f"events_{session_id}.csv"
            assert row_session_id == session_id


def test_research_logger_counts_cells_and_hotspots_separately(tmp_path):
    logger = ResearchLogger(logs_dir=str(tmp_path), schema_version="test-schema")
    logger.set_enabled(True)

    logger.log_event(action="key_press", key_raw="AGUA", key_type="story_cell", text_inserted="AGUA")
    logger.log_event(action="key_press", key_raw="MESA", key_type="scene_hotspot", text_inserted="MESA")

    assert logger.pressed_element_counter == Counter({"communicative_cell": 1, "hotspot": 1})
    assert logger.key_counter == Counter({"AGUA": 1})
    assert logger.hotspot_counter == Counter({"MESA": 1})


def test_research_logger_tracks_communicative_interactions_by_scene(tmp_path):
    logger = ResearchLogger(logs_dir=str(tmp_path), schema_version="test-schema")
    logger.set_session_context(scene_id="scene_1", scene_title="Scene 1", scene_index=0)
    logger.set_enabled(True)

    logger.log_event(action="key_press", key_raw="WATER", key_type="story_cell", text_inserted="WATER")
    logger.log_event(action="key_press", key_raw="SOAP", key_type="scene_hotspot", text_inserted="SOAP")
    logger.log_event(action="tts_play", key_type="story_cell_audio")
    logger.log_event(action="audio_play", key_type="scene_audio")
    logger.log_event(action="clear", key_type="special")
    logger.log_event(action="communicative_turn", key_type="professional_annotation")
    logger.log_event(action="layout_save")
    logger.log_event(action="layout_load")

    logger.set_session_context(scene_id="scene_2", scene_title="Scene 2", scene_index=1)
    logger.log_event(action="correct_response", key_type="professional_annotation")
    logger.write_session_summary_json()

    expected = {
        "scene_1": {
            "cell_activation": 1,
            "hotspot_activation": 1,
            "tts_play": 1,
            "audio_play": 1,
            "message_clear": 1,
            "communicative_turn": 1,
        },
        "scene_2": {"correct_response": 1},
    }
    assert logger._scene_interactions_snapshot() == expected
    payload = json.loads((tmp_path / f"session_summary_{logger.session_id}.json").read_text(encoding="utf-8"))
    assert payload["scene_interactions"] == expected
