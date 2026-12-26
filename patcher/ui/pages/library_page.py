import customtkinter as ctk
from pathlib import Path
from tkinter import filedialog
from patcher.core import SteamLibraries
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import ERROR, Card, Hint, ListRow, Message, ScrollList, SecondaryButton, TextField


class LibraryPage(BasePage):
    step = 1

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        t = self._app.i18n.t
        self._detected: list[Path] = []
        self._added: list[Path] = []
        self._removed: set[Path] = set()
        self._rows: dict[Path, ListRow] = {}

        picker = Card(self)
        picker.pack(side="bottom")
        picker.add_title(t("library_add_title"))
        picker.add_text(t("library_add_desc"))
        path_row = picker.add(ctk.CTkFrame(picker.body, fg_color="transparent"))
        self._path_var = ctk.StringVar()
        TextField(path_row, self._path_var).pack(side="left", fill="x", expand=True, padx=(0, 5))
        SecondaryButton(path_row, t("library_add_btn"), self._add).pack(side="right", padx=(5, 0))
        SecondaryButton(path_row, "...", self._browse, width=40).pack(side="right", padx=(5, 0))

        self._error_label = Hint(self, "", text_color=ERROR, height=0)
        self._error_label.pack(side="bottom")

        Hint(self, t("library_hint")).pack(pady=(0, 10))
        self._list = ScrollList(self, height=120)
        self._list.pack(fill="both", expand=True, padx=20, pady=(0, 5))

    def on_enter(self):
        self._detected = SteamLibraries.find()
        self._error_label.configure(text="")
        self._show_libraries()

    def _libraries(self) -> list[Path]:
        return [path for path in dict.fromkeys(self._detected + self._added) if path not in self._removed]

    def _show_libraries(self):
        for widget in self._list.winfo_children():
            widget.destroy()
        self._rows.clear()

        t = self._app.i18n.t
        for path in self._libraries():
            note = t("library_detected") if path in self._detected else ""
            self._rows[path] = ListRow(self._list, str(path), note, t("library_remove_btn"),
                                       lambda library=path: self._remove(library))
        self._empty_label = Message(self._list, t("library_empty"))
        self._on_list_changed()

    def _on_list_changed(self):
        libraries = self._libraries()
        if not libraries:
            self._empty_label.pack(pady=20)
        self._app.footer.set_next_enabled(bool(libraries))

    def _add(self) -> bool:
        path = self._typed_path()
        if not path or not path.is_dir():
            self._error_label.configure(text=self._app.i18n.t("library_error_invalid"))
            return False
        self._removed.discard(path)
        self._added.append(path)
        self._path_var.set("")
        self._error_label.configure(text="")
        self._show_libraries()
        return True

    def _remove(self, path: Path):
        self._removed.add(path)
        self._rows[path].pack_forget()
        self._on_list_changed()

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
        return self._typed_path() is None or self._add()

    def on_leave(self):
        self._app.context.games_folders = self._libraries()

    def get_next_page_key(self) -> PageRoute:
        return PageRoute.SCAN_AND_ROUTE

    def get_back_page_key(self) -> PageRoute:
        return PageRoute.WELCOME
