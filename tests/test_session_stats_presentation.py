from collections import Counter
import inspect

from app.i18n import get_language, set_language
from app.research import ResearchLogger
from app.services.research_workflow_service import ResearchWorkflowService
from app.services.session_service import SessionService
from app.ui.ui_session_stats import _format_stats, _summary_clipboard_text, show_session_stats_dialog


class FakeUsers:
    current_user_id = ""

    def get_current_user_name(self):
        return ""


def test_session_stats_dialog_opens_with_a_larger_readable_geometry():
    source = inspect.getsource(show_session_stats_dialog)

    assert 'win.geometry("1020x780")' in source
    assert "scrollbar" in source
    assert "copy_summary" in source


def test_session_stats_are_grouped_with_clinician_friendly_labels():
    previous_language = get_language()
    set_language("es")
    try:
        text = _format_stats(
            project_name="TEST",
            current_scene_index=0,
            total_scenes=2,
            rows=4,
            cols=5,
            mode="User",
            research_enabled=True,
            user_name="",
            session_type="test",
            is_anonymous=True,
            session_counters={
                "session_elapsed_s": 12.5,
                "total_key_presses": 3,
                "total_deletes": 1,
                "total_clear_all": 1,
                "total_words_inserted": 4,
                "total_characters_inserted": 18,
                "total_tts_plays": 2,
                "total_audio_file_plays": 1,
                "total_mouse_clicks": 99,
            },
            word_counter=Counter({"agua": 2}),
            key_counter=Counter({"AGUA": 2, "CUBIERTOS": 1}),
            hotspot_counter=Counter({"MESA": 2, "CUBIERTOS": 1, "DESPUÉS": 1, "VOLVER": 1}),
            system_action_counter=Counter({"BORRAR": 1}),
            pressed_element_counter=Counter({"communicative_cell": 3, "hotspot": 2}),
            representation_counter=Counter({"text_pictogram": 2}),
            typology_counter=Counter({"noun": 2}),
            function_counter=Counter({"request": 1}),
            audio_source_counter=Counter({"tts": 2, "file": 1}),
            scene_dwell_counter=Counter({"scene_1": 10}),
            professional_annotation_counter=Counter({
                "communicative_turn": 1,
                "correct_response": 1,
                "incorrect_response": 1,
                "undo_professional_annotation": 1,
            }),
            scene_interactions={
                "scene_1": {
                    "cell_activation": 3,
                    "hotspot_activation": 2,
                    "tts_play": 2,
                    "message_clear": 1,
                    "communicative_turn": 1,
                }
            },
        )
    finally:
        set_language(previous_language)

    assert "Datos de la sesión" in text
    assert "Resumen general" in text
    assert "Elementos seleccionados" in text
    assert "Celdas utilizadas" in text
    assert "Hotspots utilizados" in text
    assert "Texto construido mediante selecciones" in text
    assert "Representación visual y salida de audio" in text
    assert "Tipologías" in text
    assert "Funciones del discurso" in text
    assert "Tiempo por escena (s)" in text
    assert "Interacciones por escena" in text
    assert "Activaciones de celdas: 3" in text
    assert "Activaciones de hotspots: 2" in text
    assert "Salida TTS: 2" in text
    assert "Limpiezas del mensaje: 1" in text
    assert "Selecciones registradas: 3" in text
    assert "Celdas: 3" in text
    assert "Hotspots: 2" in text
    assert "- MESA: 2" in text
    assert text.count("- CUBIERTOS: 1") == 2
    assert "- DESPUÉS: 1" in text
    assert "- VOLVER: 1" in text
    assert "Palabras más frecuentes" in text
    assert "Salida de audio" in text
    assert "TTS: 2" in text
    assert "Escena 1: 10 s" in text
    assert "Turnos comunicativos: 1" in text
    assert "Respuestas adecuadas: 1" in text
    assert "Respuestas a revisar: 1" in text
    assert "Correcciones/deshacer anotación profesional: 1" in text
    assert "Modo: Usuario" in text
    assert "Mode:" not in text
    assert "Text Built Through Selections" not in text
    assert "Clics de ratón" not in text


def test_session_stats_are_fully_english_when_english_is_active():
    previous_language = get_language()
    set_language("en")
    try:
        text = _format_stats(
            project_name="TEST",
            current_scene_index=0,
            total_scenes=1,
            rows=4,
            cols=5,
            mode="Therapist",
            research_enabled=True,
            user_name="",
            session_type="test",
            is_anonymous=True,
            session_counters={},
            word_counter=Counter(),
            key_counter=Counter(),
            hotspot_counter=Counter(),
            system_action_counter=Counter(),
            pressed_element_counter=Counter(),
            representation_counter=Counter(),
            typology_counter=Counter(),
            function_counter=Counter(),
            audio_source_counter=Counter(),
            scene_dwell_counter=Counter(),
        )
    finally:
        set_language(previous_language)

    assert "Session Data" in text
    assert "Mode: Design" in text
    assert "Text Built Through Selections" in text
    assert "Datos de la sesión" not in text
    assert "Modo:" not in text


