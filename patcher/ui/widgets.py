import customtkinter as ctk

BG = "#000000"
SURFACE = "#0F0F0F"
RAISED = "#181818"
BORDER = "#262626"
HOVER = "#222222"
OUTLINE = "#3A3A3A"
CONTROL = "#555555"
SCROLLBAR = "#333333"
DISABLED = "#5C5C5C"
TEXT = "#FFFFFF"
MUTED = "#8F8F8F"
ACCENT = "#FF7A00"
ACCENT_HOVER = "#FF9433"
ON_ACCENT = "#000000"
ERROR = "#FF4D4F"
SUCCESS = "#3DD68C"
INFO = "#3B9EFF"
WARNING = ACCENT
SPONSOR = "#FFDD00"

SIDE_MARGIN = 40
TEXT_WIDTH = 540
ROW_TEXT_WIDTH = 320
ROW_BUTTON_WIDTH = 260
SIDE_CARD_WIDTH = 232

CARD_STYLE = {
    "fg_color": SURFACE,
    "border_color": BORDER,
    "border_width": 1,
    "corner_radius": 10,
}
SECONDARY_BUTTON = {
    "fg_color": "transparent",
    "hover_color": HOVER,
    "text_color": TEXT,
    "border_color": OUTLINE,
    "border_width": 1,
}
QUIET_BUTTON = {
    "fg_color": "transparent",
    "hover_color": HOVER,
    "text_color": MUTED,
    "border_width": 0,
}
DONE_BUTTON = {
    "fg_color": RAISED,
    "hover_color": RAISED,
    "text_color_disabled": SUCCESS,
}
SPONSOR_BUTTON = {
    "fg_color": SPONSOR,
    "hover_color": "#E6C700",
    "text_color": ON_ACCENT,
    "border_width": 0,
}

THEME = {
    "CTk": {
        "fg_color": BG,
    },
    "CTkToplevel": {
        "fg_color": BG,
    },
    "CTkFrame": {
        "fg_color": SURFACE,
        "top_fg_color": RAISED,
        "border_color": BORDER,
    },
    "CTkButton": {
        "fg_color": ACCENT,
        "hover_color": ACCENT_HOVER,
        "border_color": BORDER,
        "text_color": ON_ACCENT,
        "text_color_disabled": DISABLED,
    },
    "CTkLabel": {
        "text_color": TEXT,
    },
    "CTkEntry": {
        "fg_color": BG,
        "border_color": BORDER,
        "text_color": TEXT,
        "placeholder_text_color": MUTED,
    },
    "CTkCheckBox": {
        "fg_color": ACCENT,
        "border_color": CONTROL,
        "hover_color": ACCENT_HOVER,
        "checkmark_color": ON_ACCENT,
        "text_color": TEXT,
        "text_color_disabled": DISABLED,
    },
    "CTkRadioButton": {
        "fg_color": ACCENT,
        "border_color": CONTROL,
        "hover_color": ACCENT_HOVER,
        "text_color": TEXT,
        "text_color_disabled": DISABLED,
    },
    "CTkProgressBar": {
        "fg_color": BORDER,
        "progress_color": ACCENT,
    },
    "CTkOptionMenu": {
        "fg_color": RAISED,
        "button_color": RAISED,
        "button_hover_color": HOVER,
        "text_color": TEXT,
    },
    "CTkScrollbar": {
        "button_color": SCROLLBAR,
        "button_hover_color": CONTROL,
    },
    "CTkTextbox": {
        "fg_color": BG,
        "border_color": BORDER,
        "text_color": TEXT,
        "scrollbar_button_color": SCROLLBAR,
        "scrollbar_button_hover_color": CONTROL,
    },
    "CTkScrollableFrame": {
        "label_fg_color": RAISED,
    },
    "DropdownMenu": {
        "fg_color": RAISED,
        "hover_color": HOVER,
        "text_color": TEXT,
    },
}


def apply_theme():
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    for widget, colors in THEME.items():
        ctk.ThemeManager.theme[widget].update(colors)


