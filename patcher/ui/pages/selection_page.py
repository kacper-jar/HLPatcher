import customtkinter as ctk
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.pages.hl2_edition_page import Hl2EditionPage
from patcher.ui.widgets import CheckGroup, Hint, ScrollList, SideCard
from patcher.core import GIGABYTE, MEGABYTE, Component, DiskSpace, Game, Planner


class SelectionPage(BasePage):
    step = 3

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        Hint(self, self._app.i18n.t("selection_hint")).pack(pady=(0, 10))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=(0, 8))
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self._list = ScrollList(body)
        self._list.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        self._side = ctk.CTkFrame(body, fg_color="transparent")
        self._side.grid(row=0, column=1, sticky="n")

        self._choices: list[tuple[Component, ctk.BooleanVar]] = []
        self._last_checked: dict[str, bool] = {}

    def on_enter(self):
        self._last_checked.update((component.id, checked.get()) for component, checked in self._choices)
        for widget in self._list.winfo_children() + self._side.winfo_children():
            widget.destroy()
        self._choices.clear()

        t = self._app.i18n.t
        estimates = SideCard(self._side)
        estimates.pack(padx=0, pady=0)
        self._time_label = estimates.add_section(t("summary_time"), [""])[0]
        self._space_label = estimates.add_section(t("summary_space"), [""])[0]
        disk = DiskSpace(self._app.context.working_dir.parent)
        estimates.add_section(t("summary_available"), [t("summary_available_est", gb=f"{disk.free / GIGABYTE:.1f}")])
        clearable = f"{(disk.available - disk.free) / GIGABYTE:.1f}"
        if clearable != "0.0":
            estimates.add_section(t("summary_clearable"), [t("summary_available_est", gb=clearable)])

        games = self._app.context.games
        self._planner = Planner(games)
        for game in games:
            self._add_game(game)

        self._on_selection_changed()

    def _add_game(self, game: Game):
        group = CheckGroup(self._list, game.name, self._on_selection_changed)
        for component in game.components:
            if not component.auto_select:
                status = "" if component.needs_patch else self._app.i18n.t("selection_already_patched")
                checked = self._last_checked.get(component.id, component.needs_patch)
                choice = group.add(f"{component.name}{status}", component.needs_patch, checked)
                self._choices.append((component, choice))

    def _on_selection_changed(self):
        t = self._app.i18n.t
        minutes, space_mb = self._planner.estimate(self._selected_components())
        self._time_label.configure(text=t("summary_time_est", mins=minutes))
        self._space_label.configure(text=t("summary_space_est", gb=f"{space_mb * MEGABYTE / GIGABYTE:.1f}"))
        self._app.footer.set_next_enabled(self.can_go_next())

    def _selected_components(self) -> list[Component]:
        return [component for component, checked in self._choices if checked.get()]

    def can_go_next(self) -> bool:
        return bool(self._selected_components())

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
