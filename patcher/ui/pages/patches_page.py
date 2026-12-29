import customtkinter as ctk
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import (DROPDOWN_ROW_TEXT_WIDTH, NARROW_SIDE_TEXT_WIDTH, AutoScrollbarFrame, Card, Hint,
                                SideCard)
from patcher.core import GIGABYTE, MEGABYTE, Component, DiskSpace, Patch, Planner, load_components_config


class PatchesPage(BasePage):
    step = 4

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        Hint(self, self._app.i18n.t("patches_hint")).pack(pady=(0, 10))

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=(0, 8))
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self._list = AutoScrollbarFrame(body, fg_color="transparent", corner_radius=0)
        self._list.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        self._side = ctk.CTkFrame(body, fg_color="transparent")
        self._side.grid(row=0, column=1, sticky="n")

        self._picked: dict[str, Patch] = {}

    def on_enter(self):
        for widget in self._list.winfo_children() + self._side.winfo_children():
            widget.destroy()

        self._planner = Planner(self._app.context.games)
        for component in self._app.context.selected_components:
            self._add_component(component)

        t = self._app.i18n.t
        estimates = SideCard(self._side, text_width=NARROW_SIDE_TEXT_WIDTH)
        estimates.pack(padx=0, pady=0)
        self._time_label = estimates.add_section(t("summary_time"), [""])[0]
        self._space_label = estimates.add_section(t("summary_space"), [""])[0]
        disk = DiskSpace(self._app.settings.working_dir.parent)
        estimates.add_section(t("summary_available"), [t("summary_available_est", gb=f"{disk.free / GIGABYTE:.1f}")])
        clearable = f"{(disk.available - disk.free) / GIGABYTE:.1f}"
        if clearable != "0.0":
            estimates.add_section(t("summary_clearable"), [t("summary_available_est", gb=clearable)])
        self._show_estimates()
        self._app.footer.set_next_enabled(self.can_go_next())

    def _add_component(self, component: Component):
        card = Card(self._list, text_width=DROPDOWN_ROW_TEXT_WIDTH)
        card.pack(padx=0, pady=(0, 10))
        card.add_title(component.name)

        usable = self._planner.usable_patches(component, self._app.context.selected_components)
        if not usable:
            self._explain_missing_patch(card, component)
            return

        picked = self._picked.get(component.id)
        component.patch = picked if picked in usable else usable[0]
        by_name = {patch.name: patch for patch in usable}
        card.add_dropdown(list(by_name), component.patch.name, lambda name: self._pick(component, by_name[name]))

    def _explain_missing_patch(self, card: Card, component: Component):
        t = self._app.i18n.t
        components, selected = load_components_config(), self._app.context.selected_components
        card.add_dropdown([t("patches_none")], t("patches_none"), None)
        card.add_footnotes([t("patches_none_desc"), *(
            t("patches_none_needs", patch=patch.name, games=", ".join(
                components[i]["name"] for i in self._planner.unmet_requirements(patch, selected)))
            for patch in component.patches)])

    def _pick(self, component: Component, patch: Patch):
        self._picked[component.id] = component.patch = patch
        self._show_estimates()

    def _show_estimates(self):
        t = self._app.i18n.t
        minutes, space_mb = self._planner.estimate(self._app.context.selected_components)
        self._time_label.configure(text=t("summary_time_est", mins=minutes))
        self._space_label.configure(text=t("summary_space_est", gb=f"{space_mb * MEGABYTE / GIGABYTE:.1f}"))

    def can_go_next(self) -> bool:
        return bool(self._planner.patchable(self._app.context.selected_components))

    def get_title(self) -> str:
        return self._app.i18n.t("patches_title")

    def get_next_page_key(self) -> PageRoute:
        return PageRoute.OPTIONS

    def get_back_page_key(self) -> PageRoute:
        return PageRoute.SELECTION
