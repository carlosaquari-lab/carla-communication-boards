from pathlib import Path

from app.models import CellData
import app.ui_dialogs as ui_dialogs
from app.ui_dialogs import CellEditorDialog, RecordAudioDialog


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


class FakeWidget:
    def __init__(self):
        self.state = None
        self.text = ""

    def configure(self, **kwargs):
        if "state" in kwargs:
            self.state = kwargs["state"]
        if "text" in kwargs:
            self.text = kwargs["text"]


class FakeSession:
    def __init__(self, path):
        self.path = Path(path)
        self.started = False
        self.stopped = False
        self.cancelled = False
        self.cancel_remove_file = None

    def start(self):
        self.started = True
        return self.path

    def stop(self):
        self.stopped = True
        return self.path

    def cancel(self, *, remove_file=True):
        self.cancelled = True
        self.cancel_remove_file = remove_file


def make_dialog_like(tmp_path, audio_path=""):
    dialog = object.__new__(CellEditorDialog)
    dialog.cell = CellData(id="cell_1", position=0, text="agua", audio_path=audio_path)
    dialog.text_var = FakeVar("agua")
    dialog.tts_var = FakeVar(True)
    dialog.fitz_var = FakeVar(False)
    dialog.discourse_var = FakeVar("(ninguna)")
    dialog.typology_var = FakeVar("(ninguna)")
    dialog.discourse_id_by_label = {"(ninguna)": "none"}
    dialog.typology_id_by_label = {"(ninguna)": "none"}
    dialog.dialogs = FakeDialogs()
    dialog.audio_label = FakeLabel()
    dialog.audio_preview = FakeAudioPreview()
    dialog._audio_status_kind = "selected" if audio_path else ""
    dialog._safe_destroy = lambda: None
    dialog._recordings_dir = lambda: tmp_path / "recordings"
    return dialog


def test_cell_editor_can_receive_recorded_audio_path(tmp_path):
    recorded = tmp_path / "recordings" / "agua.wav"
    recorded.parent.mkdir()
    recorded.write_bytes(b"fake wav")
    dialog = make_dialog_like(tmp_path)

    CellEditorDialog._apply_recorded_audio(dialog, recorded)

    assert dialog.cell.audio_path == str(recorded)
    assert dialog.audio_label.text == "Audio grabado: agua.wav"


def test_cell_editor_record_audio_opens_start_stop_dialog_without_changing_audio_path(tmp_path, monkeypatch):
    dialog = make_dialog_like(tmp_path, audio_path="original.wav")
    dialog.recording_service_factory = FakeRecordingService
    opened = []

    def fake_record_dialog(master, destination_factory, on_recorded):
        opened.append((master, destination_factory, on_recorded))

    monkeypatch.setattr(ui_dialogs, "RecordAudioDialog", fake_record_dialog)

    CellEditorDialog.record_audio(dialog)

    assert opened
    assert dialog.cell.audio_path == "original.wav"


def test_cell_editor_apply_assigns_recorded_audio_to_saved_cell(tmp_path):
    recorded = tmp_path / "recordings" / "agua.wav"
    saved = []
    dialog = make_dialog_like(tmp_path, audio_path=str(recorded))
    dialog.on_save = saved.append

    CellEditorDialog.apply(dialog)

    assert saved
    assert saved[0].audio_path == str(recorded)


def test_cell_editor_audio_status_with_selected_audio(tmp_path):
    selected = tmp_path / "seleccionado.wav"
    selected.write_bytes(b"fake wav")
    dialog = make_dialog_like(tmp_path, audio_path=str(selected))

    CellEditorDialog._refresh_audio_status(dialog)

    assert dialog.audio_label.text == "Audio seleccionado: seleccionado.wav"


def test_cell_editor_audio_status_with_recorded_audio(tmp_path):
    recorded = tmp_path / "grabado.wav"
    recorded.write_bytes(b"fake wav")
    dialog = make_dialog_like(tmp_path, audio_path=str(recorded))
    dialog._audio_status_kind = "recorded"

    CellEditorDialog._refresh_audio_status(dialog)

    assert dialog.audio_label.text == "Audio grabado: grabado.wav"


