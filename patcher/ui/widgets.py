import customtkinter as ctk

CARD_COLOR = "gray20"
GROUP_COLOR = "gray25"
MUTED = "gray60"
ERROR = "#e74c3c"
SUCCESS = "#2ecc71"
WARNING = "#f39c12"
SPONSOR = "#FFDD00"

CARD_RADIUS = 8
CARD_TEXT_WIDTH = 320
PAGE_TEXT_WIDTH = 350

DANGER_BUTTON = {"fg_color": "#c0392b", "hover_color": ERROR}
SECONDARY_BUTTON = {"fg_color": "gray40", "hover_color": "gray50"}
SUCCESS_BUTTON = {"fg_color": "#27ae60", "hover_color": SUCCESS}
SPONSOR_BUTTON = {"fg_color": SPONSOR, "hover_color": "#E6C700", "text_color": "black"}


class Hint(ctk.CTkLabel):
    def __init__(self, parent, text: str, **kwargs):
        super().__init__(parent, text=text, font=ctk.CTkFont(size=12), justify="center",
                         wraplength=PAGE_TEXT_WIDTH, **kwargs)


class Message(ctk.CTkLabel):
    def __init__(self, parent, text: str, **kwargs):
        super().__init__(parent, text=text, justify="center", wraplength=PAGE_TEXT_WIDTH, **kwargs)


class Status(ctk.CTkLabel):
    def __init__(self, parent, text: str, muted: bool = False, **kwargs):
        font = ctk.CTkFont(size=13 if muted else 14, weight="bold")
        super().__init__(parent, text=text, font=font, text_color=MUTED if muted else None, justify="center",
                         wraplength=PAGE_TEXT_WIDTH, **kwargs)


class Note(ctk.CTkLabel):
    def __init__(self, parent, text: str, wraplength: int = PAGE_TEXT_WIDTH, **kwargs):
        kwargs.setdefault("justify", "center")
        super().__init__(parent, text=text, font=ctk.CTkFont(size=11), text_color=MUTED, wraplength=wraplength,
                         **kwargs)


class Card(ctk.CTkFrame):
    def __init__(self, parent, text_width: int = CARD_TEXT_WIDTH):
        super().__init__(parent, fg_color=CARD_COLOR, corner_radius=CARD_RADIUS)
        self.pack(fill="x", padx=20, pady=5)
        self._text_width = text_width
        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="x", padx=15, pady=10)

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
        return self.add(ctk.CTkButton(self.body, text=text, command=command, **style), gap=10)

    def add_radio(self, text: str, variable: ctk.Variable, value: str) -> ctk.CTkRadioButton:
        return self.add(ctk.CTkRadioButton(self.body, text=text, variable=variable, value=value), gap=8)

    def add_checkbox(self, text: str, variable: ctk.Variable) -> ctk.CTkCheckBox:
        return self.add(ctk.CTkCheckBox(self.body, text=text, variable=variable), gap=8)
