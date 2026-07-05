import importlib
import runpy
import sys
from pathlib import Path


def test_core_modules_import():
    modules = [
        "app.config",
        "app.models",
        "app.storage",
        "app.controller",
        "app.research",
        "app.research_support",
        "app.audio",
        "app.users",
        "app.services.text_service",
        "app.services.scene_service",
        "app.services.session_service",
        "app.services.scene_image_view_service",
    ]

    for module_name in modules:
        assert importlib.import_module(module_name) is not None


def test_config_uses_executable_directory_when_frozen(monkeypatch, tmp_path):
    executable = tmp_path / "CARLA_4.0.0.exe"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(executable))

    config_path = Path(__file__).resolve().parents[1] / "app" / "config.py"
    namespace = runpy.run_path(str(config_path))

    assert namespace["BASE_DIR"] == tmp_path
    assert namespace["DATA_DIR"] == tmp_path / "carla_data"
