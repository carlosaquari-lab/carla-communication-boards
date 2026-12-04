from pathlib import Path
import sys

APP_TITLE = "CARLA"
APP_SUBTITLE = "Visual communication boards for daily routines and language intervention"
AUTHOR = "Carlos Máñez-Carvajal"
APP_VERSION = "4.0.0"
APP_DISPLAY_VERSION = "4.0.0"
LICENSE_LINE = (
    "Code license: MIT License | Documentation: CC BY 4.0 | "
    "Third-party assets: see ASSETS_LICENSE.md"
)
CITE_LINE = (
    "Mañez-Carvajal, C. (2026). "
    "CARLA: Visual communication boards for daily routines and language intervention "
    f"(Version {APP_DISPLAY_VERSION}) [Computer software]."
)
RESEARCH_SCHEMA_VERSION = "4.0-routines-language"
DEFAULT_UI_LANGUAGE = "en"

PACKAGE_DIR = Path(__file__).resolve().parent
BASE_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else PACKAGE_DIR.parent
DATA_DIR = BASE_DIR / "carla_data"
PROJECTS_DIR = DATA_DIR / "projects"
LOGS_DIR = DATA_DIR / "logs"
ASSETS_DIR = DATA_DIR / "assets"
ASSETS_ICONS_DIR = ASSETS_DIR / "icons"
ASSETS_IMAGES_DIR = ASSETS_DIR / "images"
AUDIO_DIR = DATA_DIR / "audio"
USERS_CSV = DATA_DIR / "users.csv"
SETTINGS_PATH = DATA_DIR / "settings.json"

DEFAULT_GRID_ROWS = 3
DEFAULT_GRID_COLS = 4
LEFT_PANEL_WEIGHT = 47
RIGHT_PANEL_WEIGHT = 53

GRID_PRESETS = [
    (2, 2),
    (2, 3),
    (3, 3),
    (3, 4),
    (4, 5),
]
GRID_PRESET_LABELS = [f"{r}x{c}" for r, c in GRID_PRESETS]

FITZGERALD_COLORS = {
    "none": "#F4F4F4",
    "person": "#FCFD96",
    "noun": "#FFDA89",
    "verb": "#C7F3C6",
    "descriptor": "#85B6F5",
    "social": "#FECAE2",
    "misc": "#FFFFFF",
    "places": "#BC98F4",
    "categories": "#D9B097",
    "important": "#FF9788",
}

FITZGERALD_BORDER_COLORS = {
    **FITZGERALD_COLORS,
    # White miscellaneous backgrounds need the usual neutral cell border
    # when an image is present, otherwise the border disappears visually.
    "misc": "#B5B5B5",
}

MIN_CELL_IMAGE_SIZE = (48, 48)
MAX_SCENE_IMAGE_DISPLAY = (1100, 680)
MAX_SCENE_EDITOR_PREVIEW = (420, 220)
MAX_CELL_EDITOR_PREVIEW = (220, 120)

CELL_MAX_UPSCALE = 3.2
CELL_IMAGE_AREA_RATIO = 0.88

# Cell image rendering presets
CELL_MARGIN_RATIO_DESIGN = 0.08
CELL_MARGIN_RATIO_USER = 0.04
CELL_MAX_UPSCALE_DESIGN = 2.4
CELL_MAX_UPSCALE_USER = 3.2
CELL_TEXT_SIZE_DEFAULT = 9
CELL_TEXT_BOLD_DEFAULT = True
CELL_TEXT_UPPERCASE_DEFAULT = True
CELL_TEXT_VISIBLE_DEFAULT = True
CELL_TEXT_COLOR = "#303030"
CELL_TEXT_COLOR_NO_IMAGE = "#222222"

TYPOLOGY_TO_FITZGERALD = {
    "pronouns_people_proper": "person",
    "noun": "noun",
    "verb": "verb",
    "descriptive_mod": "descriptor",
    "social_expressions": "social",
    "misc_function_words": "misc",
    "places": "places",
    "important_neg_emergency": "important",
    "other": "misc",
    "none": "none",
}

DISCOURSE_FUNCTION_OPTIONS = [
    ("none", "(ninguna)"),
    ("request", "Petición"),
    ("negation", "Negación"),
    ("affirmation", "Afirmación / Confirmación"),
    ("information", "Información / Descripción"),
    ("social", "Social / Cortesía"),
    ("emotion", "Emoción / Estado interno"),
    ("emergency", "Emergencia / Urgencia"),
]

TYPOLOGY_OPTIONS = [
    ("none", "(ninguna)"),
    ("pronouns_people_proper", "Pronombres / Personas / Nombres propios"),
    ("noun", "Sustantivo"),
    ("verb", "Verbo"),
    ("descriptive_mod", "Descriptivos (adjetivos / adverbios)"),
    ("social_expressions", "Contenido social y expresiones"),
    ("misc_function_words", "Miscelánea (artículos, preposiciones, conjunciones, etc.)"),
    ("places", "Lugares"),
    ("important_neg_emergency", "Palabras importantes / negaciones / emergencias"),
    ("other", "Otros"),
]
MIN_LEFT_PANEL_WIDTH = 280
MAX_LEFT_PANEL_WIDTH = 820
DEFAULT_CELL_TEXT = ""
DEFAULT_SCENE_TITLE = "SCENE"

SUPPORTED_IMAGE_TYPES = [
    ("Image files", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"),
    ("All files", "*.*"),
]
SUPPORTED_AUDIO_TYPES = [
    ("Audio files", "*.wav *.mp3 *.ogg *.m4a"),
    ("All files", "*.*"),
]

def normalize_grid(rows: int | None, cols: int | None) -> tuple[int, int]:
    try:
        rows = int(rows or DEFAULT_GRID_ROWS)
        cols = int(cols or DEFAULT_GRID_COLS)
    except Exception:
        return DEFAULT_GRID_ROWS, DEFAULT_GRID_COLS
    if (rows, cols) in GRID_PRESETS:
        return rows, cols
    return DEFAULT_GRID_ROWS, DEFAULT_GRID_COLS


def total_cells(rows: int, cols: int) -> int:
    rows, cols = normalize_grid(rows, cols)
    return rows * cols


def special_cell_order(rows: int, cols: int) -> dict[int, str]:
    total = total_cells(rows, cols)
    return {
        total - 3: "speak",
        total - 2: "backspace",
        total - 1: "clear",
    }
