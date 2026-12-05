import customtkinter as ctk
from pathlib import Path
from tkinter import filedialog
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import ERROR, SECONDARY_BUTTON, Card, Hint

DEFAULT_STEAM_PATH = Path.home() / "Library" / "Application Support" / "Steam" / "steamapps" / "common"


class LibraryPage(BasePage):
    step = 1

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        Hint(self, self._app.i18n.t("library_hint")).pack(pady=(0, 10))

        path_card = Card(self)
        path_row = path_card.add(ctk.CTkFrame(path_card.body, fg_color="transparent"))

        self._path_var = ctk.StringVar()

        self._path_entry = ctk.CTkEntry(
            path_row,
            textvariable=self._path_var,
            width=300,
            height=34,
        )
        self._path_entry.pack(side="left", fill="x", expand=True, padx=(0, 5))

        browse_button = ctk.CTkButton(
            path_row,
            text="...",
            width=80,
            height=34,
            command=self._browse,
            **SECONDARY_BUTTON,
        )
        browse_button.pack(side="right", padx=(5, 0))

        self._error_label = Hint(self, "", text_color=ERROR)
        self._error_label.pack(pady=(10, 0))

    def on_enter(self):
        if not self._path_var.get():
            if DEFAULT_STEAM_PATH.exists():
                self._path_var.set(str(DEFAULT_STEAM_PATH))
            else:
                self._path_var.set("")
        self._error_label.configure(text="")

    def get_title(self) -> str:
        return self._app.i18n.t("library_title")

    def _typed_path(self) -> Path | None:
        text = self._path_var.get().strip()
        return Path(text).expanduser() if text else None

    def _browse(self):
        initial = self._typed_path()
        if not initial or not initial.exists():
            initial = Path.home()

        folder = filedialog.askdirectory(
            title=self._app.i18n.t("library_browse_title"),
            initialdir=str(initial),
        )
        if folder:
            self._path_var.set(folder)
            self._error_label.configure(text="")

    def can_go_next(self) -> bool:
        path = self._typed_path()
        if not path or not path.is_dir():
            self._error_label.configure(text=self._app.i18n.t("library_error_invalid"))
            return False
        self._error_label.configure(text="")
        return True

    def on_leave(self):
        self._app.context.steam_library_path = self._typed_path() or Path()

    def get_next_page_key(self) -> PageRoute:
        return PageRoute.SCAN_AND_ROUTE

    def get_back_page_key(self) -> PageRoute:
        return PageRoute.WELCOME
