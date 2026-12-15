"""Small JSON preference store shared by every desktop feature.

The file is ``settings.json`` inside the app's state directory. Each writer
merges its own key so sound, music and language never clobber one another.
"""
from __future__ import annotations

import json
import logging
import os
import pwd

log = logging.getLogger("chessapp")

APP_DIR_NAME = "chess-obsidian-ivory"


def default_state_dir() -> str:
    # The account's home comes from the system account database, not from the
    # process environment, so paths never depend on environment variables.
    home = pwd.getpwuid(os.getuid()).pw_dir
    return os.path.join(home, ".local", "state", APP_DIR_NAME)


def settings_path(state_dir: str | None = None) -> str:
    return os.path.join(state_dir or default_state_dir(), "settings.json")


def load_settings(state_dir: str | None = None) -> dict:
    try:
        with open(settings_path(state_dir), encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_setting(state_dir: str | None, key: str, value) -> None:
    """Merge one key into settings.json so preferences never clobber each other."""
    settings = load_settings(state_dir)
    settings[key] = value
    try:
        os.makedirs(state_dir or default_state_dir(), exist_ok=True)
        with open(settings_path(state_dir), "w", encoding="utf-8") as fh:
            json.dump(settings, fh)
    except OSError as exc:
        log.debug("could not persist %s preference: %s", key, exc)


def save_settings(state_dir: str | None, updates: dict) -> None:
    """Merge several keys in one write (used for mode + legacy mirrors)."""
    settings = load_settings(state_dir)
    settings.update(updates)
    try:
        os.makedirs(state_dir or default_state_dir(), exist_ok=True)
        with open(settings_path(state_dir), "w", encoding="utf-8") as fh:
            json.dump(settings, fh)
    except OSError as exc:
        log.debug("could not persist %s: %s", ", ".join(updates), exc)