class ScrollArea(ctk.CTkScrollableFrame):
    def __init__(self, parent):
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self._floor = ctk.CTkFrame(self, width=0, height=0, fg_color="transparent")
        self._floor.pack(side="left", fill="y")
        self._shown = []
        self.bind("<Configure>", self._fit, add=True)

    def _fit_frame_dimensions_to_canvas(self, event):
        super()._fit_frame_dimensions_to_canvas(event)
        self._floor.configure(height=event.height)
        self._fit()

    def _fit(self, event=None):
        if self.winfo_reqheight() > self._parent_canvas.winfo_height():
            self._scrollbar.grid()
        else:
            self._scrollbar.grid_remove()
        if self.pack_slaves() != self._shown:
            self._shown = self.pack_slaves()
            self._parent_canvas.yview_moveto(0)


class Hint(ctk.CTkLabel):
    def __init__(self, parent, text: str, **kwargs):
        super().__init__(parent, text=text, font=ctk.CTkFont(size=12), justify="center", wraplength=TEXT_WIDTH,
                         **kwargs)


class Message(ctk.CTkLabel):
    def __init__(self, parent, text: str, **kwargs):
        super().__init__(parent, text=text, justify="center", wraplength=TEXT_WIDTH, **kwargs)


class Status(ctk.CTkLabel):
    def __init__(self, parent, text: str, muted: bool = False, **kwargs):
        font = ctk.CTkFont(size=13 if muted else 14, weight="bold")
        super().__init__(parent, text=text, font=font, text_color=MUTED if muted else None, justify="center",
                         wraplength=TEXT_WIDTH, **kwargs)


class Note(ctk.CTkLabel):
    def __init__(self, parent, text: str, wraplength: int = TEXT_WIDTH, **kwargs):
        kwargs.setdefault("justify", "center")
        super().__init__(parent, text=text, font=ctk.CTkFont(size=11), text_color=MUTED, wraplength=wraplength,
                         **kwargs)


def tinted(color: str, strength: float) -> str:
    return "#" + "".join(f"{round(int(color[i:i + 2], 16) * strength):02X}" for i in (1, 3, 5))


class Card(ctk.CTkFrame):
    def __init__(self, parent, text_width: int = TEXT_WIDTH, tint: str | None = None):
        style = CARD_STYLE
        if tint:
            style = {**CARD_STYLE, "fg_color": tinted(tint, 0.12), "border_color": tinted(tint, 0.45)}
        super().__init__(parent, **style)
        self.pack(fill="x", padx=20, pady=5)
        self._text_width = text_width
        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(side="left", fill="both", expand=True, padx=16, pady=14)

    def add(self, widget, gap: int = 5, indent: int = 0, **pack):
        top = gap if len(self.body.pack_slaves()) else 0
        pack.setdefault("fill", "x")
        widget.pack(padx=(indent, 0), pady=(top, 0), **pack)
        return widget

    def add_title(self, text: str, color: str | None = None) -> ctk.CTkLabel:
        return self.add(ctk.CTkLabel(self.body, text=text, font=ctk.CTkFont(weight="bold"), text_color=color,
                                     anchor="w", justify="left", wraplength=self._text_width))

    def add_text(self, text: str, color: str | None = None) -> ctk.CTkLabel:
        return self.add(ctk.CTkLabel(self.body, text=text, text_color=color, anchor="w", justify="left",
                                     wraplength=self._text_width))

    def add_note(self, text: str) -> ctk.CTkLabel:
        return self.add(Note(self.body, text, wraplength=self._text_width - 20, anchor="w", justify="left"),
                        gap=0, indent=20)

    def add_button(self, text: str, command, **style) -> ctk.CTkButton:
        style = {**SECONDARY_BUTTON, **style}
        return self.add(ctk.CTkButton(self.body, text=text, command=command, **style), gap=10)

    def add_action(self, text: str, command, **style) -> ctk.CTkButton:
        style = {**SECONDARY_BUTTON, **style}
        button = ctk.CTkButton(self, text=text, command=command, width=ROW_BUTTON_WIDTH, height=32, **style)
        button.pack(side="right", padx=(0, 16))
        return button

    def add_radio(self, text: str, variable: ctk.Variable, value: str) -> ctk.CTkRadioButton:
        return self.add(ctk.CTkRadioButton(self.body, text=text, variable=variable, value=value), gap=8)

    def add_checkbox(self, text: str, variable: ctk.Variable) -> ctk.CTkCheckBox:
        return self.add(ctk.CTkCheckBox(self.body, text=text, variable=variable), gap=8)
