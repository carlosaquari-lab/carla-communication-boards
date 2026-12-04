import csv
from datetime import datetime
import inspect
import json
from types import SimpleNamespace

from PIL import Image

from app import config
from app.research import ResearchLogger
from app.research_support import ensure_csv_header
from app.services.fitzgerald_service import background_for_cell, border_for_cell
from app.services.image_service import fitted_image_for_cell
from app.ui_cells import CellWidget


def _cell(*, image_path="", enabled=True, category="noun"):
    return SimpleNamespace(
        image_path=image_path,
        fitzgerald_enabled=enabled,
        fitzgerald_category=category,
    )


def test_fitzgerald_uses_border_for_cells_with_an_image_in_both_modes():
    cell = _cell(image_path="pictogram.png")
    expected = config.FITZGERALD_BORDER_COLORS["noun"]
    assert background_for_cell(cell) == "white"
    assert border_for_cell(cell) == (expected, 4)


def test_asterics_grid_palette_is_used_for_image_cell_borders():
    expected = {
        "person": "#FCFD96", "noun": "#FFDA89", "verb": "#C7F3C6",
        "descriptor": "#85B6F5", "social": "#FECAE2",
        "places": "#BC98F4", "important": "#FF9788",
    }
    for category, color in expected.items():
        cell = _cell(image_path="pictogram.png", category=category)
        assert background_for_cell(cell) == "white"
        assert border_for_cell(cell) == (color, 4)


def test_house_is_orange_and_eat_is_green_with_image():
    house = _cell(image_path="house.png", category="noun")
    eat = _cell(image_path="eat.png", category="verb")
    assert border_for_cell(house) == ("#FFDA89", 4)
    assert border_for_cell(eat) == ("#C7F3C6", 4)


def test_pronouns_places_and_important_words_have_distinct_categories():
    assert config.TYPOLOGY_TO_FITZGERALD["pronouns_people_proper"] == "person"
    assert config.TYPOLOGY_TO_FITZGERALD["places"] == "places"
    assert config.TYPOLOGY_TO_FITZGERALD["important_neg_emergency"] == "important"


def test_misc_uses_white_background_but_neutral_border_with_image():
    assert background_for_cell(_cell(image_path="", category="misc")) == "#FFFFFF"
    with_image = _cell(image_path="misc.png", category="misc")
    assert background_for_cell(with_image) == "white"
    assert border_for_cell(with_image) == ("#B5B5B5", 4)


def test_categories_colour_is_available_but_not_assigned_to_other():
    assert config.FITZGERALD_COLORS["categories"] == "#D9B097"
    assert config.TYPOLOGY_TO_FITZGERALD["other"] == "misc"


def test_cell_widget_no_longer_creates_a_separator():
    source = inspect.getsource(CellWidget)
    assert "self.separator" not in source
    assert "#E1E1E1" not in source


def test_fitzgerald_keeps_coloured_background_for_text_only_cells():
    cell = _cell(image_path="")
    assert background_for_cell(cell) == config.FITZGERALD_COLORS["noun"]
    assert border_for_cell(cell) == ("#B5B5B5", 1)


def test_cell_image_is_contained_without_deformation_or_small_cell_crop():
    source = Image.new("RGBA", (400, 100), "red")
    for mode in ("design", "user"):
        rendered = fitted_image_for_cell(source, width=36, height=28, mode=mode)
        assert rendered.width <= 36
        assert rendered.height <= 28
        assert abs(rendered.height - (rendered.width / 4)) <= 0.5


def test_cell_image_is_contained_with_space_reserved_for_text():
    rendered = fitted_image_for_cell(Image.new("RGBA", (100, 400), "blue"), 120, 70, "design")
    assert rendered.width <= 120
    assert rendered.height <= 70
    assert abs(rendered.width - (rendered.height / 4)) <= 0.5


def test_session_ids_do_not_collide_within_the_same_second(tmp_path):
    logger = ResearchLogger(str(tmp_path))
    assert len({logger._new_session_id() for _ in range(20)}) == 20


def test_csv_header_migration_preserves_legacy_rows(tmp_path):
    path = tmp_path / "events_legacy.csv"
    path.write_text("timestamp,session_id,action\n2026-01-02T03:04:05,old,turn\n", encoding="utf-8")
    ensure_csv_header(path, ["timestamp", "session_id", "schema_version", "action"])
    with path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows == [{"timestamp": "2026-01-02T03:04:05", "session_id": "old", "schema_version": "", "action": "turn"}]


def test_summary_has_explicit_start_and_end_dates_and_preserves_legacy_timestamp(tmp_path):
    logger = ResearchLogger(str(tmp_path))
    logger.set_enabled(True)
    logger.write_session_summary()
    with logger.session_summary_path.open("r", encoding="utf-8", newline="") as handle:
        row = next(csv.DictReader(handle))
    assert datetime.fromisoformat(row["session_start"]) <= datetime.fromisoformat(row["session_end"])
    assert row["timestamp"] == row["session_end"]


def test_event_mark_timestamp_and_action_survive_csv_export(tmp_path):
    logger = ResearchLogger(str(tmp_path))
    source = tmp_path / "events_previous.csv"
    exported = tmp_path / "exported.csv"
    source.write_text(
        "timestamp,session_id,project_title,action,scene_id,scene_title,text_inserted\n"
        "2026-01-02T03:04:05,old,Project,correct_response,s1,Scene,private\n",
        encoding="utf-8",
    )
    assert logger._sanitize_csv_file(str(source), str(exported))
    with exported.open("r", encoding="utf-8", newline="") as handle:
        row = next(csv.DictReader(handle))
    assert row["timestamp"] == "2026-01-02T03:04:05"
    assert row["action"] == "correct_response"
    assert row["text_inserted"] == ""


def test_anonymized_json_removes_quick_phrase_text_but_keeps_count(tmp_path):
    logger = ResearchLogger(str(tmp_path))
    source = tmp_path / "session_summary_private.json"
    exported = tmp_path / "anonymized.json"
    source.write_text(
        '{"session_id":"s1","quick_phrase_count":7,'
        '"top_quick_phrases":[["I need water",2],["Help",3]]}',
        encoding="utf-8",
    )

    assert logger._sanitize_json_summary_file(str(source), str(exported))
    payload = json.loads(exported.read_text(encoding="utf-8"))
    assert "top_quick_phrases" not in payload
    assert payload["quick_phrase_count"] == 7
    assert "I need water" not in exported.read_text(encoding="utf-8")
    assert "Help" not in exported.read_text(encoding="utf-8")


def test_csv_migration_backs_up_unknown_columns_outside_exported_files(tmp_path):
    logger = ResearchLogger(str(tmp_path))
    path = tmp_path / "events_legacy.csv"
    original = b"timestamp,action,private_legacy_note\n2026-01-02T03:04:05,turn,keep intact\n"
    path.write_bytes(original)

    ensure_csv_header(path, ["timestamp", "action", "schema_version"])

    backups = list((tmp_path / ".csv_migration_backups").glob("events_legacy.csv.*.bak"))
    assert len(backups) == 1
    assert backups[0].read_bytes() == original

    export_dir = logger.export_anonymized_dataset()
    exported_names = {item.name for item in export_dir.iterdir()}
    assert backups[0].name not in exported_names
    assert not any(name.endswith(".bak") for name in exported_names)
