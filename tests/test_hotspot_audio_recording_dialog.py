from pathlib import Path

import app.ui_dialogs as ui_dialogs
from app.models import HotspotData
from app.ui_dialogs import HotspotEditorDialog


class FakeVar:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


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
        self.errors = []
        self.warnings = []

    def error(self, title, message, *, parent=None):
        self.errors.append((title, message))

    def warning(self, title, message, *, parent=None):
        self.warnings.append((title, message))


class FakeRecordingService:
    output_path = ""

    def __init__(self, recordings_dir):
        self.recordings_dir = recordings_dir

    def record_to_wav(self, label, duration_seconds=2.0):
        return self.output_path

    def next_recording_path(self, label):
        return Path(self.output_path)


def make_dialog_like(tmp_path, audio_path="", tts_enabled=True):
    dialog = object.__new__(HotspotEditorDialog)
    dialog.hotspot = HotspotData(
        id="hotspot_1",
        label="AGUA",
        text="agua",
        audio_path=audio_path,
        tts_enabled=tts_enabled,
        target_scene_id="scene_2",
    )
    dialog.text_var = FakeVar("agua")
    dialog.label_var = FakeVar("AGUA VISIBLE")
    dialog.tts_var = FakeVar(tts_enabled)
    dialog.visible_var = FakeVar(True)
    dialog.target_scene_var = FakeVar("Escena 2")
    dialog.scene_id_by_label = {"Escena 2": "scene_2"}
    dialog.typology_var = FakeVar("(ninguna)")
    dialog.discourse_var = FakeVar("(ninguna)")
    dialog.typology_id_by_label = {"(ninguna)": "none"}
    dialog.discourse_id_by_label = {"(ninguna)": "none"}
    dialog.label_bg_var = FakeVar("#FFFFFF")
    dialog.label_fg_var = FakeVar("#000000")
    dialog.label_size_var = FakeVar(16)
    dialog.label_persistence_seconds_var = FakeVar(5)
    dialog.label_persistence_always_var = FakeVar(False)
    dialog.dialogs = FakeDialogs()
    dialog.audio_label = FakeLabel()
    dialog.audio_preview = FakeAudioPreview()
    dialog._audio_status_kind = "selected" if audio_path else ""
    dialog._recordings_dir = lambda: tmp_path / "recordings"
    return dialog


def test_hotspot_editor_can_receive_recorded_audio_path(tmp_path):
    recorded = tmp_path / "recordings" / "agua.wav"
    recorded.parent.mkdir()
    recorded.write_bytes(b"fake wav")
    dialog = make_dialog_like(tmp_path)

    HotspotEditorDialog._apply_recorded_audio(dialog, recorded)

    assert dialog.hotspot.audio_path == str(recorded)
    assert dialog.audio_label.text == "Audio grabado: agua.wav"


def test_hotspot_editor_apply_assigns_recorded_audio_to_saved_hotspot(tmp_path):
    recorded = tmp_path / "recordings" / "agua.wav"
    saved = []
    dialog = make_dialog_like(tmp_path, audio_path=str(recorded))
    dialog.on_save = saved.append
    dialog.destroy = lambda: None

    HotspotEditorDialog.apply(dialog)

    assert saved
    assert saved[0].audio_path == str(recorded)
    assert saved[0].tts_enabled is True
    assert saved[0].target_scene_id == "scene_2"


def test_hotspot_editor_record_audio_opens_start_stop_dialog_without_changing_audio_path(tmp_path, monkeypatch):
    original = HotspotData(id="hotspot_1", text="agua", audio_path="original.wav")
    dialog = make_dialog_like(tmp_path, audio_path=original.audio_path)
    dialog.hotspot = HotspotData.from_dict(original.to_dict())
    dialog.recording_service_factory = FakeRecordingService
    opened = []

    def fake_record_dialog(master, destination_factory, on_recorded):
        opened.append((master, destination_factory, on_recorded))

    monkeypatch.setattr(ui_dialogs, "RecordAudioDialog", fake_record_dialog)

    HotspotEditorDialog.record_audio(dialog)

    assert opened
    assert original.audio_path == "original.wav"
    assert dialog.hotspot.audio_path == "original.wav"


def test_hotspot_editor_preview_audio_uses_audio_manager(tmp_path):
    selected = tmp_path / "seleccionado.wav"
    selected.write_bytes(b"fake wav")
    dialog = make_dialog_like(tmp_path, audio_path=str(selected))
    preview = FakeAudioPreview()
    dialog.audio_preview = preview

    HotspotEditorDialog.preview_audio(dialog)

    assert preview.played_paths == [str(selected)]
    assert dialog.dialogs.warnings == []


def test_hotspot_editor_preview_audio_without_file_does_not_break(tmp_path):
    dialog = make_dialog_like(tmp_path)

    HotspotEditorDialog.preview_audio(dialog)

    assert dialog.dialogs.warnings
    assert "No hay audio de archivo" in dialog.dialogs.warnings[0][1]


def test_hotspot_editor_clear_audio_updates_status(tmp_path):
    selected = tmp_path / "seleccionado.wav"
    selected.write_bytes(b"fake wav")
    dialog = make_dialog_like(tmp_path, audio_path=str(selected), tts_enabled=False)

    HotspotEditorDialog.clear_audio(dialog)

    assert dialog.hotspot.audio_path == ""
    assert dialog.audio_preview.stopped
    assert dialog.audio_label.text == "Sin audio"


def test_hotspot_editor_tts_stays_separate_from_file_audio(tmp_path):
    dialog = make_dialog_like(tmp_path, tts_enabled=True)

    HotspotEditorDialog._refresh_audio_status(dialog)

    assert dialog.hotspot.audio_path == ""
    assert dialog.tts_var.get() is True
    assert dialog.audio_label.text == "Sin audio de archivo; se usará TTS si está activado"


def test_hotspot_editor_keeps_inserted_text_and_visible_caption_separate(tmp_path):
    saved = []
    dialog = make_dialog_like(tmp_path)
    dialog.text_var = FakeVar("después")
    dialog.label_var = FakeVar("Después de comer")
    dialog.on_save = saved.append
    dialog.destroy = lambda: None

    HotspotEditorDialog.apply(dialog)

    assert saved[0].text == "DESPUÉS"
    assert saved[0].label == "Después de comer"


def test_hotspot_editor_stays_open_when_save_rejects_overlap(tmp_path):
    dialog = make_dialog_like(tmp_path)
    dialog.on_save = lambda _hotspot: False
    destroyed = []
    dialog.destroy = lambda: destroyed.append(True)

    HotspotEditorDialog.apply(dialog)

    assert destroyed == []


def test_hotspot_label_follows_text_until_label_is_edited_manually(tmp_path):
    dialog = make_dialog_like(tmp_path)
    dialog.text_var = FakeVar("MANOS")
    dialog.label_var = FakeVar("")
    dialog._label_follows_text = True
    dialog._syncing_label = False

    HotspotEditorDialog._sync_label_from_text(dialog)
    assert dialog.label_var.get() == "MANOS"

    HotspotEditorDialog._mark_label_independent(dialog)
    dialog.text_var.set("LAVAR MANOS")
    HotspotEditorDialog._sync_label_from_text(dialog)
    assert dialog.label_var.get() == "MANOS"


def test_hotspot_distinct_label_never_follows_message_text():
    assert HotspotEditorDialog._should_label_follow_text("DESPUÉS", "Después de comer") is False
    assert HotspotEditorDialog._should_label_follow_text("MANOS", "MANOS") is True
    assert HotspotEditorDialog._should_label_follow_text("MANOS", "") is True
