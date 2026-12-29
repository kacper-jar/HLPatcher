import tkinter
from pathlib import Path

import customtkinter as ctk

LOGO_PATH = Path(__file__).resolve().parents[2] / "data" / "logo.png"
STEPS = 9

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

NOTE_SIZE = 11
SMALL_SIZE = 12
TEXT_SIZE = 13
STATUS_SIZE = 14
NAME_SIZE = 16
TITLE_SIZE = 24

SIDE_MARGIN = 40
TEXT_WIDTH = 540
ROW_TEXT_WIDTH = 320
ROW_BUTTON_WIDTH = 260
ROW_DROPDOWN_WIDTH = 190
DROPDOWN_ROW_TEXT_WIDTH = 168
LIST_TEXT_WIDTH = 460
SIDE_TEXT_WIDTH = 218
NARROW_SIDE_TEXT_WIDTH = 165
DIALOG_TEXT_WIDTH = 380
CONTROL_HEIGHT = 34
ICON_SIZE = 24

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


def tinted(color: str, strength: float) -> str:
    return "#" + "".join(f"{round(int(color[i:i + 2], 16) * strength):02X}" for i in (1, 3, 5))


class AutoScrollbarFrame(ctk.CTkScrollableFrame):
    def __init__(self, parent, **style):
        super().__init__(parent, **style)
        self._scrollbar.configure(height=0)
        self._scrollbar.grid_remove()
        self.bind("<Configure>", self._fit, add=True)

    def _fit_frame_dimensions_to_canvas(self, event):
        super()._fit_frame_dimensions_to_canvas(event)
        self._fit()

    def _fit(self, event=None):
        if self.winfo_reqheight() > self._parent_canvas.winfo_height() > 1:
            self._scrollbar.grid()
        else:
            self._scrollbar.grid_remove()


class ScrollArea(AutoScrollbarFrame):
    def __init__(self, parent):
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self._floor = ctk.CTkFrame(self, width=0, height=0, fg_color="transparent")
        self._floor.pack(side="left", fill="y")
        self._shown = []

    def _fit_frame_dimensions_to_canvas(self, event):
        self._floor.configure(height=event.height)
        super()._fit_frame_dimensions_to_canvas(event)

    def _fit(self, event=None):
        super()._fit(event)
        if self.pack_slaves() != self._shown:
            self._shown = self.pack_slaves()
            self._parent_canvas.yview_moveto(0)


class Hint(ctk.CTkLabel):
    def __init__(self, parent, text: str, **kwargs):
        super().__init__(parent, text=text, font=ctk.CTkFont(size=SMALL_SIZE), justify="center", wraplength=TEXT_WIDTH,
                         **kwargs)


class Message(ctk.CTkLabel):
    def __init__(self, parent, text: str, **kwargs):
        super().__init__(parent, text=text, justify="center", wraplength=TEXT_WIDTH, **kwargs)


class Status(ctk.CTkLabel):
    def __init__(self, parent, text: str, muted: bool = False, **kwargs):
        font = ctk.CTkFont(size=TEXT_SIZE if muted else STATUS_SIZE, weight="bold")
        super().__init__(parent, text=text, font=font, text_color=MUTED if muted else None, justify="center",
                         wraplength=TEXT_WIDTH, **kwargs)


class Note(ctk.CTkLabel):
    def __init__(self, parent, text: str, wraplength: int = TEXT_WIDTH, **kwargs):
        kwargs.setdefault("justify", "center")
        super().__init__(parent, text=text, font=ctk.CTkFont(size=NOTE_SIZE), text_color=MUTED, wraplength=wraplength,
                         **kwargs)


class FooterStatus(ctk.CTkLabel):
    def __init__(self, parent):
        super().__init__(parent, text="", font=ctk.CTkFont(size=NOTE_SIZE, weight="bold"), justify="center",
                         wraplength=260)


class PrimaryButton(ctk.CTkButton):
    def __init__(self, parent, text: str, command):
        super().__init__(parent, text=text, command=command, width=110, height=CONTROL_HEIGHT,
                         font=ctk.CTkFont(weight="bold"))


class SecondaryButton(ctk.CTkButton):
    def __init__(self, parent, text: str, command, width: int = 80, height: int = CONTROL_HEIGHT, **style):
        super().__init__(parent, text=text, command=command, width=width, height=height,
                         **{**SECONDARY_BUTTON, **style})


class TextField(ctk.CTkEntry):
    def __init__(self, parent, variable: ctk.StringVar):
        super().__init__(parent, textvariable=variable, width=300, height=CONTROL_HEIGHT)


class Dropdown(ctk.CTkOptionMenu):
    def __init__(self, parent, values: list[str], selected: str, command, width: int = 120, **style):
        super().__init__(parent, values=values, command=command, width=width, **style)
        self.set(selected)


