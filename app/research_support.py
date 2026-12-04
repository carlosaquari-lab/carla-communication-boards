from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path
from collections import Counter
from typing import Iterable
from uuid import uuid4


def _as_path(path: str | Path) -> Path:
    return path if isinstance(path, Path) else Path(path)


def summary_header(counter_keys: Iterable[str]) -> list[str]:
    return [
        "timestamp",
        "session_start",
        "session_end",
        "session_id",
        "schema_version",
        "project_title",
        "duration_seconds",
        "mode",
        "layout_file",
        "research_enabled",
        "session_type",
        "is_anonymous",
        "user_id",
        "user_name",
        "final_text",
        "final_text_len_chars",
        "final_text_len_tokens",
        "unique_scenes_visited",
        "current_scene_topic",
        "scene_changes",
        *list(counter_keys),
    ]


def global_log_header() -> list[str]:
    return [
        "timestamp",
        "session_id",
        "schema_version",
        "project_title",
        "action",
        "key_raw",
        "key_type",
        "key_typology",
        "discourse_function",
        "representation_type",
        "visual_source",
        "text_inserted",
        "layout_file",
        "mode",
        "scene_id",
        "scene_title",
        "scene_topic",
        "scene_index",
        "audio_source",
        "elapsed_seconds",
        "session_type",
        "is_anonymous",
        "user_id",
        "user_name",
    ]


def session_events_header() -> list[str]:
    return [
        "timestamp",
        "session_id",
        "schema_version",
        "project_title",
        "action",
        "key_raw",
        "key_type",
        "key_typology",
        "discourse_function",
        "representation_type",
        "visual_source",
        "text_inserted",
        "layout_file",
        "mode",
        "scene_id",
        "scene_title",
        "scene_topic",
        "scene_index",
        "audio_source",
        "elapsed_seconds",
        "session_type",
        "is_anonymous",
    ]


def ensure_csv_header(path: str | Path, header: list[str]) -> None:
    path = _as_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.stat().st_size == 0:
        with path.open('w', encoding='utf-8', newline='') as f:
            csv.writer(f).writerow(header)
        return

    try:
        with path.open('r', encoding='utf-8', newline='') as f:
            reader = csv.DictReader(f)
            existing_header = reader.fieldnames or []
            rows = list(reader)
    except Exception:
        return

    if existing_header == header:
        return

    unknown_columns = [name for name in existing_header if name not in header]
    if unknown_columns:
        backup_dir = path.parent / '.csv_migration_backups'
        backup_dir.mkdir(parents=True, exist_ok=True)
        backup_path = backup_dir / f"{path.name}.{uuid4().hex}.bak"
        shutil.copy2(path, backup_path)

    # Migrate compatible legacy CSVs by column name. Existing values are
    # retained and newly introduced columns are left empty.
    tmp_path = path.with_suffix(path.suffix + '.tmp')
    with tmp_path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=header, extrasaction='ignore')
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, '') for name in header})
    tmp_path.replace(path)


def append_csv_row(path: str | Path, row: list[object]) -> None:
    path = _as_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8', newline='') as f:
        csv.writer(f).writerow(row)


def upsert_csv_row(path: str | Path, key_index: int, key_value: str, row: list[object], header: list[str]) -> None:
    path = _as_path(path)
    ensure_csv_header(path, header)
    tmp_path = path.with_suffix(path.suffix + '.tmp')
    found = False
    with path.open('r', encoding='utf-8', newline='') as rf, tmp_path.open('w', encoding='utf-8', newline='') as wf:
        reader = csv.reader(rf)
        writer = csv.writer(wf)
        existing_header = next(reader, None)
        writer.writerow(existing_header or header)
        for existing in reader:
            if not existing:
                continue
            if len(existing) > key_index and existing[key_index] == key_value:
                writer.writerow(row)
                found = True
            else:
                writer.writerow(existing)
        if not found:
            writer.writerow(row)
    tmp_path.replace(path)


def write_json(path: str | Path, payload: dict) -> None:
    path = _as_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def counter_lines(title: str, counter: Counter, limit: int = 20) -> list[str]:
    if not counter:
        return []
    lines = ['', title]
    for key, value in counter.most_common(limit):
        lines.append(f'  - {key}: {value}')
    return lines
