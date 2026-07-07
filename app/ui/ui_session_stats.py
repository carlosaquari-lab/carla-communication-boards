from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from collections import Counter
import re

from app import config
from app.i18n import discourse_options, tr, typology_options, ui




def _normalize_counter(counter: Counter | dict | None) -> Counter:
    if not counter:
        return Counter()
    cleaned = Counter()
    items = counter.items() if isinstance(counter, dict) else counter.items()
    for raw_key, value in items:
        key = "" if raw_key is None else str(raw_key).strip()
        if not key or key.lower() in {"none", "null", "n/a", "na", "sin", "(none)", "(ninguna)"}:
            continue
        try:
            amount = int(value)
        except Exception:
            try:
                amount = float(value)
            except Exception:
                continue
        if amount:
            cleaned[key] += amount
    return cleaned


def _localized_label(kind: str, key: str) -> str:
    if kind == "typology":
        mapping = dict(typology_options())
    elif kind == "discourse":
        mapping = dict(discourse_options())
    elif kind == "representation":
        mapping = {
            "text_only": tr("stats_repr_text_only"),
            "image_only": tr("stats_repr_image_only"),
            "pictogram_only": tr("stats_repr_pictogram_only"),
            "text_image": tr("stats_repr_text_image"),
            "text_pictogram": tr("stats_repr_text_pictogram"),
            "mixed": tr("stats_repr_mixed"),
            "scene_hotspot": tr("stats_pressed_other_input"),
            "other": tr("stats_repr_other"),
        }
    elif kind == "pressed_element":
        mapping = {
            "communicative_cell": ui("Cells", "Celdas"),
            "hotspot": ui("Hotspots", "Hotspots"),
            "system_action": tr("stats_pressed_system_action"),
            "quick_phrase": tr("stats_pressed_quick_phrase"),
            "scene_audio": tr("stats_pressed_scene_audio"),
            "physical_keyboard": tr("stats_pressed_physical_keyboard"),
            "other_input": tr("stats_pressed_other_input"),
        }
    elif kind == "audio_source":
        mapping = {
            "tts": "TTS",
            "file": ui("Audio file", "Archivo de audio"),
        }
    elif kind == "professional_annotation":
        mapping = {
            "communicative_turn": ui("Communicative turns", "Turnos comunicativos"),
            "correct_response": ui("Adequate responses", "Respuestas adecuadas"),
            "incorrect_response": ui("Responses to review", "Respuestas a revisar"),
            "undo_professional_annotation": ui("Professional annotation corrections", "Correcciones/deshacer anotación profesional"),
        }
    elif kind == "scene_interaction":
        mapping = {
            "cell_activation": ui("Cell activations", "Activaciones de celdas"),
            "hotspot_activation": ui("Hotspot activations", "Activaciones de hotspots"),
            "tts_play": ui("TTS output", "Salida TTS"),
            "audio_play": ui("Audio file output", "Salida de archivo de audio"),
            "message_clear": ui("Message clears", "Limpiezas del mensaje"),
            "communicative_turn": ui("Communicative turns", "Turnos comunicativos"),
            "correct_response": ui("Adequate responses", "Respuestas adecuadas"),
            "incorrect_response": ui("Responses to review", "Respuestas a revisar"),
            "undo_professional_annotation": ui("Professional annotation corrections", "Correcciones/deshacer anotación profesional"),
        }
    else:
        mapping = {}
    if kind == "scene_time" and key.lower().startswith("scene_"):
        suffix = key.split("_", 1)[1]
        if suffix.isdigit():
            return ui(f"Scene {int(suffix)}", f"Escena {int(suffix)}")
    return mapping.get(key, key)


def _scene_metadata(scene_metadata: dict | None, scene_id: str) -> dict:
    if not isinstance(scene_metadata, dict):
        return {}
    metadata = scene_metadata.get(scene_id) or scene_metadata.get(str(scene_id)) or {}
    return metadata if isinstance(metadata, dict) else {}


