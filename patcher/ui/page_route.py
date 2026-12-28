from enum import Enum


class PageRoute(Enum):
    WELCOME = "welcome"
    LIBRARY = "library"
    HL2_EDITION = "hl2_edition"
    SELECTION = "selection"
    PATCHES = "patches"
    OPTIONS = "options"
    LIMITATIONS = "limitations"
    DOWNGRADE = "downgrade"
    SUMMARY = "summary"
    PROGRESS = "progress"
    SUCCESS = "success"
    FAILURE = "failure"
    NO_GAMES = "no_games"
    ALL_PATCHED = "all_patched"
    UPDATE_AVAILABLE = "update_available"
    HL2_REQUIRED = "hl2_required"
