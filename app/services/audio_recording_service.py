from __future__ import annotations

import re
import threading
import wave
from pathlib import Path
from typing import Callable


class AudioRecordingServiceError(Exception):
    """Controlled error raised when audio recording cannot be completed."""

    def __init__(self, kind: str, message: str, cause: Exception | None = None):
        super().__init__(message)
        self.kind = kind
        self.cause = cause


Recorder = Callable[[Path, float, int], None]


class AudioRecordingService:
    """Create WAV recordings without coupling recording logic to Tkinter or models."""

    def __init__(
        self,
        recordings_dir: str | Path,
        *,
        min_duration_seconds: float = 0.2,
        max_duration_seconds: float = 30.0,
        sample_rate: int = 44100,
        recorder: Recorder | None = None,
    ) -> None:
        self.recordings_dir = Path(recordings_dir)
        self.min_duration_seconds = float(min_duration_seconds)
        self.max_duration_seconds = float(max_duration_seconds)
        self.sample_rate = int(sample_rate)
        self._recorder = recorder or self._record_with_sounddevice

    @staticmethod
    def safe_stem(value: str | None, fallback: str = "recording") -> str:
        text = (value or "").strip().lower()
        text = re.sub(r"\s+", "_", text)
        text = re.sub(r"[^a-z0-9._-]+", "_", text)
        text = text.strip("._-")
        return text or fallback

    def validate_duration(self, duration_seconds: float) -> float:
        try:
            duration = float(duration_seconds)
        except Exception as exc:
            raise AudioRecordingServiceError("duration", "Recording duration must be numeric.", exc) from exc
        if duration < self.min_duration_seconds:
            raise AudioRecordingServiceError("duration", "Recording duration is shorter than the minimum allowed.")
        if duration > self.max_duration_seconds:
            raise AudioRecordingServiceError("duration", "Recording duration is longer than the maximum allowed.")
        return duration

    def ensure_recordings_dir(self) -> Path:
        try:
            self.recordings_dir.mkdir(parents=True, exist_ok=True)
        except Exception as exc:
            raise AudioRecordingServiceError("path", f"Could not create recordings directory: {self.recordings_dir}", exc) from exc
        return self.recordings_dir

    def next_recording_path(self, label: str | None = None) -> Path:
        directory = self.ensure_recordings_dir()
        stem = self.safe_stem(label)
        candidate = directory / f"{stem}.wav"
        if not candidate.exists():
            return candidate
        counter = 1
        while True:
            candidate = directory / f"{stem}_{counter}.wav"
            if not candidate.exists():
                return candidate
            counter += 1

    def record_to_wav(self, label: str | None = None, duration_seconds: float = 2.0) -> str:
        duration = self.validate_duration(duration_seconds)
        path = self.next_recording_path(label)
        try:
            self._recorder(path, duration, self.sample_rate)
        except AudioRecordingServiceError:
            raise
        except Exception as exc:
            raise AudioRecordingServiceError("recording", "Audio recording failed.", exc) from exc
        if not path.exists():
            raise AudioRecordingServiceError("recording", "Audio recorder did not create an output file.")
        return str(path)

    @staticmethod
    def _record_with_sounddevice(path: Path, duration_seconds: float, sample_rate: int) -> None:
        try:
            import sounddevice as sd
            import soundfile as sf
        except Exception as exc:
            raise AudioRecordingServiceError("dependency", "Audio recording dependencies are not available.", exc) from exc
        try:
            frames = int(float(duration_seconds) * int(sample_rate))
            data = sd.rec(frames, samplerate=int(sample_rate), channels=1, dtype="float32")
            sd.wait()
            sf.write(str(path), data, int(sample_rate), format="WAV")
        except AudioRecordingServiceError:
            raise
        except Exception as exc:
            raise AudioRecordingServiceError("recording", "Audio recording failed.", exc) from exc


class WavRecordingSession:
    """Start/stop microphone recording into a WAV file without a fixed duration."""

    def __init__(
        self,
        destination: str | Path,
        *,
        sample_rate: int = 44100,
        channels: int = 1,
        sounddevice_module=None,
    ) -> None:
        if sample_rate <= 0:
            raise AudioRecordingServiceError("recording", "Sample rate must be greater than zero.")
        if channels <= 0:
            raise AudioRecordingServiceError("recording", "Channel count must be greater than zero.")
        self.destination = Path(destination)
        self.sample_rate = int(sample_rate)
        self.channels = int(channels)
        self._sounddevice = sounddevice_module
        self._stream = None
        self._wav_file = None
        self._started = False
        self._lock = threading.RLock()

    @property
    def is_recording(self) -> bool:
        return self._started

    def _get_sounddevice(self):
        if self._sounddevice is not None:
            return self._sounddevice
        try:
            import sounddevice as sd
        except Exception as exc:
            raise AudioRecordingServiceError("dependency", "Audio recording dependencies are not available.", exc) from exc
        self._sounddevice = sd
        return sd

    def _callback(self, indata, _frames, _time_info, _status) -> None:
        with self._lock:
            if self._wav_file is not None:
                self._wav_file.writeframes(indata.tobytes())

    def start(self) -> Path:
        with self._lock:
            if self._started:
                return self.destination
            try:
                self.destination.parent.mkdir(parents=True, exist_ok=True)
                self._wav_file = wave.open(str(self.destination), "wb")
                self._wav_file.setnchannels(self.channels)
                self._wav_file.setsampwidth(2)
                self._wav_file.setframerate(self.sample_rate)
                sd = self._get_sounddevice()
                self._stream = sd.InputStream(
                    samplerate=self.sample_rate,
                    channels=self.channels,
                    dtype="int16",
                    callback=self._callback,
                )
                self._stream.start()
                self._started = True
                return self.destination
            except AudioRecordingServiceError:
                self._close_resources()
                raise
            except Exception as exc:
                self._close_resources()
                raise AudioRecordingServiceError("recording", "Audio recording failed.", exc) from exc

    def stop(self) -> Path:
        stream = None
        with self._lock:
            stream = self._stream
            self._stream = None
            self._started = False
        try:
            if stream is not None:
                stream.stop()
                stream.close()
        except Exception as exc:
            raise AudioRecordingServiceError("recording", "Audio recording failed.", exc) from exc
        finally:
            with self._lock:
                wav_file = self._wav_file
                self._wav_file = None
            if wav_file is not None:
                wav_file.close()
        return self.destination

    def cancel(self, *, remove_file: bool = True) -> None:
        path = self.destination
        try:
            self.stop()
        except Exception:
            self._close_resources()
        if remove_file:
            try:
                path.unlink(missing_ok=True)
            except Exception:
                pass

    def _close_resources(self) -> None:
        stream = self._stream
        self._stream = None
        self._started = False
        try:
            if stream is not None:
                stream.stop()
                stream.close()
        except Exception:
            pass
        wav_file = self._wav_file
        self._wav_file = None
        try:
            if wav_file is not None:
                wav_file.close()
        except Exception:
            pass