def _scene_label(scene_id: str, scene_metadata: dict | None = None) -> str:
    label = _localized_label("scene_time", scene_id)
    title = str(_scene_metadata(scene_metadata, str(scene_id)).get("scene_title", "") or "").strip()
    if title and title.casefold() != label.casefold():
        return f"{label} – {title}"
    return label


def _scene_topic(scene_id: str, scene_metadata: dict | None = None) -> str:
    return str(_scene_metadata(scene_metadata, str(scene_id)).get("scene_topic", "") or "").strip()


def _bool_text(value: bool) -> str:
    return tr("bool_yes") if bool(value) else tr("bool_no")


def _localized_mode(mode: str) -> str:
    normalized = str(mode or "").strip().lower()
    if normalized in {"design", "therapist", "professional", "diseño"}:
        return ui("Design", "Diseño")
    if normalized in {"user", "usuario"}:
        return ui("User", "Usuario")
    return str(mode)


def _section_lines(title: str, counter: Counter | dict, top_n: int = 10, kind: str | None = None, scene_metadata: dict | None = None) -> list[str]:
    normalized = _normalize_counter(counter) if kind in {"typology", "discourse", "representation", "audio_source", "professional_annotation", "scene_time"} else counter
    if kind == "scene_time":
        def scene_order(item):
            key = str(item[0]).strip()
            match = re.match(r"^(?:scene_|scene\s+|escena\s+)(\d+)$", key, re.IGNORECASE)
            return (0, int(match.group(1))) if match else (1, key.casefold())

        items = sorted((normalized or {}).items(), key=scene_order)[:top_n]
    else:
        items = normalized.most_common(top_n) if isinstance(normalized, Counter) else list((normalized or {}).items())[:top_n]
    lines = [title]
    if not items:
        lines.append(f"- {tr('stats_no_data')}")
        return lines
    for key, value in items:
        label = _scene_label(str(key), scene_metadata) if kind == "scene_time" else (_localized_label(kind, key) if kind else key)
        suffix = " s" if kind == "scene_time" else ""
        lines.append(f"- {label}: {value}{suffix}")
        if kind == "scene_time":
            topic = _scene_topic(str(key), scene_metadata)
            if topic:
                lines.append(f"  {ui('Topic', 'Tema')}: {topic}")
    return lines


def _scene_interaction_lines(scene_interactions: dict | None, scene_metadata: dict | None = None) -> list[str]:
    title = ui("Interactions by scene", "Interacciones por escena")
    lines = [title]
    if not scene_interactions:
        return [title, f"- {tr('stats_no_data')}"]

    def scene_order(scene_id):
        match = re.match(r"^(?:scene_|scene\s+|escena\s+)(\d+)$", str(scene_id), re.IGNORECASE)
        return (0, int(match.group(1))) if match else (1, str(scene_id).casefold())

    for scene_id in sorted(scene_interactions, key=scene_order):
        lines.append(f"- {_scene_label(str(scene_id), scene_metadata)}")
        topic = _scene_topic(str(scene_id), scene_metadata)
        if topic:
            lines.append(f"  {ui('Topic', 'Tema')}: {topic}")
        for category, count in (scene_interactions.get(scene_id) or {}).items():
            lines.append(f"  - {_localized_label('scene_interaction', category)}: {count}")
    return lines


