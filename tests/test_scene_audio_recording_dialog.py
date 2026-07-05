from pathlib import Path

import app.ui_dialogs as ui_dialogs
from app.controller import AppController
from app.models import Scene
from app.ui_dialogs import SceneEditorDialog


class FakeVar:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class FakeLabel:
    def __init__(self):
        self.text = ""

    def configure(self, **kwargs):
        if "text" in kwargs:
            self.text = kwargs["text"]


class FakeAudioPreview:
    def __init__(self, play_result=True):
        self.play_result = play_result
        self.played_paths = []
        self.stopped = False

    def play_file(self, path):
        self.played_paths.append(path)
        return self.play_result

    def stop(self):
        self.stopped = True


class FakeDialogs:
    def __init__(self):
        self.warnings = []

    def warning(self, title, message, *, parent=None):
        self.warnings.append((title, message))


class FakeRecordingService:
    output_path = ""

    def __init__(self, recordings_dir):
        self.recordings_dir = recordings_dir

    def next_recording_path(self, label):
        return Path(self.output_path)


class FakeButton:
    def __init__(self):
        self.states = []

    def state(self, states):
        self.states.append(list(states))


def make_dialog_like(tmp_path, scene_audio="", scene_topic=""):
    dialog = object.__new__(SceneEditorDialog)
    dialog.scene = Scene(id="scene_1", title="Escena 1", scene_topic=scene_topic, scene_audio=scene_audio)
    dialog.title_var = FakeVar("Escena 1")
    dialog.topic_var = FakeVar(scene_topic)
    dialog.dialogs = FakeDialogs()
    dialog.audio_label = FakeLabel()
    dialog.audio_preview = FakeAudioPreview()
    dialog.scene_preview_button = FakeButton()
    dialog._audio_status_kind = "selected" if scene_audio else ""
    dialog._recordings_dir = lambda: tmp_path / "recordings"
    return dialog


def test_scene_editor_can_receive_recorded_audio_path(tmp_path):
    recorded = tmp_path / "recordings" / "escena.wav"
    recorded.parent.mkdir()
    recorded.write_bytes(b"fake wav")
    dialog = make_dialog_like(tmp_path)

    SceneEditorDialog._apply_recorded_audio(dialog, recorded)

    assert dialog.scene.scene_audio == str(recorded)
    assert dialog.audio_label.text == "Audio grabado: escena.wav"


def test_scene_editor_apply_assigns_recorded_audio_to_saved_scene(tmp_path):
    recorded = tmp_path / "recordings" / "escena.wav"
    saved = []
    dialog = make_dialog_like(tmp_path, scene_audio=str(recorded))
    dialog.on_save = saved.append
    dialog.destroy = lambda: None

    SceneEditorDialog.apply(dialog)

    assert saved
    assert saved[0].scene_audio == str(recorded)


def test_scene_editor_record_audio_opens_dialog_without_changing_scene_audio(tmp_path, monkeypatch):
    recorded = tmp_path / "recordings" / "escena.wav"
    FakeRecordingService.output_path = str(recorded)
    dialog = make_dialog_like(tmp_path, scene_audio="original.wav")
    dialog.recording_service_factory = FakeRecordingService
    opened = []

    def fake_record_dialog(master, destination_factory, on_recorded):
        opened.append((master, destination_factory, on_recorded))

    monkeypatch.setattr(ui_dialogs, "RecordAudioDialog", fake_record_dialog)

    SceneEditorDialog.record_audio(dialog)

    assert opened
    assert dialog.scene.scene_audio == "original.wav"


def test_scene_editor_preview_audio_uses_audio_manager(tmp_path):
    selected = tmp_path / "seleccionado.wav"
    selected.write_bytes(b"fake wav")
    dialog = make_dialog_like(tmp_path, scene_audio=str(selected))
    preview = FakeAudioPreview()
    dialog.audio_preview = preview

    SceneEditorDialog.preview_audio(dialog)

    assert preview.played_paths == [str(selected)]
    assert dialog.dialogs.warnings == []


def test_scene_editor_clear_audio_updates_status(tmp_path):
    selected = tmp_path / "seleccionado.wav"
    selected.write_bytes(b"fake wav")
    dialog = make_dialog_like(tmp_path, scene_audio=str(selected))

    SceneEditorDialog.clear_audio(dialog)

    assert dialog.scene.scene_audio == ""
    assert dialog.audio_preview.stopped
    assert dialog.audio_label.text == "Sin audio"


def test_scene_audio_payload_does_not_use_tts():
    controller = AppController()
    controller.current_scene.scene_audio = ""

    payload = controller.scene_audio_payload()

    assert payload["audio_path"] == ""
    assert payload["speak_text"] == ""
    assert payload["tts_enabled"] is False


def test_scene_model_has_topic_field_with_empty_default():
    scene = Scene(id="scene_1")

    assert scene.scene_topic == ""


def test_scene_editor_apply_saves_topic_without_losing_audio(tmp_path):
    saved = []
    dialog = make_dialog_like(tmp_path, scene_audio="audio/escena.wav", scene_topic="")
    dialog.topic_var = FakeVar("Rutina de higiene")
    dialog.on_save = saved.append
    dialog.destroy = lambda: None

    SceneEditorDialog.apply(dialog)

    assert saved
    assert saved[0].scene_topic == "Rutina de higiene"
    assert saved[0].scene_audio == "audio/escena.wav"


def test_scene_editor_cancel_does_not_change_original_topic(tmp_path):
    original = Scene(id="scene_1", title="Escena 1", scene_topic="Tema original", scene_audio="audio/escena.wav")
    dialog_scene = Scene.from_dict(original.to_dict())
    dialog_scene.scene_topic = "Tema editado"

    assert original.scene_topic == "Tema original"
    assert original.scene_audio == "audio/escena.wav"
    assert dialog_scene.scene_topic == "Tema editado"
