from __future__ import annotations

import tkinter as tk
import uuid
from tkinter import filedialog, ttk

from PIL import Image, ImageDraw, ImageTk

from app import config
from app.audio import AudioManager
from app.controller import AppController
from app.models import CellData, HotspotData, Scene, StoryProject
from app.research import ResearchLogger
from app.ui_cells import CellWidget
from app.ui_dialogs import CellEditorDialog, GridSettingsDialog, HotspotEditorDialog, SceneEditorDialog, UserSelectionDialog
from app.ui.ui_scene_manager import SceneManagerPanel
from app.ui.ui_text_style import TextStyleDialog
from app.ui.ui_storyboard import StoryboardDialog
from app.ui.ui_research_diagnostics import show_research_diagnostics_dialog
from app.ui.ui_session_stats import show_session_stats_dialog
from app.users import UsersManager
from app.utils import ensure_dirs, maximize_window
from app.i18n import default_project_name, load_saved_language, set_language, tr
from app.services.session_service import SessionService
from app.services.project_workflow_service import ProjectWorkflowService
from app.services.scene_workflow_service import SceneWorkflowService
from app.services.cell_workflow_service import CellWorkflowService
from app.services.research_workflow_service import ResearchWorkflowService
from app.services.ui_state_service import UIStateService
from app.services.scene_image_view_service import SceneImageViewService
from app.services.lifecycle_service import LifecycleService
from app.services.dialog_service import DialogService


class CarlaApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        load_saved_language()
        self.root.title(f"{config.APP_TITLE} {getattr(config, 'APP_DISPLAY_VERSION', config.APP_VERSION)}")
        maximize_window(self.root)

        ensure_dirs(
            config.DATA_DIR,
            config.PROJECTS_DIR,
            config.LOGS_DIR,
            config.ASSETS_ICONS_DIR,
            config.ASSETS_IMAGES_DIR,
            config.AUDIO_DIR,
        )

        self.audio = AudioManager()
        self.users_manager = UsersManager(users_csv_path=config.USERS_CSV)
        self.users_manager.load_users_from_csv()
        self.research = ResearchLogger(
            logs_dir=config.LOGS_DIR,
            schema_version=config.RESEARCH_SCHEMA_VERSION,
            ui_language=getattr(config, "CURRENT_UI_LANGUAGE", getattr(config, "DEFAULT_UI_LANGUAGE", "es")),
            app_name=config.APP_TITLE,
            app_version=config.APP_VERSION,
            author=config.AUTHOR,
        )
        self.research.set_enabled(False, silent=True)
        self.research.set_session_context(mode="Therapist", layout_file="carla")

        self.controller = AppController()
        self.dialogs = DialogService()
        self.session_service = SessionService(self.controller, self.audio, self.research, self.users_manager)
        self.project_workflow = ProjectWorkflowService(self.controller, self.research, self.session_service)
        self.scene_workflow = SceneWorkflowService(self.controller)
        self.cell_workflow = CellWorkflowService(self.controller, self.session_service)
        self.research_workflow = ResearchWorkflowService(self.research, self.users_manager, self.dialogs)
        self.ui_state_service = UIStateService(self.controller)
        self.scene_image_view = SceneImageViewService()
        self.lifecycle_service = LifecycleService(self.audio, self.users_manager, self.research)
        self.scene_image_original = None
        self.scene_photo = None
        self.scene_render_info = None
        self.cell_widgets: list[CellWidget] = []
        self._action_button_photos: dict[str, ImageTk.PhotoImage] = {}
        self._toolbar_mode_photo: ImageTk.PhotoImage | None = None
        self._scene_properties_photo: ImageTk.PhotoImage | None = None
        self.thumbnail_window_start = 0
        self.thumbnail_visible_count = 8
        self.thumbnail_bar_visible = tk.BooleanVar(value=True)
        self.hotspot_overlay_visible = tk.BooleanVar(value=False)
        self._thumbnail_photos: list[ImageTk.PhotoImage | None] = []
        self.hotspot_edit_mode = False
        self.hotspot_tool_mode = "select"
        self.hotspot_edit_enabled_var = tk.BooleanVar(value=False)
        self.hotspot_drag_start = None
        self.hotspot_drag_state = None
        self.hotspot_preview_rect = None
        self.selected_hotspot_id = ""
        self.active_hotspot_id = ""
        self._active_hotspot_after_id = None

        self._build_menu()
        self._build_layout()
        self._create_cells()
        self._apply_grid_layout()
        self._refresh_all()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _ask_open_filename(self, **kwargs):
        return filedialog.askopenfilename(parent=self.root, **kwargs)

    def _ask_save_filename(self, **kwargs):
        return filedialog.asksaveasfilename(parent=self.root, **kwargs)

    # ------------------------------
    # UI construction
    # ------------------------------
    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label=tr("new_project"), command=self.new_project)
        file_menu.add_command(label=tr("open_project"), command=self.open_project)
        file_menu.add_command(label=tr("save_project"), command=self.save_project)
        file_menu.add_command(label=tr("save_project_as"), command=self.save_project_as)
        file_menu.add_separator()
        file_menu.add_command(label=tr("exit"), command=self.on_close)
        menubar.add_cascade(label=tr("menu_file"), menu=file_menu)

        mode_menu = tk.Menu(menubar, tearoff=0)
        mode_menu.add_command(label=tr("mode_design"), command=lambda: self.set_mode("design"))
        mode_menu.add_command(label=tr("mode_user"), command=lambda: self.set_mode("user"))
        menubar.add_cascade(label=tr("menu_mode"), menu=mode_menu)

        scene_menu = tk.Menu(menubar, tearoff=0)
        scene_menu.add_command(label=tr("scene_properties"), command=self.edit_scene)
        scene_menu.add_command(label=tr("configure_grid"), command=self.configure_grid)
        scene_menu.add_command(label=tr("scene_panel"), command=self.open_storyboard)
        scene_menu.add_separator()
        scene_menu.add_checkbutton(label=tr("edit_hotspots"), variable=self.hotspot_edit_enabled_var, command=self.toggle_hotspot_edit_mode)
        scene_menu.add_command(label=tr("edit_selected_hotspot"), command=self.edit_selected_hotspot)
        scene_menu.add_command(label=tr("delete_selected_hotspot"), command=self.delete_selected_hotspot)
        scene_menu.add_separator()
        scene_menu.add_command(label=tr("add_scene"), command=self.add_scene)
        scene_menu.add_command(label=tr("duplicate_scene"), command=self.duplicate_scene)
        scene_menu.add_command(label=tr("delete_scene"), command=self.delete_scene)
        scene_menu.add_separator()
        scene_menu.add_command(label=tr("previous_scene"), command=self.previous_scene)
        scene_menu.add_command(label=tr("next_scene"), command=self.next_scene)
        scene_menu.add_command(label=tr("play_scene_audio"), command=self.play_scene_audio)
        menubar.add_cascade(label=tr("menu_scene"), menu=scene_menu)

        research_menu = tk.Menu(menubar, tearoff=0)
        research_menu.add_command(label=tr("toggle_research"), command=self.toggle_research)
        research_menu.add_command(label=tr("select_user"), command=self.select_user)
        research_menu.add_command(label=tr("session_stats"), command=self.show_session_stats)
        research_menu.add_command(label=tr("research_diagnostics"), command=self.show_research_diagnostics)
        research_menu.add_command(label=tr("save_session_summary"), command=self.force_session_summary)
        menubar.add_cascade(label=tr("menu_research"), menu=research_menu)
        self.research_menu = research_menu

        language_menu = tk.Menu(menubar, tearoff=0)
        language_menu.add_command(label=tr("lang_es"), command=lambda: self.set_language("es"))
        language_menu.add_command(label=tr("lang_en"), command=lambda: self.set_language("en"))
        menubar.add_cascade(label=tr("menu_language"), menu=language_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label=tr("about"), command=self.show_about)
        menubar.add_cascade(label=tr("menu_help"), menu=help_menu)

        self.root.config(menu=menubar)
        self.menubar = menubar

    def _build_layout(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)
        self.root.rowconfigure(2, weight=0)

        self.toolbar = ttk.Frame(self.root, padding=(12, 4, 12, 2))
        self.toolbar.grid(row=0, column=0, sticky="ew")
        self.toolbar.columnconfigure(0, weight=1)

        self.project_label_var = tk.StringVar()
        self.scene_label_var = tk.StringVar()
        self.mode_label_var = tk.StringVar()
        self.grid_label_var = tk.StringVar()
        self.user_label_var = tk.StringVar(value=tr("user_status", user="—"))
        self.research_label_var = tk.StringVar(value=tr("research_status", state=tr("state_off")))

        self.project_status_label = ttk.Label(self.toolbar, textvariable=self.project_label_var, font=("Arial", 13, "bold"))
        self.project_status_label.grid(row=0, column=0, sticky="w")
        self.thumbnail_toggle = ttk.Checkbutton(
            self.toolbar,
            text=tr("navigation_bar"),
            variable=self.thumbnail_bar_visible,
            command=self._toggle_thumbnail_bar,
        )
        self.thumbnail_toggle.grid(row=0, column=1, sticky="w", padx=(12, 0))
        self.hotspot_overlay_toggle = ttk.Checkbutton(
            self.toolbar,
            text=tr("show_hotspots"),
            variable=self.hotspot_overlay_visible,
            command=self._toggle_hotspot_overlay,
        )
        self.hotspot_overlay_toggle.grid(row=0, column=2, sticky="w", padx=(12, 0))
        self.scene_status_label = ttk.Label(self.toolbar, textvariable=self.scene_label_var)
        self.scene_status_label.grid(row=0, column=3, sticky="w", padx=(12, 0))
        self.mode_status_label = ttk.Label(self.toolbar, textvariable=self.mode_label_var)
        self.mode_status_label.grid(row=0, column=4, sticky="w", padx=(12, 0))
        self.grid_status_label = ttk.Label(self.toolbar, textvariable=self.grid_label_var)
        self.grid_status_label.grid(row=0, column=5, sticky="w", padx=(12, 0))
        self.user_label = ttk.Label(self.toolbar, textvariable=self.user_label_var)
        self.user_label.grid(row=0, column=6, sticky="w", padx=(12, 0))
        self.research_label = ttk.Label(self.toolbar, textvariable=self.research_label_var)
        # Research status is shown by the ON/OFF button to avoid duplicated information.
        self.research_label.grid_remove()
        self.research_quick_button = tk.Button(
            self.toolbar,
            command=self.toggle_research,
            width=7,
            height=1,
            relief=tk.RAISED,
            bd=1,
            font=("Arial", 9, "bold"),
            bg="#e6eaf2",
            activebackground="#d6dcea",
            fg="#111111",
            activeforeground="#111111",
            cursor="hand2",
            takefocus=0,
        )
        self.research_quick_button.grid(row=0, column=7, sticky="e", padx=(12, 0))
        self.mode_quick_button = tk.Button(
            self.toolbar,
            command=self._handle_mode_quick_button,
            width=4,
            height=1,
            relief=tk.RIDGE,
            bd=1,
            font=("Arial", 10, "bold"),
            bg="#edf2f7",
            activebackground="#dbe6f2",
            fg="#111111",
            activeforeground="#111111",
            cursor="hand2",
            takefocus=0,
            padx=2,
            pady=0,
        )
        self.mode_quick_button.grid(row=0, column=8, sticky="e", padx=(8, 0))
        self.professional_annotation_bar = ttk.Frame(self.toolbar, width=390, height=28)
        self.professional_annotation_bar.grid_propagate(False)
        self.professional_annotation_bar.grid(row=0, column=1, columnspan=5, sticky="w", padx=(12, 0))
        self.professional_annotation_buttons: dict[str, tk.Button] = {}
        annotation_buttons = (
            ("communicative_turn", "annotation_turn_button"),
            ("correct_response", "annotation_adequate_button"),
            ("incorrect_response", "annotation_review_button"),
            ("undo_professional_annotation", "annotation_undo_button"),
        )
        self.professional_annotation_label_keys = dict(annotation_buttons)
        for idx, (annotation, label_key) in enumerate(annotation_buttons):
            button = tk.Button(
                self.professional_annotation_bar,
                text=tr(label_key),
                command=lambda name=annotation: self._log_professional_annotation(name),
                relief=tk.RIDGE,
                bd=1,
                font=("Arial", 9),
                bg="#f5f5f5",
                activebackground="#e8edf5",
                fg="#222222",
                activeforeground="#111111",
                cursor="hand2",
                takefocus=0,
                padx=6,
                pady=1,
            )
            button.grid(row=0, column=idx, sticky="w", padx=(0, 4))
            self.professional_annotation_buttons[annotation] = button
        self.professional_annotation_bar.grid_remove()

        self.main = ttk.Frame(self.root, padding=(12, 2, 12, 6))
        self.main.grid(row=1, column=0, sticky="nsew")
        self.main.columnconfigure(0, weight=config.LEFT_PANEL_WEIGHT)
        self.main.columnconfigure(1, weight=config.RIGHT_PANEL_WEIGHT)
        self.main.rowconfigure(0, weight=0)
        self.main.rowconfigure(1, weight=1)
        self.main.bind("<Configure>", self._on_main_resize)

        self.thumbnail_bar = ttk.Frame(self.main, relief=tk.SOLID, borderwidth=1)
        self.thumbnail_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        self.thumbnail_bar.grid_propagate(False)
        self.thumbnail_bar.columnconfigure(0, weight=0)
        self.thumbnail_bar.columnconfigure(1, weight=1)
        self.thumbnail_bar.columnconfigure(2, weight=0)
        self.thumbnail_bar.rowconfigure(0, weight=1)

        self.thumbnail_prev_button = ttk.Button(self.thumbnail_bar, text="◀", width=3, command=lambda: self._shift_thumbnail_window(-1))
        self.thumbnail_prev_button.grid(row=0, column=0, sticky="ns")

        self.thumbnail_items_frame = ttk.Frame(self.thumbnail_bar)
        self.thumbnail_items_frame.grid(row=0, column=1, sticky="nsew", padx=4)
        for col in range(self.thumbnail_visible_count):
            self.thumbnail_items_frame.columnconfigure(col, weight=0)
        self.thumbnail_items_frame.columnconfigure(self.thumbnail_visible_count + 1, weight=1)
        self.thumbnail_items_frame.rowconfigure(0, weight=1)
        self.thumbnail_slots: list[dict[str, tk.Widget]] = []
        for col in range(self.thumbnail_visible_count):
            outer = tk.Frame(self.thumbnail_items_frame, bd=1, relief=tk.SOLID, bg="#cfcfcf", highlightthickness=0)
            outer.grid(row=0, column=col, sticky="nsew", padx=3, pady=3)
            outer.grid_propagate(False)
            label = tk.Label(outer, text="", bg="#eeeeee", bd=0)
            label.place(relx=0.5, rely=0.5, anchor="center", relwidth=1.0, relheight=1.0)
            self.thumbnail_slots.append({"outer": outer, "label": label})

        self.thumbnail_next_button = ttk.Button(self.thumbnail_bar, text="▶", width=3, command=lambda: self._shift_thumbnail_window(1))
        self.thumbnail_next_button.grid(row=0, column=2, sticky="ns")
        self.thumbnail_add_tile = tk.Frame(
            self.thumbnail_items_frame,
            bd=1,
            relief=tk.SOLID,
            bg="#eeeeee",
            highlightthickness=1,
            highlightbackground="#cfcfcf",
            highlightcolor="#cfcfcf",
            cursor="hand2",
        )
        self.thumbnail_add_tile.grid_propagate(False)
        self.thumbnail_add_symbol = tk.Label(
            self.thumbnail_add_tile,
            text="+",
            bg="#eeeeee",
            fg="#333333",
            font=("Arial", 28, "bold"),
            cursor="hand2",
        )
        self.thumbnail_add_symbol.place(relx=0.5, rely=0.42, anchor="center")
        self.thumbnail_add_text = tk.Label(
            self.thumbnail_add_tile,
            text=tr("add_scene"),
            bg="white",
            fg="#222222",
            font=("Arial", 8, "bold"),
            anchor="center",
            cursor="hand2",
        )
        self.thumbnail_add_text.place(relx=0.5, rely=0.88, anchor="center", relwidth=0.98, relheight=0.22)
        for widget in (self.thumbnail_add_tile, self.thumbnail_add_symbol, self.thumbnail_add_text):
            widget.bind("<Button-1>", lambda _e: self.add_scene())

        self.left_panel = ttk.Frame(self.main)
        self.left_panel.grid(row=1, column=0, sticky="nsew", padx=(0, 4))
        self.left_panel.grid_propagate(False)
        self.left_panel.columnconfigure(0, weight=1)
        self.left_panel.rowconfigure(0, weight=1)
        self.left_panel.rowconfigure(1, weight=0, minsize=44)

        self.scene_title_var = tk.StringVar(value="")

        self.scene_image_frame = ttk.Frame(self.left_panel, relief=tk.SOLID, borderwidth=2)
        self.scene_image_frame.grid(row=0, column=0, sticky="nsew")
        self.scene_image_frame.grid_propagate(False)
        self.scene_image_frame.columnconfigure(0, weight=0, minsize=58)
        self.scene_image_frame.columnconfigure(1, weight=1)
        self.scene_image_frame.rowconfigure(0, weight=1)

        self.hotspot_tools_rail = tk.Frame(
            self.scene_image_frame,
            width=58,
            bg=self._panel_bg(),
            bd=0,
        )
        self.hotspot_tools_rail.grid(row=0, column=0, sticky="ns")
        self.hotspot_tools_rail.grid_propagate(False)

        self.scene_image_label = ttk.Label(self.scene_image_frame, anchor="center", text=tr("scene_no_image"))
        self.scene_image_label.grid(row=0, column=1, sticky="nsew")
        self.scene_image_label.bind("<Configure>", self._on_scene_image_configure)
        self.scene_image_label.bind("<Button-1>", self._on_scene_click)
        self.scene_image_label.bind("<B1-Motion>", self._on_scene_drag)
        self.scene_image_label.bind("<ButtonRelease-1>", self._on_scene_release)
        self.scene_image_label.bind("<Button-3>", self._on_scene_right_click)
        self.scene_image_label.bind("<Motion>", self._on_scene_motion)
        self.scene_image_label.bind("<Leave>", self._on_scene_leave)

        self.hotspot_tool_buttons: dict[str, tk.Button] = {}
        self._hotspot_tool_photos: dict[str, ImageTk.PhotoImage] = {}
        self._build_hotspot_tool_buttons()
        self._scene_audio_overlay_photo = self._load_plain_icon("altavoz_scene", 30, 36)
        if self._scene_audio_overlay_photo is None:
            self._scene_audio_overlay_photo = self._load_plain_icon("altavoz", 30, 36)
        self.scene_audio_overlay_button = tk.Button(
            self.scene_image_frame,
            image=self._scene_audio_overlay_photo if self._scene_audio_overlay_photo is not None else "",
            text="" if self._scene_audio_overlay_photo is not None else tr("scene_audio"),
            command=self._handle_scene_audio_overlay,
            width=36,
            height=36,
            relief=tk.FLAT,
            bd=0,
            bg=self._panel_bg(),
            activebackground=self._panel_bg(),
            cursor="hand2",
            takefocus=1,
        )
        self._scene_properties_overlay_photo = self._load_plain_icon("gear_fine_36", 24, 30)
        self.scene_properties_overlay_button = tk.Button(
            self.scene_image_frame,
            image=self._scene_properties_overlay_photo if self._scene_properties_overlay_photo is not None else "",
            text="" if self._scene_properties_overlay_photo is not None else tr("scene_properties"),
            command=self.edit_scene,
            width=34,
            height=34,
            relief=tk.RAISED,
            bd=1,
            cursor="hand2",
            takefocus=1,
        )

        self.scene_controls = SceneManagerPanel(
            self.left_panel,
            on_previous=self.previous_scene,
            on_play_scene=self.play_scene_audio,
            on_edit_scene=self.edit_scene,
            on_next=self.next_scene,
            on_scene_change=self._handle_scene_change,
            on_add_scene=self.add_scene,
            on_duplicate_scene=self.duplicate_scene,
            on_delete_scene=self.delete_scene,
            on_grid_change=self._handle_grid_change,
            on_text_style=self.configure_text_style,
            on_storyboard=self.open_storyboard,
        )
        self.scene_controls.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        self._scene_properties_photo = self._load_plain_icon("gear_fine_36", 18, 20)
        if self._scene_properties_photo is not None:
            self.scene_controls.set_scene_properties_icon(self._scene_properties_photo)
        self._scene_audio_photo = self._load_plain_icon("altavoz", 18, 20)
        if self._scene_audio_photo is not None:
            self.scene_controls.set_scene_audio_icon(self._scene_audio_photo)
        self.prev_button = self.scene_controls.prev_button
        self.play_scene_button = self.scene_controls.play_scene_button
        self.scene_properties_button = self.scene_controls.scene_properties_button
        self.next_button = self.scene_controls.next_button

        self.right_panel = ttk.Frame(self.main)
        self.right_panel.grid(row=1, column=1, sticky="nsew")
        self.right_panel.grid_propagate(False)

        # Keep the established communication area independent from scene-layout changes.
        bottom = ttk.Frame(self.root, padding=(12, 2, 12, 10))
        bottom.grid(row=2, column=0, sticky="ew")
        bottom.columnconfigure(0, weight=1)
        bottom.rowconfigure(0, weight=1)

        message_area = ttk.Frame(bottom)
        message_area.grid(row=0, column=0, sticky="ew")
        message_area.columnconfigure(0, weight=1)
        message_area.columnconfigure(1, weight=0)
        message_area.rowconfigure(0, weight=1)

        self.output_text_container = tk.Frame(
            message_area,
            bg="white",
            highlightthickness=1,
            highlightbackground="#dcdcdc",
            highlightcolor="#dcdcdc",
            bd=0,
        )
        self.output_text_container.grid(row=0, column=0, sticky="nsew")

        self.output_text = tk.Text(
            self.output_text_container,
            height=4,
            wrap="word",
            font=("Arial", 15),
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=0,
            bg="white",
            fg="#111111",
            insertbackground="#111111",
            spacing1=2,
            spacing2=1,
            spacing3=2,
        )
        self.output_text.pack(fill="both", expand=True, padx=10, pady=6)
        self.output_text.configure(state=tk.NORMAL)
        self.output_text.bind("<Button-1>", lambda _e: self.output_text.focus_set(), add="+")
        self.output_text.bind("<KeyRelease>", lambda _e: self._sync_research_text())
        self.output_text.bind("<<Paste>>", lambda _e: self.root.after(10, self._sync_research_text))

        controls = ttk.Frame(message_area, padding=(8, 0, 0, 0))
        controls.grid(row=0, column=1, sticky="ns")
        for col in range(3):
            controls.columnconfigure(col, weight=0)
        controls.rowconfigure(0, weight=1)

        button_options = dict(
            bg="white",
            activebackground="white",
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            highlightbackground="#dcdcdc",
            highlightcolor="#dcdcdc",
            takefocus=1,
            padx=4,
            pady=0,
            cursor="hand2",
        )
        self.message_speak_button = tk.Button(controls, command=self._speak_output_text, **button_options)
        self.message_speak_button.grid(row=0, column=0, sticky="ns", padx=(0, 4), pady=0)
        self.message_backspace_button = tk.Button(controls, command=self._backspace_output_text, **button_options)
        self.message_backspace_button.grid(row=0, column=1, sticky="ns", padx=(0, 4), pady=0)
        self.message_clear_button = tk.Button(controls, command=self._clear_output_text, **button_options)
        self.message_clear_button.grid(row=0, column=2, sticky="ns", pady=0)

        self._refresh_action_buttons()

    def _generate_backspace_icon(self, icon_path: str, size: int = 256) -> None:
        try:
            image = Image.new("RGBA", (size, size), (255, 255, 255, 0))
            draw = ImageDraw.Draw(image)
            margin = max(18, size // 10)
            radius = max(6, size // 40)
            tip_x = margin
            mid_y = size // 2
            body_left = margin + size // 5
            body_right = size - margin
            top = margin + size // 8
            bottom = size - margin - size // 8
            points = [
                (tip_x, mid_y),
                (body_left, top),
                (body_right, top),
                (body_right, bottom),
                (body_left, bottom),
            ]
            draw.rounded_rectangle((body_left, top, body_right, bottom), radius=radius, outline="black", width=max(10, size // 18))
            draw.polygon(points, outline="black", fill=None)
            draw.line((tip_x, mid_y, body_left, top), fill="black", width=max(10, size // 18))
            draw.line((tip_x, mid_y, body_left, bottom), fill="black", width=max(10, size // 18))
            cross_margin = size // 7
            x1 = body_left + cross_margin
            y1 = top + cross_margin
            x2 = body_right - cross_margin
            y2 = bottom - cross_margin
            cross_w = max(12, size // 16)
            draw.line((x1, y1, x2, y2), fill="black", width=cross_w)
            draw.line((x1, y2, x2, y1), fill="black", width=cross_w)
            image.save(str(icon_path))
        except Exception:
            pass

    def _load_action_icon(self, icon_name: str, icon_size: int) -> ImageTk.PhotoImage | None:
        icon_path = config.ASSETS_ICONS_DIR / f"{icon_name}.png"
        if icon_name == "backspace" and not icon_path.exists():
            self._generate_backspace_icon(icon_path)
        if not icon_path.exists():
            return None
        try:
            image = Image.open(str(icon_path)).convert("RGBA")
            image.thumbnail((icon_size, icon_size), Image.LANCZOS)
            canvas = Image.new("RGBA", (icon_size, icon_size), (255, 255, 255, 0))
            offset = ((icon_size - image.width) // 2, (icon_size - image.height) // 2)
            canvas.paste(image, offset, image if image.mode == "RGBA" else None)
            return ImageTk.PhotoImage(canvas)
        except Exception:
            return None

    def _set_action_button_icon(self, button, icon_name: str, fallback_text: str, icon_size: int = 66) -> None:
        photo = self._load_action_icon(icon_name, icon_size)
        if photo is not None:
            self._action_button_photos[icon_name] = photo
            button.configure(image=photo, text="", compound="center")
        else:
            button.configure(image="", text=fallback_text, width=6)

    def _panel_bg(self) -> str:
        try:
            return str(self.root.cget("background"))
        except Exception:
            return "#f0f0f0"

    def _load_plain_icon(self, icon_name: str, icon_size: int, canvas_size: int | None = None) -> ImageTk.PhotoImage | None:
        icon_path = config.ASSETS_ICONS_DIR / f"{icon_name}.png"
        if not icon_path.exists():
            return None
        try:
            canvas_size = int(canvas_size or icon_size)
            image = Image.open(str(icon_path)).convert("RGBA")
            image.thumbnail((icon_size, icon_size), Image.LANCZOS)
            canvas = Image.new("RGBA", (canvas_size, canvas_size), (255, 255, 255, 0))
            offset = ((canvas_size - image.width) // 2, (canvas_size - image.height) // 2)
            canvas.paste(image, offset, image)
            return ImageTk.PhotoImage(canvas)
        except Exception:
            return None

    def _build_hotspot_tool_buttons(self) -> None:
        specs = [
            ("add", "hotspot_add", tr("new_hotspot"), self.activate_hotspot_create_tool),
            ("select", "hotspot_select", tr("select_move_hotspot"), self.activate_hotspot_select_tool),
            ("edit", "hotspot_edit", tr("edit_selected_hotspot"), self.edit_selected_hotspot),
            ("delete", "hotspot_delete", tr("delete_selected_hotspot"), self.delete_selected_hotspot),
        ]
        for row, (key, icon_name, label, command) in enumerate(specs):
            photo = self._load_plain_icon(icon_name, 36, 42)
            if photo is not None:
                self._hotspot_tool_photos[key] = photo
            btn = tk.Button(
                self.hotspot_tools_rail,
                image=photo if photo is not None else "",
                text="" if photo is not None else label,
                command=command,
                width=42,
                height=42,
                relief=tk.FLAT,
                bd=0,
                highlightthickness=0,
                padx=0,
                pady=0,
                bg=self._panel_bg(),
                activebackground=self._panel_bg(),
                cursor="hand2",
                takefocus=0,
            )
            btn.grid(row=row, column=0, padx=8, pady=(10 if row == 0 else 0, 6))
            self.hotspot_tool_buttons[key] = btn

    def _refresh_hotspot_tools_visibility(self) -> None:
        if not hasattr(self, "hotspot_tools_rail"):
            return
        if self.current_mode == "design":
            self.scene_image_frame.columnconfigure(0, minsize=58)
            self.hotspot_tools_rail.grid()
        else:
            self.hotspot_tools_rail.grid_remove()
            self.scene_image_frame.columnconfigure(0, minsize=0)

    def _refresh_scene_audio_overlay(self) -> None:
        if not hasattr(self, "scene_audio_overlay_button"):
            return
        has_scene_audio = bool(str(getattr(self.current_scene, "scene_audio", "") or "").strip())
        show_scene_audio = self.current_mode == "user" and has_scene_audio
        if show_scene_audio:
            self.scene_audio_overlay_button.configure(
                state=tk.NORMAL,
                cursor="hand2",
            )
            self.scene_audio_overlay_button.place(relx=1.0, rely=1.0, x=-12, y=-12, anchor="se")
            self.scene_audio_overlay_button.lift()
        else:
            self.scene_audio_overlay_button.place_forget()
        if hasattr(self, "scene_properties_overlay_button"):
            if self.current_mode == "design":
                self.scene_properties_overlay_button.place(relx=1.0, rely=1.0, x=-12, y=-12, anchor="se")
                self.scene_properties_overlay_button.lift()
            else:
                self.scene_properties_overlay_button.place_forget()

    def _handle_scene_audio_overlay(self) -> None:
        if not bool(str(getattr(self.current_scene, "scene_audio", "") or "").strip()):
            return
        self.play_scene_audio()

    def _on_scene_image_configure(self, _event=None) -> None:
        self._render_scene_image()
        self._refresh_scene_audio_overlay()

    def _enable_hotspot_editing(self, tool_mode: str = "select") -> None:
        if self.current_mode != "design":
            self.set_mode("design")
        self.hotspot_tool_mode = tool_mode
        self.hotspot_edit_enabled_var.set(True)
        self.hotspot_edit_mode = True
        self.hotspot_drag_start = None
        self.hotspot_drag_state = None
        self.hotspot_preview_rect = None
        self._render_scene_image()
        self._update_scene_cursor()

    def _refresh_action_buttons(self) -> None:
        self._set_action_button_icon(self.message_speak_button, "altavoz", tr("read"), icon_size=66)
        self._set_action_button_icon(self.message_backspace_button, "backspace", tr("delete"), icon_size=66)
        self._set_action_button_icon(self.message_clear_button, "papelera", tr("clear"), icon_size=66)

    def _refresh_research_quick_button(self) -> None:
        if not hasattr(self, "research_quick_button"):
            return
        enabled = bool(getattr(self.research, "research_enabled", False))
        self.research_quick_button.configure(
            text="ON" if enabled else "OFF",
            bg="#d8ead8" if enabled else "#e6eaf2",
            activebackground="#c7dfc7" if enabled else "#d6dcea",
        )

    def _refresh_professional_annotation_bar(self) -> None:
        if not hasattr(self, "professional_annotation_bar"):
            return
        is_user_mode = self.current_mode == "user"
        enabled = is_user_mode and bool(getattr(self.research, "research_enabled", False))
        if is_user_mode:
            self.professional_annotation_bar.grid(row=0, column=1, columnspan=5, sticky="w", padx=(12, 0))
            for button in getattr(self, "professional_annotation_buttons", {}).values():
                button.configure(state=tk.NORMAL if enabled else tk.DISABLED)
        else:
            self.professional_annotation_bar.grid_remove()

    def _refresh_translated_static_controls(self) -> None:
        if hasattr(self, "thumbnail_toggle"):
            self.thumbnail_toggle.configure(text=tr("navigation_bar"))
        if hasattr(self, "hotspot_overlay_toggle"):
            self.hotspot_overlay_toggle.configure(text=tr("show_hotspots"))
        if hasattr(self, "thumbnail_add_text"):
            self.thumbnail_add_text.configure(text=tr("add_scene"))
        for annotation, button in getattr(self, "professional_annotation_buttons", {}).items():
            key = getattr(self, "professional_annotation_label_keys", {}).get(annotation)
            if key:
                button.configure(text=tr(key))

    def _refresh_toolbar_mode_button(self) -> None:
        if not hasattr(self, "mode_quick_button"):
            return
        if self.current_mode == "design":
            photo = self._load_action_icon("mode_user_play_bw", 22)
            self._toolbar_mode_photo = photo
            self.mode_quick_button.configure(
                image=photo if photo is not None else "",
                text="" if photo is not None else "▶",
                command=self.return_to_user_mode,
                bg="#edf2f7",
                activebackground="#dbe6f2",
                width=34 if photo is not None else 4,
                height=24 if photo is not None else 1,
            )
        else:
            photo = self._load_action_icon("gear_fine_36", 22)
            self._toolbar_mode_photo = photo
            self.mode_quick_button.configure(
                image=photo if photo is not None else "",
                text="" if photo is not None else "⚙",
                command=self.modify_current_scene,
                bg="#f2eee6",
                activebackground="#e6dccb",
                width=34 if photo is not None else 4,
                height=24 if photo is not None else 1,
            )

    def _handle_mode_quick_button(self) -> None:
        if self.current_mode == "design":
            self.return_to_user_mode()
        else:
            self.modify_current_scene()

    def modify_current_scene(self) -> None:
        if self.current_mode != "design":
            self.set_mode("design")
        self.activate_hotspot_create_tool()

    def return_to_user_mode(self) -> None:
        self.hotspot_drag_start = None
        self.hotspot_drag_state = None
        self.hotspot_preview_rect = None
        self.hotspot_edit_mode = False
        self.hotspot_edit_enabled_var.set(False)
        self.set_mode("user")

    def activate_hotspot_create_tool(self) -> None:
        self._enable_hotspot_editing("create")

    def activate_hotspot_select_tool(self) -> None:
        self._enable_hotspot_editing("select")

    def _shift_thumbnail_window(self, delta: int) -> None:
        max_start = max(0, len(self.project.scenes) - self.thumbnail_visible_count)
        new_start = max(0, min(max_start, self.thumbnail_window_start + delta))
        if new_start != self.thumbnail_window_start:
            self.thumbnail_window_start = new_start
            self._render_scene_thumbnails()

    def _ensure_active_thumbnail_visible(self) -> None:
        if self.current_scene_index < self.thumbnail_window_start:
            self.thumbnail_window_start = self.current_scene_index
        elif self.current_scene_index >= self.thumbnail_window_start + self.thumbnail_visible_count:
            self.thumbnail_window_start = self.current_scene_index - self.thumbnail_visible_count + 1
        max_start = max(0, len(self.project.scenes) - self.thumbnail_visible_count)
        self.thumbnail_window_start = max(0, min(max_start, self.thumbnail_window_start))

    def _build_thumbnail_placeholder(self, width: int, height: int) -> Image.Image:
        image = Image.new("RGB", (max(width, 40), max(height, 30)), "#ebebeb")
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, image.width - 1, image.height - 1), outline="#d0d0d0")
        return image

    def _load_thumbnail_image(self, scene: Scene, width: int, height: int) -> Image.Image:
        path = getattr(scene, "background_image", "")
        if path:
            try:
                image = Image.open(path).convert("RGB")
                image.thumbnail((max(width - 8, 40), max(height - 8, 30)), Image.LANCZOS)
                return image
            except Exception:
                pass
        return self._build_thumbnail_placeholder(width, height)

    def _set_thumbnail_active_style(self, outer: tk.Frame, is_active: bool) -> None:
        if is_active:
            outer.configure(bg="#2f5fa7", highlightthickness=2, highlightbackground="#2f5fa7", highlightcolor="#2f5fa7")
        else:
            outer.configure(bg="#cfcfcf", highlightthickness=1, highlightbackground="#cfcfcf", highlightcolor="#cfcfcf")

    def _render_scene_thumbnails(self) -> None:
        if not hasattr(self, "thumbnail_slots") or not self.thumbnail_bar_visible.get():
            return
        self._ensure_active_thumbnail_visible()
        total = len(self.project.scenes)
        self._thumbnail_photos = []
        self.thumbnail_bar.update_idletasks()
        inner_width = max(self.thumbnail_items_frame.winfo_width(), self.thumbnail_bar.winfo_width() - 80, 320)
        thumb_width = max(90, int(inner_width / max(self.thumbnail_visible_count, 1)) - 10)
        thumb_height = max(68, self.thumbnail_bar.winfo_height() - 14)

        for slot_idx, slot in enumerate(self.thumbnail_slots):
            scene_idx = self.thumbnail_window_start + slot_idx
            outer = slot["outer"]
            label = slot["label"]
            outer.configure(width=thumb_width, height=thumb_height)
            if scene_idx < total:
                scene = self.project.scenes[scene_idx]
                image = self._load_thumbnail_image(scene, thumb_width, max(40, thumb_height - 20))
                photo = ImageTk.PhotoImage(image)
                self._thumbnail_photos.append(photo)
                label.configure(
                    image=photo,
                    text=str(getattr(scene, "title", "") or f"{tr('scene_base')} {scene_idx + 1}"),
                    compound="top",
                    cursor="hand2",
                    font=("Arial", 8),
                )
                label.image = photo
                label.bind("<Button-1>", lambda _e, idx=scene_idx: self._handle_scene_change(idx))
                label.bind("<Button-3>", lambda event, idx=scene_idx: self._show_thumbnail_context_menu(idx, event))
                outer.bind("<Button-1>", lambda _e, idx=scene_idx: self._handle_scene_change(idx))
                outer.bind("<Button-3>", lambda event, idx=scene_idx: self._show_thumbnail_context_menu(idx, event))
                self._set_thumbnail_active_style(outer, scene_idx == self.current_scene_index)
                outer.grid()
            else:
                label.configure(image="", text="", cursor="")
                label.image = None
                label.unbind("<Button-1>")
                label.unbind("<Button-3>")
                outer.unbind("<Button-1>")
                outer.unbind("<Button-3>")
                self._set_thumbnail_active_style(outer, False)
                outer.grid_remove()

        if hasattr(self, "thumbnail_add_tile"):
            if self.current_mode == "design":
                visible_scene_count = min(max(total - self.thumbnail_window_start, 0), self.thumbnail_visible_count)
                self.thumbnail_add_tile.configure(width=thumb_width, height=thumb_height)
                self.thumbnail_add_tile.grid(row=0, column=visible_scene_count, sticky="nsew", padx=3, pady=3)
            else:
                self.thumbnail_add_tile.grid_remove()

        has_overflow = total > self.thumbnail_visible_count
        if has_overflow:
            self.thumbnail_prev_button.grid()
            self.thumbnail_next_button.grid()
        else:
            self.thumbnail_prev_button.grid_remove()
            self.thumbnail_next_button.grid_remove()
        if self.thumbnail_window_start <= 0:
            self.thumbnail_prev_button.state(["disabled"])
        else:
            self.thumbnail_prev_button.state(["!disabled"])
        if self.thumbnail_window_start + self.thumbnail_visible_count >= total:
            self.thumbnail_next_button.state(["disabled"])
        else:
            self.thumbnail_next_button.state(["!disabled"])

    def _create_cells(self) -> None:
        for idx in range(max(r * c for r, c in config.GRID_PRESETS)):
            widget = CellWidget(self.right_panel, idx, self.activate_cell, self.edit_cell, style_getter=self._cell_style, mode_getter=lambda: self.current_mode)
            self.cell_widgets.append(widget)

    def _apply_grid_layout(self) -> None:
        rows, cols = self.project.grid_rows, self.project.grid_cols
        max_rows = max(r for r, _ in config.GRID_PRESETS)
        max_cols = max(c for _, c in config.GRID_PRESETS)
        for col in range(max_cols):
            self.right_panel.columnconfigure(col, weight=0, uniform="cell")
        for row in range(max_rows):
            self.right_panel.rowconfigure(row, weight=0, uniform="cell")
        for col in range(cols):
            self.right_panel.columnconfigure(col, weight=1, uniform="cell")
        for row in range(rows):
            self.right_panel.rowconfigure(row, weight=1, uniform="cell")

        total = self.project.total_cells
        for idx, widget in enumerate(self.cell_widgets):
            if idx < total:
                row = idx // cols
                col = idx % cols
                widget.grid(row=row, column=col, sticky="nsew", padx=4, pady=4)
            else:
                widget.grid_forget()

    # ------------------------------
    # Data helpers
    # ------------------------------
    @property
    def project(self) -> StoryProject:
        return self.controller.project

    @property
    def current_mode(self) -> str:
        return self.controller.current_mode

    @current_mode.setter
    def current_mode(self, value: str) -> None:
        self.controller.current_mode = value

    @property
    def current_scene_index(self) -> int:
        return self.controller.current_scene_index

    @current_scene_index.setter
    def current_scene_index(self, value: int) -> None:
        self.controller.current_scene_index = value

    @property
    def current_scene(self) -> Scene:
        return self.controller.current_scene


    def _toggle_hotspot_overlay(self) -> None:
        self._render_scene_image()
        self._update_scene_cursor()

    def _toggle_thumbnail_bar(self) -> None:
        self._sync_thumbnail_bar_visibility()
        self._on_main_resize()

    def _sync_thumbnail_bar_visibility(self) -> None:
        requested = bool(self.thumbnail_bar_visible.get())
        self.main.rowconfigure(0, minsize=96 if requested else 0)
        if requested:
            self.thumbnail_bar.configure(height=96)
            self.thumbnail_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
            if hasattr(self, "thumbnail_add_tile") and self.current_mode != "design":
                self.thumbnail_add_tile.grid_remove()
        else:
            self.thumbnail_bar.grid_remove()

    def _handle_scene_change(self, index: int) -> None:
        try:
            if index >= 0 and index != self.current_scene_index:
                self.controller.select_scene(index)
                self._clear_hotspot_visual_state()
                self._refresh_all()
        except Exception:
            pass

    def _show_thumbnail_context_menu(self, scene_index: int, event) -> None:
        if self.current_mode != "design":
            return
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label=tr("rename_scene"), command=lambda: self._rename_scene_at(scene_index))
        menu.add_command(label=tr("duplicate_scene"), command=lambda: self._duplicate_scene_at(scene_index))
        menu.add_command(label=tr("delete_scene"), command=lambda: self._delete_scene_at(scene_index))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _rename_scene_at(self, scene_index: int) -> None:
        scene = self.project.scenes[scene_index]
        title = self.dialogs.ask_string(
            tr("rename_scene"),
            tr("rename_scene_prompt"),
            parent=self.root,
            initialvalue=str(getattr(scene, "title", "") or ""),
        )
        if title is None:
            return
        self.scene_workflow.rename_scene(scene_index, title)
        self._refresh_all()

    def _duplicate_scene_at(self, scene_index: int) -> None:
        self.scene_workflow.go_to_scene(scene_index)
        self.scene_workflow.duplicate_scene()
        self._refresh_all()

    def _delete_scene_at(self, scene_index: int) -> None:
        can_delete, payload = self.scene_workflow.can_delete_scene(scene_index)
        if not can_delete:
            self.dialogs.info(tr("scene_panel_title"), payload, parent=self.root)
            return
        if not self.dialogs.confirm_yes_no(
            tr("scene_panel_title"),
            tr("msg_panel_delete_scene", title=payload),
            parent=self.root,
        ):
            return
        self.scene_workflow.go_to_scene(scene_index)
        self.scene_workflow.delete_current_scene()
        self._refresh_all()

    def _handle_grid_change(self, value: str) -> None:
        if self.current_mode != "design":
            return
        if self.scene_workflow.apply_grid_label(value):
            self._refresh_all()

    def _cell_style(self) -> dict:
        return self.controller.cell_style_dict()

    def _refresh_all(self) -> None:
        self._apply_mode_visibility()
        header_state = self.ui_state_service.build_header_state(
            self.users_manager,
            self.research,
        )
        self.project_label_var.set(header_state["project"])
        self.scene_title_var.set(header_state["scene_title"])
        self.scene_label_var.set(header_state["scene"])
        self.mode_label_var.set(header_state["mode"])
        self.grid_label_var.set(header_state["grid"])
        self.user_label_var.set(header_state["user"])
        self.research_label_var.set(header_state["research"])
        self.ui_state_service.refresh_scene_controls(
            self.scene_controls,
            self.project,
            self.current_scene_index,
            self.current_mode,
        )
        self.toolbar.grid()
        self._apply_grid_layout()
        self._sync_research_context()
        self._render_scene_image()
        if self.thumbnail_bar_visible.get():
            self._render_scene_thumbnails()
        self._refresh_cells()
        self._update_navigation_state()
        self._sync_research_text()
        self._refresh_action_buttons()
        self._refresh_research_quick_button()
        self._refresh_professional_annotation_bar()
        self._refresh_toolbar_mode_button()
        self._refresh_hotspot_tools_visibility()
        self._refresh_scene_audio_overlay()


    def _apply_mode_visibility(self) -> None:
        is_user_mode = getattr(self, "current_mode", "design") == "user"
        if is_user_mode:
            self.user_label.grid_remove()
            self.research_label.grid_remove()
            menu_state = tk.DISABLED
        else:
            self.user_label.grid()
            self.research_label.grid_remove()
            menu_state = tk.NORMAL
        try:
            # In User mode the clinician should not see configuration controls for
            # the navigation bar or hotspot overlay. The current visibility values
            # are still respected when rendering; only the controls are hidden.
            if hasattr(self, "thumbnail_toggle"):
                if is_user_mode:
                    self.thumbnail_toggle.grid_remove()
                else:
                    self.thumbnail_toggle.grid(row=0, column=1, sticky="w", padx=(12, 0))
                    self.thumbnail_toggle.state(["!disabled"])
                self._sync_thumbnail_bar_visibility()
            if hasattr(self, "hotspot_overlay_toggle"):
                if is_user_mode:
                    self.hotspot_overlay_toggle.grid_remove()
                else:
                    self.hotspot_overlay_toggle.grid(row=0, column=2, sticky="w", padx=(12, 0))
                    self.hotspot_overlay_toggle.state(["!disabled"])
            status_widgets = (
                ("project_status_label", {"row": 0, "column": 0, "sticky": "w"}),
                ("scene_status_label", {"row": 0, "column": 3, "sticky": "w", "padx": (12, 0)}),
                ("mode_status_label", {"row": 0, "column": 4, "sticky": "w", "padx": (12, 0)}),
                ("grid_status_label", {"row": 0, "column": 5, "sticky": "w", "padx": (12, 0)}),
            )
            for attr, grid_options in status_widgets:
                widget = getattr(self, attr, None)
                if widget is None:
                    continue
                if is_user_mode:
                    widget.grid_remove()
                else:
                    widget.grid(**grid_options)
            if hasattr(self, "research_quick_button"):
                if is_user_mode:
                    self.research_quick_button.grid_remove()
                else:
                    self.research_quick_button.grid(row=0, column=7, sticky="e", padx=(12, 0))
            if hasattr(self, "mode_quick_button"):
                self.mode_quick_button.grid(row=0, column=8, sticky="e", padx=(8, 0))
            self._refresh_professional_annotation_bar()
            if hasattr(self, "research_menu"):
                end_idx = self.research_menu.index("end")
                if end_idx is not None:
                    for idx in range(end_idx + 1):
                        self.research_menu.entryconfig(idx, state=menu_state)
        except Exception:
            pass

    def _refresh_cells(self) -> None:
        for idx in range(self.project.total_cells):
            self.cell_widgets[idx].configure_cell(self.current_scene.cells[idx])

    def _render_scene_image(self) -> None:
        show_hotspots = (
            self.current_mode == "design"
            or bool(self.hotspot_overlay_visible.get())
            or bool(self.hotspot_preview_rect)
        )
        show_captions = (
            self.current_mode == "design"
        )
        self.scene_image_original, self.scene_photo, self.scene_render_info = self.scene_image_view.render(
            self.current_scene,
            self.current_mode,
            self.scene_image_label,
            current_original=self.scene_image_original,
            preview_rect=self.hotspot_preview_rect,
            selected_hotspot_id=self.selected_hotspot_id,
            active_hotspot_id=self.active_hotspot_id,
            show_hotspots=show_hotspots,
            show_captions=show_captions,
        )

    def toggle_hotspot_edit_mode(self) -> None:
        enabled = bool(self.hotspot_edit_enabled_var.get())
        if self.current_mode != "design":
            self.hotspot_edit_mode = False
            self.hotspot_edit_enabled_var.set(False)
            self.dialogs.info(tr("hotspots_title"), tr("hotspot_edit_design_only"), parent=self.root)
            return
        self.hotspot_edit_mode = enabled
        self.hotspot_drag_start = None
        self.hotspot_preview_rect = None
        if not enabled:
            self.selected_hotspot_id = ""
        self.active_hotspot_id = ""
        self._active_hotspot_after_id = None
        self.hotspot_drag_state = None
        self._render_scene_image()
        self._update_scene_cursor()

    def _set_scene_cursor(self, cursor: str = "") -> None:
        try:
            self.scene_image_label.configure(cursor=cursor or "")
        except Exception:
            pass

    def _empty_scene_cta_hit_test(self, event) -> bool:
        info = self.scene_render_info or {}
        if not info.get("no_scene_image") or event is None:
            return False
        x = int(getattr(event, "x", -1))
        y = int(getattr(event, "y", -1))
        for key in ("empty_plus_rect", "empty_text_rect"):
            rect = info.get(key)
            if not rect:
                continue
            left, top, width, height = rect
            if left <= x <= left + width and top <= y <= top + height:
                return True
        return False

    def _cursor_for_handle(self, handle: str | None) -> str:
        if handle in {"nw", "se"}:
            return "size_nw_se"
        if handle in {"ne", "sw"}:
            return "size_ne_sw"
        return "fleur"

    def _update_scene_cursor(self, event=None) -> None:
        if event is None:
            try:
                px, py = self.scene_image_label.winfo_pointerxy()
                event = type("_PointerEvent", (), {
                    "x": px - self.scene_image_label.winfo_rootx(),
                    "y": py - self.scene_image_label.winfo_rooty(),
                })()
            except Exception:
                event = None
        if self.current_mode == "design":
            if not str(getattr(self.current_scene, "background_image", "") or "").strip():
                self._set_scene_cursor("hand2" if self._empty_scene_cta_hit_test(event) else "")
                return
            if not self.hotspot_edit_mode:
                self._set_scene_cursor("")
                return
            drag_state = self.hotspot_drag_state or {}
            drag_mode = drag_state.get("mode")
            if drag_mode == "create":
                self._set_scene_cursor("tcross")
                return
            if drag_mode == "move":
                self._set_scene_cursor("fleur")
                return
            if drag_mode == "resize":
                self._set_scene_cursor(self._cursor_for_handle(drag_state.get("handle")))
                return
            if event is not None:
                hotspot = self.scene_image_view.hotspot_hit_test(
                    getattr(self.current_scene, "hotspots", []),
                    self.scene_render_info,
                    getattr(event, "x", 0),
                    getattr(event, "y", 0),
                )
                if hotspot is not None:
                    handle = self.scene_image_view.hotspot_handle_hit_test(
                        hotspot,
                        self.scene_render_info,
                        getattr(event, "x", 0),
                        getattr(event, "y", 0),
                    )
                    self._set_scene_cursor(self._cursor_for_handle(handle))
                    return
            self._set_scene_cursor("tcross")
            return
        if event is not None:
            hotspot = self.scene_image_view.hotspot_hit_test(
                getattr(self.current_scene, "hotspots", []),
                self.scene_render_info,
                getattr(event, "x", 0),
                getattr(event, "y", 0),
            )
            self._set_scene_cursor("hand2" if hotspot is not None else "")
            return
        self._set_scene_cursor("")

    def _on_scene_motion(self, event) -> None:
        self._update_scene_cursor(event)

    def _on_scene_leave(self, _event=None) -> None:
        if self.current_mode == "design" and self.hotspot_edit_mode:
            self._set_scene_cursor("tcross")
        else:
            self._set_scene_cursor("")

    def _make_hotspot_context_menu(self, hotspot) -> None:
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label=tr("dialog_edit_hotspot"), command=lambda h=hotspot: self._open_hotspot_editor(h))
        menu.add_command(label=tr("delete_selected_hotspot"), command=lambda h=hotspot: self._delete_hotspot(h))
        self._hotspot_context_menu = menu

    def _scene_choice_pairs(self):
        pairs = [("", tr("no_target_scene"))]
        for idx, scene in enumerate(list(getattr(self.project, "scenes", []) or []), start=1):
            title = str(getattr(scene, "title", "") or tr("scene_badge", index=idx))
            pairs.append((str(getattr(scene, "id", "") or f"scene_{idx}"), f"{idx}. {title}"))
        return pairs

    def _hotspot_overlaps_current_scene(self, hotspot) -> bool:
        return self.scene_image_view.overlaps_any(hotspot, getattr(self.current_scene, "hotspots", []))

    def _open_hotspot_editor(self, hotspot=None, initial_rect=None) -> None:
        if self.current_mode != "design":
            return
        is_new_hotspot = hotspot is None
        if hotspot is None:
            hotspot = HotspotData(id=f"hotspot_{uuid.uuid4().hex[:8]}")
            if initial_rect:
                hotspot.x = float(initial_rect.get("x", 0.0))
                hotspot.y = float(initial_rect.get("y", 0.0))
                hotspot.width = float(initial_rect.get("width", 0.12))
                hotspot.height = float(initial_rect.get("height", 0.12))
        self.hotspot_preview_rect = None
        self.hotspot_drag_start = None
        self.hotspot_drag_state = None

        def on_save(updated_hotspot):
            existing = list(getattr(self.current_scene, "hotspots", []) or [])
            if self._hotspot_overlaps_current_scene(updated_hotspot):
                self.dialogs.front_warning(tr("hotspots_title"), tr("hotspot_overlap_error"), parent=self.root)
                return False
            replaced = False
            for idx, item in enumerate(existing):
                if str(getattr(item, "id", "")) == str(updated_hotspot.id):
                    existing[idx] = updated_hotspot
                    replaced = True
                    break
            if not replaced:
                existing.append(updated_hotspot)
            self.current_scene.hotspots = existing
            self.selected_hotspot_id = str(updated_hotspot.id)
            self._render_scene_image()
            return True

        def on_delete(updated_hotspot):
            self._delete_hotspot(updated_hotspot)

        def on_cancel():
            self.hotspot_preview_rect = None
            self.hotspot_drag_start = None
            self.hotspot_drag_state = None
            self.active_hotspot_id = ""
            self._active_hotspot_after_id = None
            if is_new_hotspot:
                self.selected_hotspot_id = ""
            self._render_scene_image()
            self._update_scene_cursor()

        dialog = HotspotEditorDialog(
            self.root,
            hotspot,
            self._scene_choice_pairs(),
            on_save=on_save,
            on_delete=on_delete,
            on_cancel=on_cancel,
            anchor_widget=self.scene_image_frame,
        )
        dialog.bind("<Destroy>", lambda _e: self.after(0, self._update_scene_cursor), add="+")

    def _delete_hotspot(self, hotspot) -> None:
        items = list(getattr(self.current_scene, "hotspots", []) or [])
        target_id = str(getattr(hotspot, "id", ""))
        removed = False
        kept = []
        for item in items:
            same_id = target_id and str(getattr(item, "id", "")) == target_id
            same_object = item is hotspot
            if not removed and (same_id or same_object):
                removed = True
                continue
            kept.append(item)
        self.current_scene.hotspots = kept
        if self.selected_hotspot_id == str(getattr(hotspot, "id", "")):
            self.selected_hotspot_id = ""
        self.active_hotspot_id = ""
        self._active_hotspot_after_id = None
        self.hotspot_drag_state = None
        self.hotspot_preview_rect = None
        self._render_scene_image()
        self._update_scene_cursor()

    def edit_selected_hotspot(self) -> None:
        hotspot = None
        for item in list(getattr(self.current_scene, "hotspots", []) or []):
            if str(getattr(item, "id", "")) == str(self.selected_hotspot_id):
                hotspot = item
                break
        if hotspot is None:
            self.dialogs.info(tr("hotspots_title"), tr("hotspot_select_first"), parent=self.root)
            return
        self._open_hotspot_editor(hotspot)

    def delete_selected_hotspot(self) -> None:
        hotspot = None
        for item in list(getattr(self.current_scene, "hotspots", []) or []):
            if str(getattr(item, "id", "")) == str(self.selected_hotspot_id):
                hotspot = item
                break
        if hotspot is None:
            self.dialogs.info(tr("hotspots_title"), tr("hotspot_none_selected"), parent=self.root)
            return
        self._delete_hotspot(hotspot)

    def _event_to_local_scene_xy(self, event):
        info = self.scene_render_info or {}
        image_x = int(info.get("image_x", 0))
        image_y = int(info.get("image_y", 0))
        display_w = int(info.get("display_width", 0))
        display_h = int(info.get("display_height", 0))
        if display_w <= 0 or display_h <= 0:
            return None
        local_x = max(0, min(display_w, getattr(event, "x", 0) - image_x))
        local_y = max(0, min(display_h, getattr(event, "y", 0) - image_y))
        return local_x, local_y, display_w, display_h

    def _current_selected_hotspot(self):
        for item in list(getattr(self.current_scene, "hotspots", []) or []):
            if str(getattr(item, "id", "")) == str(self.selected_hotspot_id):
                return item
        return None

    def _event_to_hotspot_rect(self, start_event, end_event):
        info = self.scene_render_info or {}
        image_x = int(info.get("image_x", 0))
        image_y = int(info.get("image_y", 0))
        display_w = int(info.get("display_width", 0))
        display_h = int(info.get("display_height", 0))
        if display_w <= 0 or display_h <= 0:
            return None
        x1 = max(0, min(display_w, getattr(start_event, "x", 0) - image_x))
        y1 = max(0, min(display_h, getattr(start_event, "y", 0) - image_y))
        x2 = max(0, min(display_w, getattr(end_event, "x", 0) - image_x))
        y2 = max(0, min(display_h, getattr(end_event, "y", 0) - image_y))
        left, right = sorted([x1, x2])
        top, bottom = sorted([y1, y2])
        if right - left < 12 or bottom - top < 12:
            return None
        return {
            "x": left / display_w,
            "y": top / display_h,
            "width": (right - left) / display_w,
            "height": (bottom - top) / display_h,
        }

    def _on_scene_drag(self, event) -> None:
        if self.current_mode != "design" or not self.hotspot_edit_mode or self.hotspot_drag_state is None:
            return
        mode = self.hotspot_drag_state.get("mode")
        if mode == "create":
            rect = self._event_to_hotspot_rect(self.hotspot_drag_start, event)
            self.hotspot_preview_rect = rect
            self._render_scene_image()
            self._update_scene_cursor(event)
            return
        hotspot = self.hotspot_drag_state.get("hotspot")
        start_local = self.hotspot_drag_state.get("start_local")
        origin = self.hotspot_drag_state.get("origin") or {}
        local = self._event_to_local_scene_xy(event)
        if hotspot is None or start_local is None or local is None:
            return
        local_x, local_y, display_w, display_h = local
        dx = (local_x - start_local[0]) / max(display_w, 1)
        dy = (local_y - start_local[1]) / max(display_h, 1)
        min_size = 0.03
        resize_handle = self.hotspot_drag_state.get("handle")
        if mode == "move":
            hotspot.x = max(0.0, min(origin.get("x", 0.0) + dx, 1.0 - hotspot.width))
            hotspot.y = max(0.0, min(origin.get("y", 0.0) + dy, 1.0 - hotspot.height))
        elif mode == "resize":
            ox = origin.get("x", hotspot.x)
            oy = origin.get("y", hotspot.y)
            ow = origin.get("width", hotspot.width)
            oh = origin.get("height", hotspot.height)
            if "e" in resize_handle:
                hotspot.width = max(min_size, min(1.0 - ox, ow + dx))
            if "s" in resize_handle:
                hotspot.height = max(min_size, min(1.0 - oy, oh + dy))
            if "w" in resize_handle:
                new_x = max(0.0, min(ox + dx, ox + ow - min_size))
                hotspot.width = max(min_size, (ox + ow) - new_x)
                hotspot.x = new_x
            if "n" in resize_handle:
                new_y = max(0.0, min(oy + dy, oy + oh - min_size))
                hotspot.height = max(min_size, (oy + oh) - new_y)
                hotspot.y = new_y
        self._render_scene_image()
        self._update_scene_cursor(event)

    def _on_scene_release(self, event) -> None:
        if self.current_mode != "design" or not self.hotspot_edit_mode or self.hotspot_drag_state is None:
            return
        mode = self.hotspot_drag_state.get("mode")
        if mode == "create":
            rect = self._event_to_hotspot_rect(self.hotspot_drag_start, event)
            self.hotspot_drag_start = None
            self.hotspot_drag_state = None
            self.hotspot_preview_rect = None
            self.hotspot_drag_state = None
            if rect is None:
                self._render_scene_image()
                self._update_scene_cursor(event)
                return
            self._open_hotspot_editor(initial_rect=rect)
            self._update_scene_cursor()
            return
        drag_state = self.hotspot_drag_state
        hotspot = drag_state.get("hotspot")
        origin = drag_state.get("origin") or {}
        if hotspot is not None and self._hotspot_overlaps_current_scene(hotspot):
            hotspot.x = float(origin.get("x", hotspot.x))
            hotspot.y = float(origin.get("y", hotspot.y))
            hotspot.width = float(origin.get("width", hotspot.width))
            hotspot.height = float(origin.get("height", hotspot.height))
            self.dialogs.front_warning(tr("hotspots_title"), tr("hotspot_overlap_error"), parent=self.root)
        self.hotspot_drag_state = None
        self.hotspot_drag_start = None
        self.hotspot_preview_rect = None
        self._render_scene_image()
        self._update_scene_cursor(event)

    def _on_scene_right_click(self, event) -> None:
        if self.current_mode != "design" or not self.hotspot_edit_mode:
            return
        hotspot = self.scene_image_view.hotspot_hit_test(
            getattr(self.current_scene, "hotspots", []),
            self.scene_render_info,
            getattr(event, "x", 0),
            getattr(event, "y", 0),
        )
        if hotspot is None:
            self.selected_hotspot_id = ""
            self.active_hotspot_id = ""
            self._active_hotspot_after_id = None
            self._render_scene_image()
            self._update_scene_cursor(event)
            return
        self.selected_hotspot_id = str(getattr(hotspot, "id", ""))
        self._render_scene_image()
        self._update_scene_cursor(event)
        self._make_hotspot_context_menu(hotspot)
        try:
            self._hotspot_context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self._hotspot_context_menu.grab_release()

    def _on_scene_click(self, event) -> None:
        if self.current_mode == "design":
            # A scene needs an image before hotspot editing is meaningful.
            # The empty-scene call to action always opens scene properties,
            # even when the lateral hotspot-create tool is currently active.
            if not str(getattr(self.current_scene, "background_image", "") or "").strip():
                self.hotspot_drag_start = None
                self.hotspot_drag_state = None
                self.hotspot_preview_rect = None
                if self._empty_scene_cta_hit_test(event):
                    self.edit_scene()
                return
            if self.hotspot_edit_mode:
                hotspot = self.scene_image_view.hotspot_hit_test(
                    getattr(self.current_scene, "hotspots", []),
                    self.scene_render_info,
                    getattr(event, "x", 0),
                    getattr(event, "y", 0),
                )
                if hotspot is not None:
                    self.selected_hotspot_id = str(getattr(hotspot, "id", ""))
                    handle = self.scene_image_view.hotspot_handle_hit_test(hotspot, self.scene_render_info, getattr(event, "x", 0), getattr(event, "y", 0))
                    local = self._event_to_local_scene_xy(event)
                    self.hotspot_drag_start = event
                    self.hotspot_drag_state = {
                        "mode": "resize" if handle else "move",
                        "handle": handle,
                        "hotspot": hotspot,
                        "start_local": (local[0], local[1]) if local else None,
                        "origin": {
                            "x": float(getattr(hotspot, "x", 0.0)),
                            "y": float(getattr(hotspot, "y", 0.0)),
                            "width": float(getattr(hotspot, "width", 0.1)),
                            "height": float(getattr(hotspot, "height", 0.1)),
                        },
                    }
                    self._render_scene_image()
                    self._update_scene_cursor(event)
                    return
                self.selected_hotspot_id = ""
                self.active_hotspot_id = ""
                self._active_hotspot_after_id = None
                if getattr(self, "hotspot_tool_mode", "select") == "create":
                    self.hotspot_drag_start = event
                    self.hotspot_drag_state = {"mode": "create"}
                else:
                    self.hotspot_drag_start = None
                    self.hotspot_drag_state = None
                self._render_scene_image()
                self._update_scene_cursor(event)
                return
            return
        hotspot = self.scene_image_view.hotspot_hit_test(
            getattr(self.current_scene, "hotspots", []),
            self.scene_render_info,
            getattr(event, "x", 0),
            getattr(event, "y", 0),
        )
        if hotspot is not None:
            self.activate_hotspot(hotspot)
            return
        # Clicking on the scene image background should not play scene audio.
        # Scene audio remains available from the dedicated scene speaker control/menu.
        return

    def _clear_active_hotspot(self) -> None:
        self.active_hotspot_id = ""
        self._active_hotspot_after_id = None
        self.selected_hotspot_id = ""
        self._render_scene_image()

    def _clear_hotspot_label_timer(self) -> None:
        if getattr(self, "_active_hotspot_after_id", None):
            try:
                self.root.after_cancel(self._active_hotspot_after_id)
            except Exception:
                pass
            self._active_hotspot_after_id = None

    def _clear_hotspot_visual_state(self) -> None:
        self._clear_hotspot_label_timer()
        self.active_hotspot_id = ""
        self.selected_hotspot_id = ""
        self.hotspot_drag_start = None
        self.hotspot_drag_state = None
        self.hotspot_preview_rect = None

    def _schedule_hotspot_label_hide(self, hotspot) -> None:
        self._clear_hotspot_label_timer()
        if bool(getattr(hotspot, "label_persistence_always", False)):
            return
        try:
            seconds = max(1, int(getattr(hotspot, "label_persistence_seconds", 5) or 5))
        except Exception:
            seconds = 5
        hotspot_id = str(getattr(hotspot, "id", ""))
        def _hide_if_current():
            if self.active_hotspot_id == hotspot_id:
                self.active_hotspot_id = ""
                self.selected_hotspot_id = ""
                self._active_hotspot_after_id = None
                self._render_scene_image()
        self._active_hotspot_after_id = self.root.after(seconds * 1000, _hide_if_current)

    def activate_hotspot(self, hotspot) -> None:
        if hotspot is None:
            return
        self.active_hotspot_id = str(getattr(hotspot, "id", "") or "")
        self.selected_hotspot_id = self.active_hotspot_id
        self._schedule_hotspot_label_hide(hotspot)
        self._render_scene_image()
        self.root.update_idletasks()

        current = self._get_output_text()
        result = self.session_service.activate_hotspot(
            self.project,
            self.current_scene,
            self.current_scene_index,
            self.current_mode,
            hotspot,
            current,
        )
        if getattr(result, "action", "ignored") != "insert":
            return
        self._replace_output_text(result.new_text)
        self._sync_research_text()
        target_index = self.controller.scene_index_from_id(getattr(result, "target_scene_id", ""))
        if target_index is not None and target_index != self.current_scene_index:
            self.controller.select_scene(target_index)
            self._clear_hotspot_label_timer()
            self.active_hotspot_id = ""
            self.selected_hotspot_id = ""
            self._refresh_all()
            return
        self._render_scene_image()

    def _update_navigation_state(self) -> None:
        self.ui_state_service.update_navigation_buttons(
            self.prev_button,
            self.next_button,
            self.current_scene_index,
            len(self.project.scenes),
        )

    def _sync_research_context(self) -> None:
        self.session_service.sync_research_context(
            self.project,
            self.current_scene,
            self.current_scene_index,
            self.current_mode,
        )

    def _get_output_text(self) -> str:
        return self.output_text.get("1.0", "end-1c")

    def _replace_output_text(self, value: str) -> None:
        self.output_text.configure(state=tk.NORMAL)
        self.output_text.delete("1.0", tk.END)
        if value:
            self.output_text.insert("1.0", value)
        self.output_text.configure(state=tk.NORMAL)

    def _sync_research_text(self) -> None:
        text = self._get_output_text()
        self.session_service.sync_research_text(text, mode="Therapist")

    def _log_professional_annotation(self, annotation: str) -> bool:
        return self.session_service.log_professional_annotation(
            self.project,
            self.current_scene,
            self.current_scene_index,
            self.current_mode,
            annotation,
        )

    def _on_main_resize(self, _event=None) -> None:
        show_thumbnail_bar = bool(self.thumbnail_bar_visible.get())
        self.ui_state_service.resize_main_panel(
            self.main,
            self.left_panel,
            self.right_panel,
            self.scene_controls,
            self.thumbnail_bar,
            self.scene_image_frame,
            self._render_scene_image,
            self._render_scene_thumbnails,
            thumbnail_bar_visible=show_thumbnail_bar,
            reserve_thumbnail_space=show_thumbnail_bar,
        )
        self._refresh_action_buttons()
        self._refresh_research_quick_button()
        self._refresh_toolbar_mode_button()

    def _speak_output_text(self) -> None:
        self.session_service.speak_output_text(
            self.project,
            self.current_scene,
            self.current_scene_index,
            self.current_mode,
            self._get_output_text(),
        )

    def _backspace_output_text(self) -> None:
        new_text = self.session_service.backspace_output_text(
            self.project,
            self.current_scene,
            self.current_scene_index,
            self.current_mode,
            self._get_output_text(),
        )
        if new_text is None:
            return
        self._replace_output_text(new_text)
        self._sync_research_text()

    def _clear_output_text(self) -> None:
        self._replace_output_text(
            self.session_service.clear_output_text(
                self.project,
                self.current_scene,
                self.current_scene_index,
                self.current_mode,
            )
        )
        self._sync_research_text()

    def configure_text_style(self) -> None:
        if self.current_mode != "design":
            return

        def on_save(size: int, bold: bool, uppercase: bool, visible: bool) -> None:
            self.controller.update_text_style(size, bold, uppercase, visible)
            self._refresh_all()

        TextStyleDialog(
            self.root,
            self.project.cell_text_size,
            self.project.cell_text_bold,
            self.project.cell_text_uppercase,
            self.project.cell_text_visible,
            on_save,
        )

    # ------------------------------
    # Project actions
    # ------------------------------
    def _reset_research_after_project_change(self, reason: str) -> None:
        self.project_workflow.reset_research_after_project_change(
            self.current_mode,
            self._sync_research_context,
            reason,
        )

    def new_project(self) -> None:
        self.project_workflow.new_project(
            default_project_name(),
            current_mode=self.current_mode,
            sync_context=self._sync_research_context,
            reason="new_project",
        )
        self._replace_output_text("")
        self._refresh_all()

    def open_project(self) -> None:
        path = self._ask_open_filename(initialdir=str(config.PROJECTS_DIR), filetypes=[("JSON", "*.json"), ("All files", "*.*")])
        if not path:
            return
        self.project_workflow.open_project(
            path,
            current_mode=self.current_mode,
            sync_context=self._sync_research_context,
            reason="load_project",
        )
        self._clear_hotspot_visual_state()
        self._replace_output_text("")
        self._refresh_all()

    def save_project(self) -> None:
        if not self.project.file_path:
            self.save_project_as()
            return
        self.project_workflow.save_project(current_mode=self.current_mode)
        self._refresh_all()
        self.dialogs.info(tr("msg_project_saved_title"), tr("msg_project_saved"), parent=self.root)

    def save_project_as(self) -> None:
        path = self._ask_save_filename(
            initialdir=str(config.PROJECTS_DIR),
            defaultextension=".json",
            filetypes=[("JSON", "*.json")],
        )
        if not path:
            return
        self.project_workflow.save_project(current_mode=self.current_mode, path=path)
        self._refresh_all()
        self.dialogs.info(tr("msg_project_saved_title"), tr("msg_project_saved"), parent=self.root)

    def configure_grid(self) -> None:
        if self.current_mode != "design":
            return

        def on_save(rows: int, cols: int) -> None:
            self.scene_workflow.configure_grid(rows, cols)
            self._refresh_all()

        GridSettingsDialog(self.root, self.project.grid_rows, self.project.grid_cols, on_save)

    # ------------------------------
    # Scene actions
    # ------------------------------
    def add_scene(self) -> None:
        self.scene_workflow.add_scene()
        self._refresh_all()

    def duplicate_scene(self) -> None:
        self.scene_workflow.duplicate_scene()
        self._refresh_all()

    def delete_scene(self) -> None:
        if not self.dialogs.confirm_yes_no(tr("msg_delete_scene_title"), tr("msg_delete_scene"), parent=self.root):
            return
        self.scene_workflow.delete_current_scene()
        self._refresh_all()

    def previous_scene(self) -> None:
        self.scene_workflow.previous_scene()
        self._clear_hotspot_visual_state()
        self._refresh_all()

    def next_scene(self) -> None:
        self.scene_workflow.next_scene()
        self._clear_hotspot_visual_state()
        self._refresh_all()

    def edit_scene(self) -> None:
        if self.current_mode != "design":
            return

        def on_save(scene: Scene) -> None:
            self.scene_workflow.update_scene(scene)
            self._refresh_all()

        SceneEditorDialog(self.root, self.current_scene, on_save)

    def play_scene_audio(self) -> None:
        self.session_service.play_scene_audio(
            self.project,
            self.current_scene,
            self.current_scene_index,
            self.current_mode,
        )

    def open_storyboard(self) -> None:
        def on_go(index: int) -> None:
            self.scene_workflow.go_to_scene(index)
            self._refresh_all()

        def on_move(from_index: int, to_index: int) -> None:
            self.scene_workflow.move_scene(from_index, to_index)
            self._refresh_all()

        def on_rename(index: int, title: str) -> None:
            self.scene_workflow.rename_scene(index, title)
            self._refresh_all()

        def on_delete(index: int) -> None:
            can_delete, payload = self.scene_workflow.can_delete_scene(index)
            if not can_delete:
                self.dialogs.info(tr("scene_panel_title"), payload, parent=self.root)
                return
            if not self.dialogs.confirm_yes_no(tr('scene_panel_title'), tr('msg_panel_delete_scene', title=payload), parent=self.root):
                return
            self.scene_workflow.go_to_scene(index)
            self.scene_workflow.delete_current_scene()
            self._refresh_all()

        StoryboardDialog(self.root, self.project, self.current_scene_index, on_go, on_move, on_rename, on_delete)

    # ------------------------------
    # Cell actions
    # ------------------------------
    def activate_cell(self, index: int) -> None:
        current = self._get_output_text()
        result = self.cell_workflow.activate_cell(
            self.project,
            self.current_scene,
            self.current_scene_index,
            self.current_mode,
            index,
            current,
        )
        if result.action == "ignored":
            return
        if result.action == "edit":
            self.edit_cell(index)
            return

        if result.inserted_text:
            self._replace_output_text("")
            self._replace_output_text(result.new_text)
            self._sync_research_text()

    def edit_cell(self, index: int) -> None:
        if not self.cell_workflow.can_edit_cell(self.project, self.current_mode, index):
            return
        cell = self.cell_workflow.get_cell_for_edit(self.current_scene, index)

        def _handle_save(updated) -> None:
            self.cell_workflow.apply_cell_update(
                index,
                updated,
                on_save=lambda _saved: self._refresh_all(),
            )

        CellEditorDialog(self.root, cell, _handle_save)

    # ------------------------------
    # Modes and research
    # ------------------------------
    def set_mode(self, mode: str) -> None:
        previous_mode = self.current_mode
        self.controller.set_mode(mode)
        if mode == "user" and previous_mode != "user":
            self.scene_workflow.go_to_scene(0)
        if mode != "design":
            self.hotspot_edit_mode = False
            self.hotspot_edit_enabled_var.set(False)
            self.hotspot_drag_start = None
            self.hotspot_drag_state = None
            self.hotspot_preview_rect = None
            self.selected_hotspot_id = ""
        self.active_hotspot_id = ""
        self._active_hotspot_after_id = None
        self.hotspot_drag_state = None
        self._build_menu()
        self._sync_research_context()
        self._refresh_all()

    def _ensure_research_participant_policy(self) -> bool:
        return bool(self.research_workflow.ensure_participant_policy(self.root, self.select_user))

    def toggle_research(self) -> None:
        result = self.research_workflow.toggle_research(
            self.root,
            self.research.research_enabled,
            self.users_manager.current_user_id or "",
            self.users_manager.get_current_user_name() or "",
            self.select_user,
        )
        if result is None:
            return
        self._sync_research_context()
        self._refresh_all()

    def select_user(self) -> None:
        def on_select(user_id: str) -> None:
            self.users_manager.current_user_id = user_id
            try:
                self.research.set_participant_context(session_type="participant", is_anonymous=False)
            except Exception:
                pass
            self._refresh_all()

        dlg = UserSelectionDialog(self.root, self.users_manager, on_select)
        try:
            self.root.wait_window(dlg)
        except Exception:
            pass

    def force_session_summary(self) -> None:
        result = self.research_workflow.force_session_summary()
        if isinstance(result, dict):
            self.dialogs.info(result.get("title", tr("research")), result.get("message", ""), parent=self.root)

    def show_session_stats(self) -> None:
        payload = self.research_workflow.build_session_stats_payload(
            project_name=self.project.project_name,
            current_scene_index=self.current_scene_index,
            total_scenes=len(self.project.scenes),
            rows=self.project.grid_rows,
            cols=self.project.grid_cols,
            mode=self._research_mode_name(),
        )
        show_session_stats_dialog(self.root, **payload)

    def _research_identity_for_display(self) -> tuple[str, str]:
        return self.research_workflow.identity_for_display()

    def show_research_diagnostics(self) -> None:
        snapshot = self.research_workflow.build_research_diagnostics_snapshot()
        show_research_diagnostics_dialog(self.root, snapshot)

    # ------------------------------
    # Misc
    # ------------------------------
    def show_about(self) -> None:
        from app.ui_dialogs import show_about_dialog
        msg = tr("about_message", app_name=config.APP_TITLE, version=getattr(config, "APP_DISPLAY_VERSION", config.APP_VERSION), author=config.AUTHOR, license_line=getattr(config, "LICENSE_LINE", "—"), cite_line=getattr(config, "CITE_LINE", "—"), subtitle=config.APP_SUBTITLE)
        show_about_dialog(self.root, tr("about_title"), msg)

    def _layout_name(self) -> str:
        return self.session_service.layout_name(self.project)

    def _research_mode_name(self) -> str:
        return self.session_service.research_mode_name(self.current_mode)

    def set_language(self, lang: str) -> None:
        set_language(lang)
        try:
            from app.services.settings_service import SettingsService
            SettingsService.set_ui_language(lang)
        except Exception:
            pass
        self.research.set_ui_language(getattr(config, "CURRENT_UI_LANGUAGE", getattr(config, "DEFAULT_UI_LANGUAGE", "es")))
        self.controller.relocalize_default_project_name()
        self.controller.relocalize_default_scene_titles()
        self._build_menu()
        self.scene_controls.apply_language()
        self._refresh_translated_static_controls()
        self._refresh_action_buttons()
        self._refresh_all()

    def on_close(self) -> None:
        self.lifecycle_service.close(self.root)
