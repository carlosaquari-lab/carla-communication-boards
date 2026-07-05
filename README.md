# CARLA 4.0.0

CARLA is a desktop application for building and using visual communication boards oriented to daily routines, language support, and communicative interaction. The software combines configurable scenes and cells with text, images, pictograms, selectable audio files, text-to-speech, and structured research logging.

This cleaned source base corresponds to the audited 4.0.0 line and is intended to provide a clearer, more reusable project structure for continued development, external review, and future publication.

## Main capabilities

- Scene-based communication boards with editable cells
- Support for text, local images, ARASAAC pictograms, audio, and TTS
- Therapist and User modes
- Project save/load in JSON
- Runtime asset management for project-specific resources
- Integrated research logging with event files and session summaries

## Project structure

```text
CARLA/
├── run_carla.py
├── README.md
├── LICENSE.txt
├── requirements.txt
├── .gitignore
├── app/
│   ├── ui_main.py
│   ├── controller.py
│   ├── models.py
│   ├── storage.py
│   ├── audio.py
│   ├── research.py
│   ├── services/
│   └── ui/
└── carla_data/
    ├── assets/
    ├── projects/
    ├── logs/
    └── arasaac_cache/
```

## How to run

CARLA requires Python 3.10 or later. Install the runtime dependencies and
launch the official entrypoint:

```bash
pip install -r requirements.txt
python run_carla.py
```

The automated tests use `pytest`, which is a development dependency and is
not included in `requirements.txt`:

```bash
pip install pytest
python -m pytest
```

## Main dependencies

- Pillow
- pyttsx3
- pygame
- sounddevice
- soundfile

Tkinter is also required and is typically included with standard Python installations on Windows.

## Audio notes

CARLA prioritises audio output in this order:

1. audio file associated with the cell or hotspot
2. text-to-speech
3. no audio output

The current implementation uses local audio-file playback and depends on the voices installed in the local system for TTS. Audio behaviour has been functionally validated in Windows, but should not yet be described as platform-independent.

## Research outputs

When research is enabled, CARLA writes runtime data into `carla_data/logs/`, including:

- `global_log.csv`
- `events_<session_id>.csv`
- `session_summary.csv`
- `session_summary_<session_id>.json`

These files are designed to support later analysis of interaction, audio use, scene navigation, and session-level behaviour.
Session JSON summaries include both `scene_dwell_seconds` and
`scene_interactions`, which separates communicative cell/hotspot activations,
audio output, message clearing, and professional annotations by scene.

Research logs are stored locally. They may be anonymised or exported using
the application workflow, but logs containing real participant or session
data must never be committed to a public repository.

## Included example projects

The public distribution contains two non-clinical demonstration projects:

- `WASHING_HANDS_ROUTINE.json`
- `VISIT_TO_THE PARK.json`

Their associated images were produced as demonstration materials during the
CARLA design process. They do not represent real users or clinical sessions.

## Runtime folders

Some folders in `carla_data/` are created or populated at runtime. The
`logs/` and `arasaac_cache/` folders intentionally contain only explanatory
README files in the public source. Generated logs, recordings, settings, and
downloaded cache files must not be committed.

## License

CARLA source code is released under the MIT License. Documentation and original
supporting materials are released under CC BY 4.0 unless otherwise stated.
Third-party resources, including ARASAAC pictograms and any external media,
remain subject to their own licenses and terms of use; see
`ASSETS_LICENSE.md`.

Copyright (c) 2026 Carlos Máñez-Carvajal.

## Citation

Please use the metadata in `CITATION.cff` when citing CARLA. Repository and
archival identifiers will be added when the public release is deposited.

## Platform support

CARLA has been validated primarily on Windows. Other operating systems may
require additional checks for Tkinter, audio playback, recording, and locally
installed text-to-speech voices.

## Status of this source base

This version is intended as a cleaned and functionally checked source base derived from the audited CARLA 4.0.0 line. It prioritises structural clarity, stability, and research reuse over major refactoring.