def test_clipboard_summary_text_includes_carla_header():
    copied = _summary_clipboard_text("Resumen visible")

    assert copied.startswith("CARLA 4.0.0")
    assert "Resumen visible" in copied


def test_time_by_scene_is_presented_in_natural_scene_order():
    previous_language = get_language()
    set_language("en")
    try:
        text = _format_stats(
            project_name="TEST",
            current_scene_index=0,
            total_scenes=3,
            rows=4,
            cols=5,
            mode="User",
            research_enabled=True,
            user_name="",
            session_type="test",
            is_anonymous=True,
            session_counters={},
            word_counter=Counter(),
            key_counter=Counter(),
            hotspot_counter=Counter(),
            system_action_counter=Counter(),
            pressed_element_counter=Counter(),
            representation_counter=Counter(),
            typology_counter=Counter(),
            function_counter=Counter(),
            audio_source_counter=Counter(),
            scene_dwell_counter=Counter({"scene_2": 30, "scene_10": 5, "scene_1": 10, "scene_3": 20}),
        )
    finally:
        set_language(previous_language)

    assert "Time by scene (s)" in text
    assert text.index("- Scene 1: 10 s") < text.index("- Scene 2: 30 s")
    assert text.index("- Scene 2: 30 s") < text.index("- Scene 3: 20 s")
    assert text.index("- Scene 3: 20 s") < text.index("- Scene 10: 5 s")


def test_session_stats_include_scene_topic_when_available():
    previous_language = get_language()
    set_language("en")
    try:
        text = _format_stats(
            project_name="WASHING_HANDS_ROUTINE",
            current_scene_index=1,
            current_scene_title="SCENE 2 – WITHOUT TEXT",
            current_scene_topic="Hand drying",
            total_scenes=3,
            rows=4,
            cols=5,
            mode="User",
            research_enabled=True,
            user_name="",
            session_type="test",
            is_anonymous=True,
            session_counters={},
            word_counter=Counter(),
            key_counter=Counter(),
            hotspot_counter=Counter(),
            system_action_counter=Counter(),
            pressed_element_counter=Counter(),
            representation_counter=Counter(),
            typology_counter=Counter(),
            function_counter=Counter(),
            audio_source_counter=Counter(),
            scene_dwell_counter=Counter({"scene_2": 30, "scene_3": 5}),
            scene_interactions={"scene_2": {"cell_activation": 2}},
            scene_metadata={
                "scene_2": {
                    "scene_title": "SCENE 2 – WITHOUT TEXT",
                    "scene_topic": "Hand drying",
                },
                "scene_3": {
                    "scene_title": "SCENE 3",
                    "scene_topic": "",
                },
            },
        )
    finally:
        set_language(previous_language)

    assert "Current scene: 2/3" in text
    assert "Current scene title: SCENE 2 – WITHOUT TEXT" in text
    assert "Current scene topic: Hand drying" in text
    assert "- Scene 2 – SCENE 2 – WITHOUT TEXT: 30 s" in text
    assert "Topic: Hand drying" in text
    assert "- Scene 2 – SCENE 2 – WITHOUT TEXT\n  Topic: Hand drying" in text
    assert "No topic" not in text


def test_research_workflow_counts_professional_annotations_from_existing_event_log(tmp_path):
    research = ResearchLogger(logs_dir=str(tmp_path), schema_version="test", ui_language="es")
    research.set_enabled(True)
    service = SessionService(
        controller=object(),
        audio=object(),
        research=research,
        users_manager=FakeUsers(),
    )
    workflow = ResearchWorkflowService(research, FakeUsers())
    project = type("Project", (), {"project_name": "TEST", "file_path": ""})()
    scene = type("Scene", (), {"id": "scene_1", "title": "Escena 1"})()

    service.log_professional_annotation(project, scene, 0, "user", "communicative_turn")
    service.log_professional_annotation(project, scene, 0, "user", "correct_response")

    assert workflow.professional_annotation_counter() == Counter({
        "communicative_turn": 1,
        "correct_response": 1,
    })

    payload = workflow.build_session_stats_payload("TEST", 0, 1, 4, 5, "User")
    assert payload["scene_interactions"] == {
        "scene_1": {"communicative_turn": 1, "correct_response": 1}
    }