def _format_stats_legacy(project_name, current_scene_index, total_scenes, rows, cols, mode, research_enabled, user_name, session_type, is_anonymous, session_counters, word_counter, key_counter, system_action_counter, pressed_element_counter, representation_counter, typology_counter, function_counter, audio_source_counter, scene_dwell_counter) -> str:
    lines = [
        tr("stats_project", project=project_name),
        tr("stats_scene", current=current_scene_index + 1, total=total_scenes),
        tr("stats_grid", rows=rows, cols=cols),
        tr("stats_mode", mode=_localized_mode(mode)),
        tr("stats_research", value=_bool_text(research_enabled)),
        tr("stats_session_type", value=tr("session_participant") if str(session_type) == "participant" else tr("session_test")),
        tr("stats_anonymous", value=_bool_text(is_anonymous)),
        tr("stats_user", value=user_name or "—"),
        "",
        f"- {tr('stats_total_time')}: {session_counters.get('session_elapsed_s', 0)}",
        f"- {tr('stats_key_presses')}: {session_counters.get('total_key_presses', 0)}",
        f"- {tr('stats_mouse_clicks')}: {session_counters.get('total_mouse_clicks', 0)}",
        f"- {tr('stats_words')}: {session_counters.get('total_words_inserted', 0)}",
        f"- {tr('stats_chars')}: {session_counters.get('total_characters_inserted', 0)}",
        f"- {tr('stats_tts')}: {session_counters.get('total_tts_plays', 0)}",
        f"- {tr('stats_audio')}: {session_counters.get('total_audio_file_plays', 0)}",
        f"- {tr('stats_deletes')}: {session_counters.get('total_deletes', 0)} / {session_counters.get('total_clear_all', 0)}",
        "",
    ]
    for section in (
        _section_lines(tr("stats_pressed_elements"), pressed_element_counter, kind="pressed_element"),
        _section_lines(tr("stats_top_words"), word_counter),
        _section_lines(tr("stats_representation_types"), representation_counter, kind="representation"),
        _section_lines(tr("stats_top_typologies"), typology_counter, kind="typology"),
        _section_lines(tr("stats_top_functions"), function_counter, kind="discourse"),
        _section_lines(tr("stats_top_cells"), key_counter),
        _section_lines(tr("stats_system_actions"), system_action_counter),
        _section_lines(tr("stats_audio_sources"), audio_source_counter),
        _section_lines(tr("stats_scene_time"), scene_dwell_counter, kind="scene_time"),
    ):
        lines.extend(section)
        lines.append("")
    return "\n".join(lines).strip()


def _block(title: str, items: list[str]) -> list[str]:
    return [title, *items, ""]


def _format_stats(project_name, current_scene_index, total_scenes, rows, cols, mode, research_enabled, user_name, session_type, is_anonymous, session_counters, word_counter, key_counter, system_action_counter, pressed_element_counter, representation_counter, typology_counter, function_counter, audio_source_counter, scene_dwell_counter, professional_annotation_counter=None, hotspot_counter=None, scene_interactions=None, current_scene_title: str = "", current_scene_topic: str = "", scene_metadata: dict | None = None) -> str:
    lines = []
    session_data = [
        tr("stats_project", project=project_name),
        tr("stats_scene", current=current_scene_index + 1, total=total_scenes),
    ]
    if str(current_scene_title or "").strip():
        session_data.append(f"{ui('Current scene title', 'Título de la escena actual')}: {current_scene_title}")
    if str(current_scene_topic or "").strip():
        session_data.append(f"{ui('Current scene topic', 'Tema de la escena actual')}: {current_scene_topic}")
    session_data.extend([
        tr("stats_grid", rows=rows, cols=cols),
        tr("stats_mode", mode=_localized_mode(mode)),
        tr("stats_research", value=_bool_text(research_enabled)),
        tr("stats_session_type", value=tr("session_participant") if str(session_type) == "participant" else tr("session_test")),
        tr("stats_anonymous", value=_bool_text(is_anonymous)),
        tr("stats_user", value=user_name or "-"),
    ])
    lines.extend(_block(ui("Session Data", "Datos de la sesión"), session_data))
    lines.extend(_block(ui("General Summary", "Resumen general"), [
        f"- {tr('stats_total_time')}: {session_counters.get('session_elapsed_s', 0)}",
        f"- {tr('stats_key_presses')}: {session_counters.get('total_key_presses', 0)}",
        f"- {tr('stats_deletes')}: {session_counters.get('total_deletes', 0)} / {session_counters.get('total_clear_all', 0)}",
    ]))
    for section in (
        _section_lines(tr("stats_pressed_elements"), pressed_element_counter, kind="pressed_element"),
        _section_lines(tr("stats_system_actions"), system_action_counter),
        _section_lines(
            ui(
                "Professional annotations (manual marks for later professional review)",
                "Anotaciones profesionales (marcas manuales para revisión profesional posterior)",
            ),
            professional_annotation_counter or Counter(),
            kind="professional_annotation",
        ),
    ):
        lines.extend(section)
        lines.append("")
    lines.extend(_section_lines(tr("stats_top_cells"), key_counter))
    lines.append("")
    lines.extend(_section_lines(tr("stats_hotspots_used"), hotspot_counter or Counter()))
    lines.append("")
    lines.extend(_block(ui("Text Built Through Selections", "Texto construido mediante selecciones"), [
        f"- {tr('stats_words')}: {session_counters.get('total_words_inserted', 0)}",
        f"- {tr('stats_chars')}: {session_counters.get('total_characters_inserted', 0)}",
    ]))
    lines.extend(_section_lines(tr("stats_top_words"), word_counter))
    lines.append("")
    lines.extend(_block(ui("Visual Representation and Audio Output", "Representación visual y salida de audio"), [
        f"- {tr('stats_tts')}: {session_counters.get('total_tts_plays', 0)}",
        f"- {tr('stats_audio')}: {session_counters.get('total_audio_file_plays', 0)}",
    ]))
    for section in (
        _section_lines(tr("stats_representation_types"), representation_counter, kind="representation"),
        _section_lines(tr("stats_audio_sources"), audio_source_counter, kind="audio_source"),
    ):
        lines.extend(section)
        lines.append("")
    for section in (
        _section_lines(tr("stats_top_typologies"), typology_counter, kind="typology"),
        _section_lines(tr("stats_top_functions"), function_counter, kind="discourse"),
    ):
        lines.extend(section)
        lines.append("")
    lines.extend(_section_lines(tr("stats_scene_time"), scene_dwell_counter, kind="scene_time", scene_metadata=scene_metadata))
    lines.append("")
    lines.extend(_scene_interaction_lines(scene_interactions, scene_metadata=scene_metadata))
    return "\n".join(lines).strip()


