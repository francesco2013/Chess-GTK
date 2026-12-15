"""Palettes for the desktop build.

Both themes expose exactly the same keys so every painter can stay
theme-agnostic.  ``THEME`` is the shared, mutable mapping the rest of the app
reads; ``set_theme`` swaps its contents in place so existing imports keep
pointing at the active palette.

The Christmas edition is the default for this build.  The original obsidian
and walnut look is still available with ``--theme classic`` or the little
theme chip in the sidebar.
"""
from __future__ import annotations

CLASSIC = {
    "key": "classic",
    "is_christmas": False,
    "window_title": "Chess — Obsidian & Ivory",
    "brand": "Obsidian & Ivory",
    "tagline": "OBSIDIAN  &  IVORY",
    "theme_name": "Classic",

    "bg_top": "#1B1512",
    "backdrop_mid": "#131110",
    "bg_bot": "#0B0908",
    "panel": "#191411",
    "panel_top": "#211A16",
    "panel_bot": "#141010",
    "panel_edge": "#332821",
    "panel_row": "#241C18",
    "move_panel_top": "#181310",
    "move_panel_bot": "#12100E",
    "move_panel_edge": "#2A211B",
    "diff_panel_top": "#171310",
    "diff_panel_bot": "#100D0C",
    "gold": "#C9A227",
    "gold_hi": "#EBCF82",
    "gold_soft": "#8B6F2E",
    "text": "#F0E8D9",
    "text_dim": "#A99B89",
    "text_faint": "#6E6357",
    "light_a": "#F8ECD3",
    "light_mid": "#EDDCB8",
    "light_b": "#DFCBA4",
    "dark_a": "#96674A",
    "dark_mid": "#7C5233",
    "dark_b": "#5B3E27",
    "frame_a": "#33251C",
    "frame_mid": "#261B14",
    "frame_b": "#120D0A",
    "red": "#C4533B",
    "green": "#7C9A5A",
    "button_top": "#2A2120",
    "button_bot": "#1A1413",
    "button_hover_top": "#342823",
    "button_hover_bot": "#1F1815",
    "button_press_top": "#171311",
    "button_press_bot": "#0F0C0B",
    "eval_white_top": "#F2EAD8",
    "eval_white_bot": "#C9B894",
    "eval_dark_top": "#3A3A40",
    "eval_dark_bot": "#17171A",
    "check_ink": "#ED7A5C",
    "promo_card_top": "#241C18",
    "promo_card_bot": "#151111",
    "promo_card_edge": "#4A3A2C",
    "board_label": "#D8C7A6",
    "chip_off": "#3A302A",
    "backdrop_glow": "#E8C070",
}

CHRISTMAS = {
    "key": "christmas",
    "is_christmas": True,
    "window_title": "Chess — Christmas Edition",
    "brand": "Christmas Edition",
    "tagline": "CHRISTMAS  EDITION",
    "theme_name": "Christmas",

    # A clear winter night rather than the warm ember room of the original.
    "bg_top": "#08182E",
    "backdrop_mid": "#0C2138",
    "bg_bot": "#030811",
    "panel": "#0C1927",
    "panel_top": "#142A3D",
    "panel_bot": "#08131F",
    "panel_edge": "#2A4558",
    "panel_row": "#132B3D",
    "move_panel_top": "#102538",
    "move_panel_bot": "#081521",
    "move_panel_edge": "#263F50",
    "diff_panel_top": "#102538",
    "diff_panel_bot": "#081521",
    "gold": "#E6B547",
    "gold_hi": "#FFE39A",
    "gold_soft": "#9A7930",
    "text": "#F7F2E7",
    "text_dim": "#B9C6D2",
    "text_faint": "#7C91A3",

    # Frosted snow and holly-green squares.
    "light_a": "#FBFEFF",
    "light_mid": "#E6F0F6",
    "light_b": "#C9DBE7",
    "dark_a": "#2E7B56",
    "dark_mid": "#1D5C41",
    "dark_b": "#123D2E",
    "frame_a": "#1E3D2B",
    "frame_mid": "#12271D",
    "frame_b": "#07140E",
    "red": "#D6453D",
    "green": "#3FA56C",

    "button_top": "#1B3D2D",
    "button_bot": "#0E241B",
    "button_hover_top": "#285542",
    "button_hover_bot": "#163428",
    "button_press_top": "#0C1E17",
    "button_press_bot": "#07130F",
    "eval_white_top": "#FBFEFF",
    "eval_white_bot": "#C3D6E2",
    "eval_dark_top": "#2F7555",
    "eval_dark_bot": "#16422F",
    "check_ink": "#FF9A85",
    "promo_card_top": "#163449",
    "promo_card_bot": "#0A1A28",
    "promo_card_edge": "#38556C",
    "board_label": "#F1E9D8",
    "chip_off": "#2B4050",
    "backdrop_glow": "#FFC86B",
}

THEMES = {"classic": CLASSIC, "christmas": CHRISTMAS}
DEFAULT_THEME = "christmas"

# The one shared mapping every module imports.  Do not rebind it — set_theme
# mutates it so modules that did `from .ui import THEME` see the change.
THEME = dict(THEMES[DEFAULT_THEME])
_active = DEFAULT_THEME


def current_theme() -> str:
    return _active


def set_theme(name: str) -> str:
    """Activate a theme by key and return its key."""
    global _active
    key = (name or DEFAULT_THEME).lower()
    if key not in THEMES:
        raise ValueError(f"unknown theme {name!r}; choose from {', '.join(THEMES)}")
    THEME.clear()
    THEME.update(THEMES[key])
    _active = key
    return key


def other_theme(name: str | None = None) -> str:
    """The theme the toggle chip will switch to from *name* (default: active)."""
    current = (name or _active).lower()
    return "classic" if current == "christmas" else "christmas"
