from enum import Enum


class PageRoute(Enum):
    WELCOME = "welcome"
    LIBRARY = "library"
    HL2_EDITION = "hl2_edition"
    SELECTION = "selection"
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

    # Interceptor specific routes
    SCAN_AND_ROUTE = "scan_and_route"
    CHECK_DOWNGRADE = "check_downgrade"
    HALT = "HALT"
