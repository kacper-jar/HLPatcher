import customtkinter as ctk
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import Card
from patcher.core import PatchMode


class OptionsPage(BasePage):
    step = 4

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        t = self._app.i18n.t

        self._mode_var = ctk.StringVar(value=PatchMode.LATEST.value)
        mode = Card(self)
        mode.add_title(t("options_mode_title"))
        mode.add_radio(t("options_mode_latest"), self._mode_var, PatchMode.LATEST.value)
        mode.add_note(t("options_mode_latest_desc"))
        mode.add_radio(t("options_mode_stable"), self._mode_var, PatchMode.STABLE.value)
        mode.add_note(t("options_mode_stable_desc"))

        self._backup_var = ctk.BooleanVar(value=True)
        self._compress_var = ctk.BooleanVar(value=False)
        backup = Card(self)
        backup.add_title(t("options_backup_title"))
        backup.add_checkbox(t("options_backup_check"), self._backup_var)
        backup.add_note(t("options_backup_desc"))
        compress = backup.add_checkbox(t("options_backup_compress"), self._compress_var)
        backup.add_note(t("options_backup_compress_desc"))
        self._backup_var.trace_add(
            "write", lambda *_: compress.configure(state="normal" if self._backup_var.get() else "disabled"))

        self._keep_working_dir_var = ctk.BooleanVar(value=self._app.settings.keep_working_dir)
        self._suppress_warnings_var = ctk.BooleanVar(value=self._app.settings.suppress_warnings)
        if self._app.app_config.debug:
            debug = Card(self)
            debug.add_title(t("options_debug_title"))
            debug.add_checkbox(t("options_debug_keep_folder"), self._keep_working_dir_var)
            debug.add_note(t("options_debug_keep_folder_desc"))
            debug.add_checkbox(t("options_debug_suppress_warnings"), self._suppress_warnings_var)
            debug.add_note(t("options_debug_suppress_warnings_desc"))

    def on_leave(self):
        self._app.settings.patch_mode = PatchMode(self._mode_var.get())
        self._app.settings.create_backup = self._backup_var.get()
        self._app.settings.compress_backup = self._backup_var.get() and self._compress_var.get()
        self._app.settings.keep_working_dir = self._keep_working_dir_var.get()
        self._app.settings.suppress_warnings = self._suppress_warnings_var.get()

    def get_title(self) -> str:
        return self._app.i18n.t("options_title")

    def get_next_page_key(self) -> PageRoute:
        return PageRoute.LIMITATIONS

    def get_back_page_key(self) -> PageRoute:
        return PageRoute.SELECTION
