import webbrowser
from typing import TYPE_CHECKING

import customtkinter as ctk

from patcher.ui.widgets import Card, CommandBox, Footer, PageHeader, PrimaryButton, ScrollArea

if TYPE_CHECKING:
    from patcher.app import App


class BaseGuideWindow(ctk.CTkToplevel):
    def __init__(self, parent, app: "App", title: str = "", width: int = 600, height: int = 620, **kwargs):
        super().__init__(parent, **kwargs)
        self._app = app

        self.title(title)
        main = parent.winfo_toplevel()
        x = main.winfo_rootx() + (main.winfo_width() - width) // 2
        y = main.winfo_rooty() + (main.winfo_height() - height) // 2
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.minsize(width, height)
        self.resizable(False, False)

        self.transient(parent)
        self.attributes("-topmost", True)
        self.after(200, lambda: self.attributes("-topmost", False))

        header = PageHeader(self, steps=0)
        header.pack(fill="x")
        header.set_title(title)

        self.content_frame = ScrollArea(self)
        self.content_frame.pack(fill="both", expand=True, pady=(10, 0))

        footer = Footer(self)
        footer.pack(fill="x")
        footer.columnconfigure(0, weight=1)
        PrimaryButton(footer, self._app.i18n.t("btn_close"), self.destroy).grid(row=0, column=0)

    def add_step(self, title_key: str, desc_key: str, command: str = "", button_url: str = "",
                 button_text_key: str = ""):
        card = Card(self.content_frame, text_width=500)
        card.add_title(self._app.i18n.t(title_key))
        card.add_text(self._app.i18n.t(desc_key))

        if command:
            card.add(CommandBox(card.body, command, self._app.i18n.t("btn_copy")), gap=10)

        if button_url:
            btn_text = self._app.i18n.t(button_text_key) if button_text_key else self._app.i18n.t("btn_open_link")
            card.add_button(btn_text, lambda url=button_url: webbrowser.open(url))