class ProgressBar(ctk.CTkProgressBar):
    def __init__(self, parent):
        super().__init__(parent, width=TEXT_WIDTH)
        self.set(0)


class GameName(ctk.CTkFrame):
    def __init__(self, parent):
        super().__init__(parent, fg_color="transparent")
        self._icon: tkinter.Image | None = None
        self._icon_label = tkinter.Label(self, bg=BG, borderwidth=0, highlightthickness=0)
        self._name_label = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=NAME_SIZE, weight="bold"),
                                        wraplength=TEXT_WIDTH - 2 * ICON_SIZE)
        self._name_label.pack(side="right")

    def show(self, name: str, icon: tkinter.Image | None):
        self._icon = icon
        self._icon_label.configure(image=icon or "")
        if icon:
            self._icon_label.pack(side="left", padx=(0, 12))
        else:
            self._icon_label.pack_forget()
        self._name_label.configure(text=name)


class CommandBox(ctk.CTkFrame):
    def __init__(self, parent, command: str, copy_text: str):
        super().__init__(parent, fg_color=BG, corner_radius=6)
        self._command = command

        box = ctk.CTkTextbox(self, font=ctk.CTkFont(family="Courier", size=SMALL_SIZE), fg_color="transparent",
                             height=60, wrap="word")
        box.insert("0.0", command)
        box.configure(state="disabled")
        box.pack(side="left", fill="x", expand=True, padx=5, pady=5)

        SecondaryButton(self, copy_text, self._copy, width=50, height=24).pack(side="right", padx=10, pady=10,
                                                                               anchor="ne")

    def _copy(self):
        self.clipboard_clear()
        self.clipboard_append(self._command)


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

    def add_section(self, title: str, lines: list[str]) -> list[ctk.CTkLabel]:
        style = {"height": 0, "anchor": "w", "justify": "left", "wraplength": self._text_width}
        self.add(ctk.CTkLabel(self.body, text=title, font=ctk.CTkFont(weight="bold"), **style), gap=14)
        return [self.add(ctk.CTkLabel(self.body, text=line, **style)) for line in lines]

    def add_button(self, text: str, command, **style) -> ctk.CTkButton:
        return self.add(SecondaryButton(self.body, text, command, height=28, **style), gap=10)

    def add_action(self, text: str, command, **style) -> ctk.CTkButton:
        button = SecondaryButton(self, text, command, width=ROW_BUTTON_WIDTH, height=32, **style)
        button.pack(side="right", padx=(0, 16))
        return button

    def add_dropdown(self, values: list[str], selected: str, command) -> ctk.CTkOptionMenu:
        dropdown = Dropdown(self, values, selected, command, width=ROW_DROPDOWN_WIDTH, dynamic_resizing=False)
        dropdown.configure(state="normal" if len(values) > 1 else "disabled")
        dropdown.pack(side="right", padx=(0, 16))
        return dropdown

    def add_footnotes(self, lines: list[str]):
        notes = ctk.CTkFrame(self, fg_color="transparent")
        notes.pack(before=self.body, side="bottom", fill="x", padx=16, pady=(0, 14))
        for line in lines:
            Note(notes, line, wraplength=self._text_width + ROW_DROPDOWN_WIDTH, height=0, anchor="w",
                 justify="left").pack(fill="x", pady=(0, 2))

    def add_radio(self, text: str, variable: ctk.Variable, value: str) -> ctk.CTkRadioButton:
        return self.add(ctk.CTkRadioButton(self.body, text=text, variable=variable, value=value), gap=8)

    def add_checkbox(self, text: str, variable: ctk.Variable) -> ctk.CTkCheckBox:
        return self.add(ctk.CTkCheckBox(self.body, text=text, variable=variable), gap=8)


class SideCard(Card):
    def __init__(self, parent, text_width: int = SIDE_TEXT_WIDTH):
        super().__init__(parent, text_width=text_width)


class ScrollList(AutoScrollbarFrame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **CARD_STYLE, **kwargs)
        self._parent_frame.grid_columnconfigure(1, minsize=CARD_STYLE["corner_radius"] + CARD_STYLE["border_width"])


class ListRow(ctk.CTkFrame):
    def __init__(self, parent, title: str, note: str, action: str, command):
        super().__init__(parent, fg_color=RAISED, corner_radius=6)
        self.pack(fill="x", padx=4, pady=4)

        SecondaryButton(self, action, command, height=28).pack(side="right", padx=10, pady=10)
        text = ctk.CTkFrame(self, fg_color="transparent")
        text.pack(side="left", fill="x", padx=10, pady=8)
        style = {"height": 0, "anchor": "w", "justify": "left", "wraplength": LIST_TEXT_WIDTH}
        ctk.CTkLabel(text, text=title, font=ctk.CTkFont(weight="bold"), **style).pack(fill="x")
        if note:
            Note(text, note, **style).pack(fill="x")