def _summary_clipboard_text(summary: str) -> str:
    version = getattr(config, "APP_DISPLAY_VERSION", getattr(config, "APP_VERSION", ""))
    header = f"{getattr(config, 'APP_TITLE', 'CARLA')} {version}".strip()
    return f"{header}\n\n{summary}".strip()


def _copy_summary_to_clipboard(master, summary: str) -> None:
    master.clipboard_clear()
    master.clipboard_append(_summary_clipboard_text(summary))
    try:
        master.update()
    except Exception:
        pass


def show_session_stats_dialog(master, **kwargs):
    win = tk.Toplevel(master)
    win.title(tr("stats_title"))
    win.transient(master)
    win.grab_set()
    win.geometry("1020x780")
    win.minsize(840, 640)

    frame = ttk.Frame(win, padding=12)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text=tr("stats_header"), font=("Arial", 12, "bold")).pack(anchor="w")
    ttk.Label(frame, text=tr("stats_intro"), foreground="#555555").pack(anchor="w", pady=(0, 8))

    text_frame = ttk.Frame(frame)
    text_frame.pack(fill="both", expand=True)

    scrollbar = ttk.Scrollbar(text_frame, orient="vertical")
    text = tk.Text(text_frame, wrap="word", height=28, font=("Consolas", 10), yscrollcommand=scrollbar.set)
    scrollbar.config(command=text.yview)
    text.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    summary = _format_stats(**kwargs)
    text.insert("1.0", summary)
    text.tag_remove("sel", "1.0", tk.END)
    text.mark_set("insert", "1.0")
    text.configure(state="disabled")

    button_row = ttk.Frame(frame)
    button_row.pack(fill="x", pady=(10, 0))
    ttk.Button(button_row, text=tr("copy_summary"), command=lambda: _copy_summary_to_clipboard(win, summary)).pack(side="left")
    ttk.Button(button_row, text=tr("close"), command=win.destroy).pack(side="right")
    return win
