import webbrowser
from typing import TYPE_CHECKING

import customtkinter as ctk

from patcher.ui.base_page import PageHeader
from patcher.ui.widgets import BG, SECONDARY_BUTTON, TEXT, Card

if TYPE_CHECKING:
    from patcher.app import App


class BaseGuideWindow(ctk.CTkToplevel):
    def __init__(self, parent, app: "App", title: str = "", width: int = 600, height: int = 620, **kwargs):
        super().__init__(parent, **kwargs)
        self._app = app

        self.title(title)
        self.geometry(f"{width}x{height}")
        self.minsize(width, height)
        self.resizable(False, False)

        self.transient(parent)
        self.attributes("-topmost", True)
        self.after(200, lambda: self.attributes("-topmost", False))

        header = PageHeader(self, steps=0)
        header.pack(fill="x")
        header.set_title(title)

        self.content_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.content_frame.pack(fill="both", expand=True, pady=(10, 0))

        self.footer_frame = ctk.CTkFrame(self, height=64, corner_radius=0, fg_color=BG)
        self.footer_frame.pack(fill="x")
        self.footer_frame.grid_propagate(False)
        self.footer_frame.rowconfigure(0, weight=1)
        self.footer_frame.columnconfigure(0, weight=1)

        self.close_button = ctk.CTkButton(
            self.footer_frame,
            text=self._app.i18n.t("btn_close"),
            width=110,
            height=34,
            font=ctk.CTkFont(weight="bold"),
            command=self.destroy,
        )
        self.close_button.grid(row=0, column=0)

    def add_step(self, title_key: str, desc_key: str, command: str = "", button_url: str = "",
                 button_text_key: str = ""):
        card = Card(self.content_frame, text_width=500)
        card.add_title(self._app.i18n.t(title_key))
        card.add_text(self._app.i18n.t(desc_key))

        if command:
            cmd_container = card.add(ctk.CTkFrame(card.body, fg_color=BG, corner_radius=6), gap=10)

            cmd_box = ctk.CTkTextbox(
                cmd_container,
                font=ctk.CTkFont(family="Courier", size=12),
                fg_color="transparent",
                text_color=TEXT,
                height=60,
                wrap="word"
            )
            cmd_box.insert("0.0", command)
            cmd_box.configure(state="disabled")
            cmd_box.pack(side="left", fill="x", expand=True, padx=5, pady=5)

            def copy_to_clipboard(text=command):
                self.clipboard_clear()
                self.clipboard_append(text)

            copy_btn = ctk.CTkButton(
                cmd_container,
                text=self._app.i18n.t("btn_copy"),
                width=50,
                height=24,
                command=copy_to_clipboard,
                **SECONDARY_BUTTON,
            )
            copy_btn.pack(side="right", padx=10, pady=10, anchor="ne")

        if button_url:
            btn_text = self._app.i18n.t(button_text_key) if button_text_key else self._app.i18n.t("btn_open_link")
            card.add_button(btn_text, lambda url=button_url: webbrowser.open(url))
