# CARLA Architecture

## Purpose

CARLA is a Python/Tkinter desktop application for visual communication support.
It presents scenes, communicative cells, hotspots, message construction, audio
files, optional text-to-speech, and optional research logging.

## Entry Points

- `run_carla.py`: standard Python launcher.
- `run_carla.pyw`: Windows launcher without a console window.
- `app/ui_main.py`: creates and coordinates the main Tkinter application.

## Main Layers

### User Interface

- `app/ui_main.py`: main window, mode switching, scene/cell rendering, and
  interaction wiring.
- `app/ui_dialogs.py`: editors for cells, hotspots, scenes, users, and audio
  recording.
- `app/ui/`: focused UI components for scene management, storyboards,
  statistics, diagnostics, and text styling.
- `app/ui_cells.py`: communicative cell widgets.

### Application Coordination

- `app/controller.py`: project state, current scene, communication message, and
  activation results.
- `app/services/`: workflow and domain services for sessions, scenes, projects,
  audio recording, UI state, images, text, and research presentation.

### Data Model and Persistence

- `app/models.py`: serializable project, scene, cell, hotspot, and text-style
  models.
- `app/storage.py`: JSON project loading/saving, project-relative asset copying,
  and asset-path resolution.
- `carla_data/projects/`: example projects and their assets.

### Audio

- `app/audio.py`: audio-file playback and text-to-speech.
- `app/services/audio_recording_service.py`: safe WAV paths and microphone
  recording sessions.

Scene audio uses files only. Cell and hotspot audio may fall back to TTS when
their TTS setting is enabled.

### Research and Runtime Data

- `app/research.py`: event and session-summary logging.
- `app/research_support.py`: research schemas and summary helpers.
- `app/services/research_workflow_service.py`: research UI workflow.
- `carla_data/logs/` and `carla_data/users.csv`: runtime data that must not be
  included in public source distributions.

## Runtime Flow

1. The launcher creates `CarlaApp`.
2. `CarlaApp` initializes the controller, services, audio manager, and research
   logger.
3. A project is created or loaded through `app/storage.py`.
4. User interactions are routed through workflow/session services.
5. The controller updates the communication message and current project state.
6. Project saves copy external assets into project-specific asset folders and
   store relative paths in JSON.

## Testing

Tests are stored in `tests/` and use `pytest`. They cover models, storage,
controller behavior, real example projects, research presentation, mode
visibility, and mocked audio recording workflows.

Run on Windows with:

```powershell
py -m pytest -q
```

## Publication Boundaries

Public distributions should contain source code, tests, documentation, and only
cleared example assets. They must exclude runtime logs, user files, caches,
temporary recordings, and personal data.
