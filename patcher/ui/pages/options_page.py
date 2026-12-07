import customtkinter as ctk
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import Card
from patcher.core import PatchMode


class OptionsPage(BasePage):
    step = 3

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

    def on_leave(self):
        self._app.context.patch_mode = PatchMode(self._mode_var.get())
        self._app.context.create_backup = self._backup_var.get()
        self._app.context.compress_backup = self._backup_var.get() and self._compress_var.get()

    def get_title(self) -> str:
        return self._app.i18n.t("options_title")

    def get_next_page_key(self) -> PageRoute:
        return PageRoute.LIMITATIONS

    def get_back_page_key(self) -> PageRoute:
        return PageRoute.SELECTION

    def get_next_button_text(self) -> str:
        return self._app.i18n.t("btn_next")
