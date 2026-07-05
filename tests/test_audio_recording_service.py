from pathlib import Path

import pytest

from app.services.audio_recording_service import AudioRecordingService, AudioRecordingServiceError, WavRecordingSession


def fake_recorder(path: Path, duration_seconds: float, sample_rate: int) -> None:
    path.write_bytes(b"fake wav")


def test_safe_stem_normalizes_names():
    assert AudioRecordingService.safe_stem(" Agua con jabón! ") == "agua_con_jab_n"
    assert AudioRecordingService.safe_stem("...") == "recording"


def test_recording_creates_directory_and_returns_wav_path(tmp_path):
    service = AudioRecordingService(tmp_path / "audio", recorder=fake_recorder)

    path = Path(service.record_to_wav("Turno 1", duration_seconds=1.0))

    assert path.exists()
    assert path.parent == tmp_path / "audio"
    assert path.suffix == ".wav"


def test_recording_does_not_overwrite_existing_file(tmp_path):
    service = AudioRecordingService(tmp_path, recorder=fake_recorder)
    existing = tmp_path / "respuesta.wav"
    existing.write_bytes(b"original")

    path = Path(service.record_to_wav("respuesta", duration_seconds=1.0))

    assert path.name == "respuesta_1.wav"
    assert existing.read_bytes() == b"original"
    assert path.read_bytes() == b"fake wav"


@pytest.mark.parametrize("duration", [0.1, 31.0])
def test_recording_rejects_duration_outside_limits(tmp_path, duration):
    service = AudioRecordingService(
        tmp_path,
        min_duration_seconds=0.2,
        max_duration_seconds=30.0,
        recorder=fake_recorder,
    )

    with pytest.raises(AudioRecordingServiceError) as excinfo:
        service.record_to_wav("audio", duration_seconds=duration)

    assert excinfo.value.kind == "duration"


def test_recording_wraps_recorder_errors(tmp_path):
    def failing_recorder(path: Path, duration_seconds: float, sample_rate: int) -> None:
        raise RuntimeError("microphone unavailable")

    service = AudioRecordingService(tmp_path, recorder=failing_recorder)

    with pytest.raises(AudioRecordingServiceError) as excinfo:
        service.record_to_wav("audio", duration_seconds=1.0)

    assert excinfo.value.kind == "recording"
    assert isinstance(excinfo.value.cause, RuntimeError)


def test_recording_requires_output_file(tmp_path):
    def silent_recorder(path: Path, duration_seconds: float, sample_rate: int) -> None:
        return None

    service = AudioRecordingService(tmp_path, recorder=silent_recorder)

    with pytest.raises(AudioRecordingServiceError) as excinfo:
        service.record_to_wav("audio", duration_seconds=1.0)

    assert excinfo.value.kind == "recording"


def test_next_recording_path_uses_wav_extension(tmp_path):
    service = AudioRecordingService(tmp_path, recorder=fake_recorder)

    path = service.next_recording_path("mi audio.mp3")

    assert path.name == "mi_audio.mp3.wav"


class FakeInputStream:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.started = False
        self.closed = False

    def start(self):
        self.started = True

    def stop(self):
        self.started = False

    def close(self):
        self.closed = True


class FakeSoundDevice:
    def __init__(self):
        self.streams = []

    def InputStream(self, **kwargs):
        stream = FakeInputStream(**kwargs)
        self.streams.append(stream)
        return stream


def test_wav_recording_session_start_stop_creates_wav_without_real_microphone(tmp_path):
    fake_sd = FakeSoundDevice()
    destination = tmp_path / "grabado.wav"
    session = WavRecordingSession(destination, sounddevice_module=fake_sd)

    assert session.start() == destination
    assert session.is_recording is True
    assert session.stop() == destination

    assert destination.exists()
    assert fake_sd.streams
    assert fake_sd.streams[0].closed is True


def test_wav_recording_session_cancel_removes_pending_file(tmp_path):
    fake_sd = FakeSoundDevice()
    destination = tmp_path / "grabado.wav"
    session = WavRecordingSession(destination, sounddevice_module=fake_sd)

    session.start()
    session.cancel(remove_file=True)

    assert not destination.exists()