def test_cell_editor_audio_status_with_tts_only(tmp_path):
    dialog = make_dialog_like(tmp_path)

    CellEditorDialog._refresh_audio_status(dialog)

    assert dialog.audio_label.text == "Sin audio de archivo; se usará TTS si está activado"


def test_cell_editor_preview_audio_uses_audio_manager(tmp_path):
    selected = tmp_path / "seleccionado.wav"
    selected.write_bytes(b"fake wav")
    dialog = make_dialog_like(tmp_path, audio_path=str(selected))
    preview = FakeAudioPreview()
    dialog.audio_preview = preview

    CellEditorDialog.preview_audio(dialog)

    assert preview.played_paths == [str(selected)]
    assert dialog.dialogs.warnings == []


def test_cell_editor_preview_audio_without_file_does_not_break(tmp_path):
    dialog = make_dialog_like(tmp_path)

    CellEditorDialog.preview_audio(dialog)

    assert dialog.dialogs.warnings
    assert "No hay audio de archivo" in dialog.dialogs.warnings[0][1]


def test_cell_editor_preview_audio_playback_failure_does_not_break(tmp_path):
    selected = tmp_path / "seleccionado.wav"
    selected.write_bytes(b"fake wav")
    dialog = make_dialog_like(tmp_path, audio_path=str(selected))
    dialog.audio_preview = FakeAudioPreview(play_result=False)

    CellEditorDialog.preview_audio(dialog)

    assert dialog.dialogs.warnings
    assert "No se pudo reproducir" in dialog.dialogs.warnings[0][1]


def test_cell_editor_clear_audio_updates_status(tmp_path):
    selected = tmp_path / "seleccionado.wav"
    selected.write_bytes(b"fake wav")
    dialog = make_dialog_like(tmp_path, audio_path=str(selected))
    dialog.tts_var = FakeVar(False)

    CellEditorDialog.clear_audio(dialog)

    assert dialog.cell.audio_path == ""
    assert dialog.audio_preview.stopped
    assert dialog.audio_label.text == "Sin audio"


def make_record_dialog_like(tmp_path, on_recorded):
    dialog = object.__new__(RecordAudioDialog)
    dialog.destination_factory = lambda: tmp_path / "grabado.wav"
    dialog.on_recorded = on_recorded
    dialog.audio_player = FakeAudioPreview()
    dialog._session = None
    dialog._recorded_path = None
    dialog.status_label = FakeWidget()
    dialog.start_button = FakeWidget()
    dialog.stop_button = FakeWidget()
    dialog.preview_button = FakeWidget()
    dialog.use_button = FakeWidget()
    dialog.dialogs = FakeDialogs()
    dialog.destroyed = False
    dialog.destroy = lambda: setattr(dialog, "destroyed", True)
    return dialog


def test_record_audio_dialog_start_stop_enables_preview_and_use(tmp_path):
    recorded = tmp_path / "grabado.wav"
    recorded.write_bytes(b"fake wav")
    dialog = make_record_dialog_like(tmp_path, lambda _path: None)
    session = FakeSession(recorded)
    dialog.recorder_factory = lambda destination: session

    RecordAudioDialog.start_recording(dialog)
    RecordAudioDialog.stop_recording(dialog)

    assert session.started
    assert session.stopped
    assert dialog.preview_button.state == "normal"
    assert dialog.use_button.state == "normal"
    assert dialog.stop_button.state == "disabled"


def test_record_audio_dialog_use_recording_applies_audio_and_closes(tmp_path):
    recorded = tmp_path / "grabado.wav"
    recorded.write_bytes(b"fake wav")
    applied = []
    dialog = make_record_dialog_like(tmp_path, applied.append)
    dialog._recorded_path = recorded

    RecordAudioDialog.use_recording(dialog)

    assert applied == [recorded]
    assert dialog.destroyed is True


def test_record_audio_dialog_cancel_discards_active_recording(tmp_path):
    applied = []
    dialog = make_record_dialog_like(tmp_path, applied.append)
    session = FakeSession(tmp_path / "grabado.wav")
    dialog._session = session

    RecordAudioDialog.cancel(dialog)

    assert applied == []
    assert session.cancelled is True
    assert session.cancel_remove_file is True
    assert dialog.destroyed is True
