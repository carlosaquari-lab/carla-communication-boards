import csv
from types import SimpleNamespace

from app.research import ResearchLogger
from app.services.session_service import SessionService
from app.ui_main import CarlaApp


class FakeAudio:
    pass


class FakeUsers:
    current_user_id = ""

    def get_current_user_name(self):
        return ""


def make_project_context():
    project = SimpleNamespace(project_name="TEST", file_path="")
    scene = SimpleNamespace(id="scene_1", title="Escena 1")
    return project, scene


def make_session_service(tmp_path, enabled=True):
    research = ResearchLogger(
        logs_dir=str(tmp_path),
        schema_version="test-schema",
        ui_language="es",
        app_name="CARLA",
        app_version="4.0.0",
    )
    research.set_enabled(enabled)
    service = SessionService(
        controller=SimpleNamespace(),
        audio=FakeAudio(),
        research=research,
        users_manager=FakeUsers(),
    )
    return service, research


def logged_actions(research):
    with research.session_events_path.open("r", encoding="utf-8", newline="") as fh:
        return [row["action"] for row in csv.DictReader(fh)]


def test_space_registers_communicative_turn_when_research_enabled(tmp_path):
    service, research = make_session_service(tmp_path, enabled=True)
    project, scene = make_project_context()

    logged = service.log_professional_annotation(project, scene, 0, "user", "communicative_turn")

    assert logged is True
    assert logged_actions(research) == ["communicative_turn"]


def test_plus_registers_correct_response_when_research_enabled(tmp_path):
    service, research = make_session_service(tmp_path, enabled=True)
    project, scene = make_project_context()

    logged = service.log_professional_annotation(project, scene, 0, "user", "correct_response")

    assert logged is True
    assert logged_actions(research) == ["correct_response"]


def test_minus_registers_incorrect_response_when_research_enabled(tmp_path):
    service, research = make_session_service(tmp_path, enabled=True)
    project, scene = make_project_context()

    logged = service.log_professional_annotation(project, scene, 0, "user", "incorrect_response")

    assert logged is True
    assert logged_actions(research) == ["incorrect_response"]


def test_z_registers_safe_undo_annotation_when_research_enabled(tmp_path):
    service, research = make_session_service(tmp_path, enabled=True)
    project, scene = make_project_context()

    logged = service.log_professional_annotation(project, scene, 0, "user", "undo_professional_annotation")

    assert logged is True
    assert logged_actions(research) == ["undo_professional_annotation"]


def test_professional_annotations_do_not_log_when_research_disabled(tmp_path):
    service, research = make_session_service(tmp_path, enabled=False)
    project, scene = make_project_context()

    logged = service.log_professional_annotation(project, scene, 0, "user", "communicative_turn")

    assert logged is False
    assert logged_actions(research) == []


class FakeSessionService:
    def __init__(self):
        self.calls = []

    def log_professional_annotation(self, *args):
        self.calls.append(args)
        return True


def make_app_like_for_button_tests(mode="user"):
    app = object.__new__(CarlaApp)
    app.controller = SimpleNamespace(
        current_mode=mode,
        project=SimpleNamespace(project_name="TEST", file_path=""),
        current_scene=SimpleNamespace(id="scene_1", title="Escena 1"),
        current_scene_index=0,
    )
    app.output_text = object()
    app.session_service = FakeSessionService()
    return app


def test_simple_keyboard_annotation_handler_is_not_available():
    assert not hasattr(CarlaApp, "_handle_professional_annotation_key")
    assert not hasattr(CarlaApp, "_professional_annotation_from_key_event")


def test_professional_annotation_button_logs_action():
    app = make_app_like_for_button_tests()

    logged = CarlaApp._log_professional_annotation(app, "communicative_turn")

    assert logged is True
    assert app.session_service.calls[0][-1] == "communicative_turn"
