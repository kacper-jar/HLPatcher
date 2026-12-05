import tkinter
from pathlib import Path
from typing import TYPE_CHECKING
import customtkinter as ctk

from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import ACCENT, BG, BORDER, QUIET_BUTTON, RAISED, SECONDARY_BUTTON, SIDE_MARGIN

LOGO_PATH = Path(__file__).resolve().parents[2] / "data" / "logo.png"
STEPS = 5

if TYPE_CHECKING:
    from patcher.app import App


class BasePage(ctk.CTkFrame):
    step: int | None = None
    shows_logo = False

    def __init__(self, parent, app: "App", **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self._app = app

    def get_title(self) -> str:
        raise NotImplementedError(f"{type(self).__name__} has no title")

    def on_enter(self):
        pass

    def on_leave(self):
        pass

    def can_go_next(self) -> bool:
        return True

    def can_go_back(self) -> bool:
        return True

    def get_next_page_key(self) -> PageRoute | None:
        return None

    def get_back_page_key(self) -> PageRoute | None:
        return None

    def show_back_button(self) -> bool:
        return True

    def show_next_button(self) -> bool:
        return True

    def get_next_button_text(self) -> str:
        return self._app.i18n.t("btn_next")

    def get_custom_footer_widget(self, parent: ctk.CTkFrame) -> ctk.CTkFrame | None:
        return None


class PageHeader(ctk.CTkFrame):
    def __init__(self, parent, steps: int = STEPS, **kwargs):
        super().__init__(parent, corner_radius=0, fg_color=BG, **kwargs)

        self._segments = []
        if steps:
            bar = ctk.CTkFrame(self, fg_color="transparent", height=3)
            bar.pack(fill="x", padx=SIDE_MARGIN, pady=(18, 0))
            for index in range(steps):
                bar.grid_columnconfigure(index, weight=1, uniform="step")
                segment = ctk.CTkFrame(bar, height=3, corner_radius=0, fg_color=BORDER)
                segment.grid(row=0, column=index, sticky="ew", padx=(6 if index else 0, 0))
                self._segments.append(segment)

        self._title_label = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=24, weight="bold"), anchor="w")
        self._title_label.pack(fill="x", padx=SIDE_MARGIN, pady=14)

        self._logo = tkinter.PhotoImage(master=self, file=LOGO_PATH)
        self._logo_label = tkinter.Label(self, image=self._logo, bg=BG, borderwidth=0, highlightthickness=0)

    def set_title(self, title: str):
        self._title_label.configure(text=title)

    def set_step(self, step: int | None):
        for number, segment in enumerate(self._segments, start=1):
            segment.configure(fg_color=ACCENT if step and number <= step else BORDER)

    def set_logo_visible(self, visible: bool):
        if visible:
            self._logo_label.place(in_=self._title_label, relx=1.0, rely=0.5, anchor="e")
        else:
            self._logo_label.place_forget()


class NavigationFooter(ctk.CTkFrame):
    def __init__(self, parent, on_quit, on_back, on_next, **kwargs):
        super().__init__(parent, height=64, corner_radius=0, fg_color=BG, **kwargs)
        self.grid_propagate(False)
        self.rowconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)

        self._quit_button = ctk.CTkButton(self, text="Quit", width=80, height=34, command=on_quit, **QUIET_BUTTON)
        self._quit_button.grid(row=0, column=0, padx=(SIDE_MARGIN - 10, 10), sticky="w")

        self.custom_container = ctk.CTkFrame(self, fg_color="transparent")
        self.custom_container.grid(row=0, column=1, sticky="nsew", padx=10)
        self.custom_container.grid_rowconfigure(0, weight=1)
        self.custom_container.grid_columnconfigure(0, weight=1)
        self._current_custom_widget = None

        self._back_button = ctk.CTkButton(self, text="Back", width=80, height=34, command=on_back,
                                          **SECONDARY_BUTTON)
        self._back_button.grid(row=0, column=2, sticky="e")

        self._next_button = ctk.CTkButton(self, text="Next", width=110, height=34,
                                          font=ctk.CTkFont(weight="bold"), command=on_next)
        self._next_button.grid(row=0, column=3, padx=(8, SIDE_MARGIN), sticky="e")

    def set_back_visible(self, visible: bool):
        if visible:
            padx = 0 if self._next_button.grid_info() else (0, SIDE_MARGIN)
            self._back_button.grid(row=0, column=2, padx=padx, sticky="e")
        else:
            self._back_button.grid_remove()

    def set_next_visible(self, visible: bool):
        if visible:
            self._next_button.grid(row=0, column=3, padx=(8, SIDE_MARGIN), sticky="e")
            if self._back_button.grid_info():
                self._back_button.grid_configure(padx=0)
        else:
            self._next_button.grid_remove()
            if self._back_button.grid_info():
                self._back_button.grid_configure(padx=(0, SIDE_MARGIN))

    def set_next_text(self, text: str):
        self._next_button.configure(text=text)

    def set_next_enabled(self, enabled: bool):
        self._next_button.configure(state="normal" if enabled else "disabled",
                                    fg_color=ACCENT if enabled else RAISED)

    def set_back_enabled(self, enabled: bool):
        self._back_button.configure(state="normal" if enabled else "disabled")

    def set_custom_content(self, widget: ctk.CTkFrame | None):
        if self._current_custom_widget:
            self._current_custom_widget.destroy()

        self._current_custom_widget = widget
        if self._current_custom_widget:
            self._current_custom_widget.grid(row=0, column=0, sticky="nsew")

    def retranslate(self, i18n):
        self._quit_button.configure(text=i18n.t("btn_quit"))
        self._back_button.configure(text=i18n.t("btn_back"))
