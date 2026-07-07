from __future__ import annotations

import csv
from collections import Counter

from app.i18n import tr
from app.services.dialog_service import DialogService
from app.ui.ui_research_diagnostics import show_research_diagnostics_dialog
from app.ui.ui_session_stats import show_session_stats_dialog
from app.ui_dialogs import UserSelectionDialog


class ResearchWorkflowService:
    """Coordinate research enablement, identity handling and research dialogs."""

    def __init__(self, research, users_manager, dialog_service: DialogService | None = None):
        self.research = research
        self.users_manager = users_manager
        self.dialogs = dialog_service or DialogService()

    def ensure_participant_policy(self, parent, select_user_callback) -> bool:
        if self.users_manager.current_user_id:
            try:
                self.research.set_participant_context(session_type="participant", is_anonymous=False)
            except Exception:
                pass
            return True

        choice = self.dialogs.confirm_yes_no_cancel(
            tr("research_user_prompt_title"),
            tr("research_user_prompt"),
            parent=parent,
        )
        if choice is None:
            return False
        if choice is True:
            select_user_callback()
            if self.users_manager.current_user_id:
                try:
                    self.research.set_participant_context(session_type="participant", is_anonymous=False)
                except Exception:
                    pass
                return True
            return False
        try:
            self.research.set_participant_context(session_type="test", is_anonymous=True)
        except Exception:
            pass
        return True

    def toggle_research(self, parent, current_enabled: bool, current_user_id: str, current_user_name: str, select_user_callback) -> bool | None:
        enabling = not current_enabled
        if enabling:
            if not self.ensure_participant_policy(parent, select_user_callback):
                return None
            self.research.start_new_session(reason="enable_research", write_previous=False)
        else:
            try:
                self.research.flush_session_if_needed(
                    user_id=current_user_id or "",
                    user_name=current_user_name or "",
                    reason="disable_research",
                )
            except Exception:
                pass
        self.research.set_enabled(enabling)
        return enabling

    def open_user_selection(self, parent, on_select) -> None:
        dlg = UserSelectionDialog(parent, self.users_manager, on_select)
        try:
            parent.wait_window(dlg)
        except Exception:
            pass

    def force_session_summary(self) -> dict:
        return self.research.force_write_summary(
            user_id=self.users_manager.current_user_id or "",
            user_name=self.users_manager.get_current_user_name() or "",
        )

    def identity_for_display(self) -> tuple[str, str]:
        ctx = self.research.get_participant_context()
        if bool(ctx.get("is_anonymous", True)) or str(ctx.get("session_type", "test")) == "test":
            return "", ""
        return self.users_manager.current_user_id or "", self.users_manager.get_current_user_name() or ""

    def professional_annotation_counter(self) -> Counter:
        allowed = {
            "communicative_turn",
            "correct_response",
            "incorrect_response",
            "undo_professional_annotation",
        }
        counter = Counter()
        path = getattr(self.research, "session_events_path", None)
        if not path:
            return counter
        try:
            with open(path, "r", encoding="utf-8", newline="") as fh:
                for row in csv.DictReader(fh):
                    action = str(row.get("action", "") or "").strip()
                    if action in allowed:
                        counter[action] += 1
        except Exception:
            return Counter()
        return counter


    def build_session_stats_payload(self, project_name: str, current_scene_index: int, total_scenes: int, rows: int, cols: int, mode: str) -> dict:
        session_context = self.research.get_participant_context()
        display_user_name = self.users_manager.get_current_user_name() or ""
        session_counters = dict(self.research.session_counters)
        session_counters["session_elapsed_s"] = self.research.get_session_elapsed_seconds()
        return {
            "project_name": project_name,
            "current_scene_index": current_scene_index,
            "current_scene_title": self.research.current_scene_title,
            "current_scene_topic": self.research.current_scene_topic,
            "total_scenes": total_scenes,
            "rows": rows,
            "cols": cols,
            "mode": mode,
            "research_enabled": self.research.research_enabled,
            "user_name": display_user_name or "—",
            "session_type": session_context.get("session_type", "test"),
            "is_anonymous": session_context.get("is_anonymous", True),
            "session_counters": session_counters,
            "word_counter": self.research.word_counter,
            "key_counter": self.research.key_counter,
            "hotspot_counter": self.research.hotspot_counter,
            "system_action_counter": self.research.system_action_counter,
            "pressed_element_counter": self.research.pressed_element_counter,
            "representation_counter": self.research.representation_counter,
            "typology_counter": self.research.typology_counter,
            "function_counter": self.research.function_counter,
            "audio_source_counter": self.research.audio_source_counter,
            "scene_dwell_counter": self.research._scene_dwell_counter,
            "scene_interactions": self.research._scene_interactions_snapshot(),
            "scene_metadata": self.research.scene_metadata_snapshot(),
            "professional_annotation_counter": self.professional_annotation_counter(),
        }

    def build_research_diagnostics_snapshot(self) -> dict:
        user_id, user_name = self.identity_for_display()
        return self.research.get_status_snapshot(
            user_id=user_id,
            user_name=user_name,
        )

    def show_session_stats(self, parent, project_name: str, current_scene_index: int, total_scenes: int, rows: int, cols: int, mode: str) -> None:
        session_context = self.research.get_participant_context()
        session_counters = dict(self.research.session_counters)
        session_counters["session_elapsed_s"] = self.research.get_session_elapsed_seconds()
        show_session_stats_dialog(
            parent,
            project_name=project_name,
            current_scene_index=current_scene_index,
            current_scene_title=self.research.current_scene_title,
            current_scene_topic=self.research.current_scene_topic,
            total_scenes=total_scenes,
            rows=rows,
            cols=cols,
            mode=mode,
            research_enabled=self.research.research_enabled,
            user_name=self.users_manager.get_current_user_name() or "—",
            session_type=session_context.get("session_type", "test"),
            is_anonymous=session_context.get("is_anonymous", True),
            session_counters=session_counters,
            word_counter=self.research.word_counter,
            key_counter=self.research.key_counter,
            hotspot_counter=self.research.hotspot_counter,
            system_action_counter=self.research.system_action_counter,
            pressed_element_counter=self.research.pressed_element_counter,
            representation_counter=self.research.representation_counter,
            typology_counter=self.research.typology_counter,
            function_counter=self.research.function_counter,
            audio_source_counter=self.research.audio_source_counter,
            scene_dwell_counter=self.research._scene_dwell_counter,
            scene_interactions=self.research._scene_interactions_snapshot(),
            scene_metadata=self.research.scene_metadata_snapshot(),
            professional_annotation_counter=self.professional_annotation_counter(),
        )

    def show_research_diagnostics(self, parent) -> None:
        user_id, user_name = self.identity_for_display()
        snapshot = self.research.get_status_snapshot(
            user_id=user_id,
            user_name=user_name,
        )
        show_research_diagnostics_dialog(parent, snapshot)
