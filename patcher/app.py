import logging
import shutil
import threading
from pathlib import Path
from queue import Empty, SimpleQueue
import customtkinter as ctk

import patcher
from patcher.core import (
    GIGABYTE,
    MEGABYTE,
    AppConfig,
    DiskSpace,
    GameDetector,
    GuideRegistry,
    I18n,
    PatchContext,
    Patcher,
    Planner,
    UpdateInfo,
    Updater,
)
from patcher.ui import (
    ConfirmDialog,
    Hl2EditionPage,
    NavigationFooter,
    PageHeader,
    PageRoute,
    Router,
    ScrollArea,
    WarningDialog,
    apply_theme,
)

logger = logging.getLogger(__name__)


class App(ctk.CTk):
    def __init__(self, config: AppConfig):
        apply_theme()
        super().__init__()
        self.app_config = config
        self._quitting = False
        self._quit_dialog: ConfirmDialog | None = None

        self.title("HLPatcher")
        width, height = 720, 560
        x = (self.winfo_screenwidth() - width) // 2
        y = (self.winfo_screenheight() - height) // 3
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.minsize(width, height)
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self._on_quit)
        self.createcommand("::tk::mac::Quit", self._on_quit)

        self.lift()
        self.attributes("-topmost", True)
        self.focus_force()
        self.after(200, lambda: self.attributes("-topmost", False))

        self.context = PatchContext(
            script_dir=Path(__file__).resolve().parent.parent,
            keep_working_dir=config.debug,
        )
        self.update_info: UpdateInfo | None = None
        self._update_check_job: str | None = None

        locales_dir = self.context.script_dir / "data" / "locales"
        self.i18n = I18n(locales_dir)
        self.i18n.on_language_changed = self._on_language_changed

        guides_dir = self.context.script_dir / "data" / "guides"
        self.guide_registry = GuideRegistry(guides_dir)

        self._update_results: SimpleQueue[UpdateInfo | None] | None = self._start_update_check()

        self._header = PageHeader(self)
        self._header.pack(fill="x")

        self._content_frame = ScrollArea(self)
        self._content_frame.pack(fill="both", expand=True, padx=20, pady=(16, 0))

        self.footer = NavigationFooter(
            self,
            on_quit=self._on_quit,
            on_back=lambda: self.router.go_back(),
            on_next=lambda: self.router.go_next(),
        )
        self.footer.retranslate(self.i18n)
        self.footer.pack(fill="x")

        self.router = Router(self, self._content_frame, self._header, self.footer)
        self.router.route_interceptor = self._on_route_intercept
        self.router.show_page(PageRoute.WELCOME)

    def report_callback_exception(self, exc, val, tb):
        logger.error("Unhandled error in the interface", exc_info=(exc, val, tb))

    def _on_language_changed(self, lang_code: str):
        self.footer.retranslate(self.i18n)

        current = self.router.current_page_key
        self.router.invalidate_page(current)
        self.router.show_page(current)
        if current == PageRoute.WELCOME and self._update_check_job is not None:
            self.footer.set_next_enabled(False)

    def _start_update_check(self) -> SimpleQueue[UpdateInfo | None]:
        results: SimpleQueue[UpdateInfo | None] = SimpleQueue()

        def check():
            results.put(Updater().check_for_update(patcher.__version__))

        threading.Thread(target=check, daemon=True).start()
        return results

    def _resume_after_update_check(self):
        self._update_check_job = None
        if self.router.current_page_key == PageRoute.WELCOME:
            self.router.go_next()

    def _on_route_intercept(self, current_key: PageRoute, next_key: PageRoute) -> PageRoute | None:
        if next_key == PageRoute.SCAN_AND_ROUTE:
            self._scan_and_route()
            return PageRoute.HALT

        if next_key == PageRoute.CHECK_DOWNGRADE:
            self._check_downgrade_needed()
            return PageRoute.HALT

        if current_key == PageRoute.HL2_EDITION and next_key == PageRoute.SELECTION:
            if all(game.all_patched for game in self.context.games):
                return PageRoute.ALL_PATCHED

        if current_key == PageRoute.SELECTION and next_key == PageRoute.OPTIONS:
            if Planner(self.context.games).find_missing_dependencies(self.context.selected_components):
                return PageRoute.HL2_REQUIRED

        if current_key == PageRoute.OPTIONS:
            needed, disk = self._needed_space(), DiskSpace(self.context.working_dir.parent)
            if needed > disk.free:
                self._show_low_space(needed, disk)
                return PageRoute.HALT

        if current_key == PageRoute.WELCOME:
            if self._update_results is not None:
                try:
                    self.update_info = self._update_results.get_nowait()
                except Empty:
                    self.footer.set_next_enabled(False)
                    if self._update_check_job is None:
                        self._update_check_job = self.after(100, self._resume_after_update_check)
                    return PageRoute.HALT
                self._update_results = None

            if self.update_info and self.update_info.update_available:
                return PageRoute.UPDATE_AVAILABLE

        return None

    def _needed_space(self) -> int:
        context = self.context
        planner = Planner(context.games)
        needed = planner.estimate(context.selected_components)[1] * MEGABYTE
        if context.create_backup:
            needed += sum(Patcher.backup_space(game) for game in planner.plan(context.selected_components))
        return needed

    def _show_low_space(self, needed: int, disk: DiskSpace):
        t = self.i18n.t
        gigabytes = lambda size: f"{size / GIGABYTE:.1f}"
        if needed > disk.available:
            desc = t("low_space_desc", needed=gigabytes(needed), free=gigabytes(disk.available))
            dialog = WarningDialog(self, t("low_space_title"), desc, close=t("btn_close"))
        else:
            desc = t("tight_space_desc", needed=gigabytes(needed), free=gigabytes(disk.free),
                     extra=gigabytes(disk.available - disk.free))
            dialog = ConfirmDialog(self, t("tight_space_title"), desc, confirm=t("btn_proceed"), cancel=t("btn_back"),
                                   on_confirm=lambda: self.router.show_page(PageRoute.LIMITATIONS))
        dialog.grab_set()

    def _on_quit(self):
        if self._quitting:
            return
        if self.router.current_page_key == PageRoute.PROGRESS:
            self._confirm_quit()
        else:
            self._quit()

    def _confirm_quit(self):
        self.deiconify()
        if self._quit_dialog and self._quit_dialog.winfo_exists():
            self._quit_dialog.lift()
            return
        t = self.i18n.t
        self._quit_dialog = ConfirmDialog(self, t("quit_confirm_title"), t("quit_confirm_desc"),
                                          confirm=t("btn_quit"), cancel=t("quit_confirm_keep"), on_confirm=self._quit)

    def _quit(self):
        self._quitting = True

        if self.router.current_page_key == PageRoute.PROGRESS:
            page = self.router.get_current_page()
            page.stop_patching()
            self._destroy_when_stopped(page)
            return

        self._cleanup_and_destroy()

    def _destroy_when_stopped(self, page):
        if page.is_patching():
            self.after(100, self._destroy_when_stopped, page)
            return
        self._cleanup_and_destroy()

    def _cleanup_and_destroy(self):
        if self._update_check_job is not None:
            self.after_cancel(self._update_check_job)
        if not self.context.keep_working_dir and self.context.working_dir.exists():
            shutil.rmtree(self.context.working_dir, ignore_errors=True)
        self.destroy()

    def _scan_and_route(self):
        self.router.invalidate_page(PageRoute.HL2_EDITION)
        self.router.invalidate_page(PageRoute.SELECTION)
        self.router.invalidate_page(PageRoute.NO_GAMES)
        self.router.invalidate_page(PageRoute.ALL_PATCHED)

        detector = GameDetector(self.context.steam_library_path)
        games = detector.scan()
        self.context.detected_games = games
        self.context.games = games

        if not games:
            self.router.show_page(PageRoute.NO_GAMES)
            return

        if Planner(games).find_editions():
            version = Hl2EditionPage.version_without_asking(games)
            if version is None:
                self.router.show_page(PageRoute.HL2_EDITION)
                return
            self.context.games = Hl2EditionPage.games_for_version(games, version)

        if all(game.all_patched for game in self.context.games):
            self.router.show_page(PageRoute.ALL_PATCHED)
            return

        self.router.show_page(PageRoute.SELECTION)

    def _check_downgrade_needed(self):
        if Planner(self.context.games).find_components_to_downgrade(self.context.selected_components):
            self.router.show_page(PageRoute.DOWNGRADE)
        else:
            self.router.show_page(PageRoute.PROGRESS)
