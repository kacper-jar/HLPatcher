import re

import customtkinter as ctk
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.pages.hl2_edition_page import Hl2EditionPage
from patcher.ui.widgets import CARD_STYLE, RAISED, SIDE_CARD_WIDTH, Hint
from patcher.core import Component, Planner


class SelectionPage(BasePage):
    step = 2

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        Hint(self, self._app.i18n.t("selection_hint")).pack(pady=(0, 10))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=(0, 8))
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self._scroll_frame = ctk.CTkScrollableFrame(body, **CARD_STYLE)
        self._scroll_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        estimates = ctk.CTkFrame(body, width=SIDE_CARD_WIDTH, **CARD_STYLE)
        estimates.grid(row=0, column=1, sticky="new")
        self._time_label = self._estimate_label(estimates)
        self._time_label.pack(padx=16, pady=(14, 4))
        self._space_label = self._estimate_label(estimates)
        self._space_label.pack(padx=16, pady=(4, 14))

        self._checkboxes: dict[str, ctk.CTkCheckBox] = {}
        self._checkbox_vars: dict[str, ctk.BooleanVar] = {}
        self._parent_children: dict[str, list[str]] = {}

    def on_enter(self):
        for widget in self._scroll_frame.winfo_children():
            widget.destroy()
        self._checkboxes.clear()
        self._checkbox_vars.clear()
        self._parent_children.clear()

        games = self._app.context.games
        self._planner = Planner(games)
        for game in games:
            self._create_game_group(game)

        self._update_estimations()

    def _create_game_group(self, game):
        parent_key = f"parent_{game.name}"
        parent_var = ctk.BooleanVar(value=False)
        self._checkbox_vars[parent_key] = parent_var

        parent_frame = ctk.CTkFrame(self._scroll_frame, fg_color=RAISED, corner_radius=6)
        parent_frame.pack(fill="x", padx=4, pady=(8, 4))

        child_keys = []

        parent_checkbox = ctk.CTkCheckBox(
            parent_frame,
            text=game.name,
            variable=parent_var,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=lambda gn=game.name: self._on_parent_toggle(gn),
        )
        parent_checkbox.pack(fill="x", padx=10, pady=8)
        self._checkboxes[parent_key] = parent_checkbox

        nothing_to_patch = True
        for component in game.components:
            if component.auto_select:
                continue

            child_key = f"child_{game.name}_{component.name}"
            child_var = ctk.BooleanVar(value=component.needs_patch)
            self._checkbox_vars[child_key] = child_var
            child_keys.append(child_key)

            is_disabled = not component.needs_patch
            status_text = self._app.i18n.t("selection_already_patched") if is_disabled else ""

            child_checkbox = ctk.CTkCheckBox(
                self._scroll_frame,
                text=f"  {component.name}{status_text}",
                variable=child_var,
                font=ctk.CTkFont(size=12),
                command=lambda gn=game.name: self._on_child_toggle(gn),
            )

            if is_disabled:
                child_checkbox.configure(state="disabled")
                child_var.set(False)
            else:
                nothing_to_patch = False

            child_checkbox.pack(fill="x", padx=(28, 8), pady=3)
            self._checkboxes[child_key] = child_checkbox

        self._parent_children[game.name] = child_keys

        if nothing_to_patch:
            parent_checkbox.configure(state="disabled")
        else:
            parent_var.set(True)

    def _on_parent_toggle(self, game_name: str):
        parent_key = f"parent_{game_name}"
        parent_checked = self._checkbox_vars[parent_key].get()

        for child_key in self._parent_children.get(game_name, []):
            checkbox = self._checkboxes[child_key]
            if str(checkbox.cget("state")) != "disabled":
                self._checkbox_vars[child_key].set(parent_checked)

        self._update_estimations()

    def _on_child_toggle(self, game_name: str):
        parent_key = f"parent_{game_name}"
        child_keys = self._parent_children.get(game_name, [])

        all_checked = all(
            self._checkbox_vars[ck].get()
            for ck in child_keys
            if str(self._checkboxes[ck].cget("state")) != "disabled"
        )
        self._checkbox_vars[parent_key].set(all_checked)
        self._update_estimations()

    def _update_estimations(self):
        total_mins, total_mb = self._planner.estimate(self._selected_components())
        self._time_label.configure(text=self._estimate_text("selection_time_est", mins=total_mins))
        self._space_label.configure(text=self._estimate_text("selection_space_est", mb=total_mb))

    @staticmethod
    def _estimate_label(parent) -> ctk.CTkLabel:
        width = SIDE_CARD_WIDTH - 32
        return ctk.CTkLabel(parent, text="", font=ctk.CTkFont(size=13), width=width, wraplength=width, anchor="w",
                            justify="left")

    def _estimate_text(self, key: str, **values) -> str:
        return re.sub(r"([:：])\s*", "\\1\n", self._app.i18n.t(key, **values), count=1)

    def _selected_components(self) -> list[Component]:
        selected = []
        for game in self._app.context.games:
            for component in game.components:
                child_key = f"child_{game.name}_{component.name}"
                if child_key in self._checkbox_vars and self._checkbox_vars[child_key].get():
                    selected.append(component)
        return selected

    def can_go_next(self) -> bool:
        return any(v.get() for k, v in self._checkbox_vars.items() if k.startswith("child_"))

    def on_leave(self):
        self._app.context.selected_components = self._selected_components()

    def get_title(self) -> str:
        return self._app.i18n.t("selection_title")

    def get_next_page_key(self) -> PageRoute:
        return PageRoute.OPTIONS

    def get_back_page_key(self) -> PageRoute:
        detected = self._app.context.detected_games
        if Planner(detected).find_editions() and Hl2EditionPage.version_without_asking(detected) is None:
            return PageRoute.HL2_EDITION
        return PageRoute.LIBRARY
