import customtkinter as ctk
from patcher.core import GIGABYTE, MEGABYTE, DiskSpace, Patcher, PatchMode, Planner
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import ROW_TEXT_WIDTH, Card, SideCard


class SummaryPage(BasePage):
    step = 8

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        self.needed_space = 0

    def on_enter(self):
        for widget in self.winfo_children():
            widget.destroy()

        t = self._app.i18n.t
        context, settings = self._app.context, self._app.settings
        planner = Planner(context.games)
        minutes, space_mb = planner.estimate(context.selected_components)
        self.needed_space = space_mb * MEGABYTE
        if settings.create_backup:
            self.needed_space += sum(Patcher.backup_space(game) for game in planner.plan(context.selected_components))

        games, details = ctk.CTkFrame(self, fg_color="transparent"), ctk.CTkFrame(self, fg_color="transparent")
        games.pack(side="left", fill="both", expand=True)
        details.pack(side="left", fill="y")

        picked = Card(games, text_width=ROW_TEXT_WIDTH)
        picked.pack(padx=(20, 6))
        picked.add_section(t("summary_games"), [f"{component.name} ({component.patch.name})"
                                                for component in planner.patchable(context.selected_components)])

        estimates = SideCard(details)
        estimates.pack(padx=(6, 20))
        estimates.add_section(t("summary_time"), [t("summary_time_est", mins=minutes)])
        estimates.add_section(t("summary_space"), [t("summary_space_est", gb=f"{self.needed_space / GIGABYTE:.1f}")])
        disk = DiskSpace(settings.working_dir.parent)
        estimates.add_section(t("summary_available"), [t("summary_available_est", gb=f"{disk.free / GIGABYTE:.1f}")])
        clearable = f"{(disk.available - disk.free) / GIGABYTE:.1f}"
        if clearable != "0.0":
            estimates.add_section(t("summary_clearable"), [t("summary_available_est", gb=clearable)])

        options = SideCard(details)
        options.pack(padx=(6, 20))
        mode = "options_mode_latest" if settings.patch_mode == PatchMode.LATEST else "options_mode_stable"
        options.add_section(t("options_mode_title"), [t(mode)])
        options.add_section(t("options_backup_title"), self._chosen(
            options_backup_check=settings.create_backup,
            options_backup_compress=settings.create_backup and settings.compress_backup,
        ))
        if self._app.app_config.debug:
            options.add_section(t("options_debug_title"), self._chosen(
                options_debug_keep_folder=settings.keep_working_dir,
                options_debug_suppress_warnings=settings.suppress_warnings,
            ))

    def _chosen(self, **options: bool) -> list[str]:
        t = self._app.i18n.t
        return [t(key) for key, chosen in options.items() if chosen] or [t("summary_none")]

    def get_title(self) -> str:
        return self._app.i18n.t("summary_title")

    def get_next_page_key(self) -> PageRoute:
        return PageRoute.PROGRESS

    def get_back_page_key(self) -> PageRoute:
        context = self._app.context
        if Planner(context.games).find_downgrades(context.selected_components):
            return PageRoute.DOWNGRADE
        return PageRoute.LIMITATIONS

    def get_next_button_text(self) -> str:
        return self._app.i18n.t("btn_patch")