class CheckGroup(ctk.CTkFrame):
    def __init__(self, parent, title: str, on_change):
        super().__init__(parent, fg_color="transparent")
        self.pack(fill="x")
        self._on_change = on_change
        self._choices: list[ctk.BooleanVar] = []
        self._all_var = ctk.BooleanVar(value=False)

        header = ctk.CTkFrame(self, fg_color=RAISED, corner_radius=6)
        header.pack(fill="x", padx=4, pady=(8, 4))
        self._all_box = ctk.CTkCheckBox(header, text=title, variable=self._all_var, command=self._toggle_all,
                                        font=ctk.CTkFont(size=TEXT_SIZE, weight="bold"), state="disabled")
        self._all_box.pack(fill="x", padx=10, pady=8)

    def add(self, text: str, enabled: bool, checked: bool) -> ctk.BooleanVar:
        variable = ctk.BooleanVar(value=checked)
        box = ctk.CTkCheckBox(self, text=f"  {text}", variable=variable, command=self._follow_choices,
                              font=ctk.CTkFont(size=SMALL_SIZE), state="normal" if enabled else "disabled")
        box.pack(fill="x", padx=(28, 8), pady=3)
        if enabled:
            self._choices.append(variable)
            self._all_var.set(all(choice.get() for choice in self._choices))
            self._all_box.configure(state="normal")
        return variable

    def _toggle_all(self):
        for variable in self._choices:
            variable.set(self._all_var.get())
        self._on_change()

    def _follow_choices(self):
        self._all_var.set(all(variable.get() for variable in self._choices))
        self._on_change()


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

        self._title_label = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=TITLE_SIZE, weight="bold"), anchor="w")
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


class Footer(ctk.CTkFrame):
    def __init__(self, parent):
        super().__init__(parent, height=64, corner_radius=0, fg_color=BG)
        self.grid_propagate(False)
        self.rowconfigure(0, weight=1)


class WarningDialog(ctk.CTkToplevel):
    def __init__(self, parent, title: str, text: str, close: str):
        super().__init__(parent)
        self._parent = parent

        self.title("HLPatcher")
        self.resizable(False, False)
        self.transient(parent)
        for key in ("<Return>", "<Escape>"):
            self.bind(key, lambda event: self.destroy())

        style = {"anchor": "w", "justify": "left", "wraplength": DIALOG_TEXT_WIDTH}
        ctk.CTkLabel(self, text=title, font=ctk.CTkFont(weight="bold"), **style).pack(fill="x", padx=20, pady=(16, 5))
        ctk.CTkLabel(self, text=text, **style).pack(fill="x", padx=20)

        self._footer = Footer(self)
        self._footer.pack(fill="x")
        self._footer.columnconfigure(0, weight=1)
        PrimaryButton(self._footer, close, self.destroy).grid(row=0, column=1, padx=(8, 20))

        self._center()
        self.focus_force()

    def _center(self):
        self.update_idletasks()
        x = self._parent.winfo_rootx() + (self._parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = self._parent.winfo_rooty() + (self._parent.winfo_height() - self.winfo_reqheight()) // 2
        self.geometry(f"+{x}+{y}")


class ConfirmDialog(WarningDialog):
    def __init__(self, parent, title: str, text: str, confirm: str, cancel: str, on_confirm):
        super().__init__(parent, title, text, close=cancel)
        self._on_confirm = on_confirm
        SecondaryButton(self._footer, confirm, self._confirm).grid(row=0, column=0, sticky="e")
        self._center()

    def _confirm(self):
        self.destroy()
        self._on_confirm()


class NavigationFooter(Footer):
    def __init__(self, parent, on_quit, on_back, on_next):
        super().__init__(parent)
        self.columnconfigure(1, weight=1)

        self._quit_button = SecondaryButton(self, "Quit", on_quit, **QUIET_BUTTON)
        self._quit_button.grid(row=0, column=0, padx=(SIDE_MARGIN - 10, 10), sticky="w")

        self.custom_container = ctk.CTkFrame(self, fg_color="transparent")
        self.custom_container.grid(row=0, column=1, sticky="nsew", padx=10)
        self.custom_container.grid_rowconfigure(0, weight=1)
        self.custom_container.grid_columnconfigure(0, weight=1)
        self._current_custom_widget = None

        self._back_button = SecondaryButton(self, "Back", on_back)
        self._back_button.grid(row=0, column=2, sticky="e")

        self._next_button = PrimaryButton(self, "Next", on_next)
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

    def set_custom_content(self, widget: ctk.CTkFrame | None):
        if self._current_custom_widget:
            self._current_custom_widget.destroy()

        self._current_custom_widget = widget
        if self._current_custom_widget:
            self._current_custom_widget.grid(row=0, column=0, sticky="nsew")

    def retranslate(self, i18n):
        self._quit_button.configure(text=i18n.t("btn_quit"))
        self._back_button.configure(text=i18n.t("btn_back"))
