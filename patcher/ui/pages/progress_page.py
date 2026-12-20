import customtkinter as ctk
import logging
import time
import threading
import tkinter
from pathlib import Path
from queue import Empty, SimpleQueue
from patcher.ui.base_page import BasePage
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import BG, INFO, TEXT_WIDTH, WARNING, Card, Status
from patcher.core import Component, FailureReport, Patcher, Planner, SteamIcons

logger = logging.getLogger(__name__)

ICON_SIZE = 24
TAG_CARDS = {
    "long": ("progress_long_step", INFO),
    "heavy": ("progress_heavy_step", WARNING)
}


class ProgressPage(BasePage):
    step = 5

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        self._status_label = Status(self, self._app.i18n.t("progress_preparing"))
        self._status_label.pack(pady=(20, 5))

        self._game_row = ctk.CTkFrame(self, fg_color="transparent")
        self._icon: tkinter.Image | None = None
        self._icon_label = tkinter.Label(self._game_row, bg=BG, borderwidth=0, highlightthickness=0)
        self._name_label = ctk.CTkLabel(self._game_row, text="", font=ctk.CTkFont(size=16, weight="bold"),
                                        wraplength=TEXT_WIDTH - 2 * ICON_SIZE)
        self._name_label.pack(side="right")

        self._progress_bar = ctk.CTkProgressBar(self, width=TEXT_WIDTH)
        self._progress_bar.pack(pady=10, padx=20)
        self._progress_bar.set(0)

        self._step_progress_bar = ctk.CTkProgressBar(self, width=TEXT_WIDTH)
        self._step_progress_bar.pack(pady=(10, 10), padx=20)
        self._step_progress_bar.set(0)

        self._step_label = Status(self, self._app.i18n.t("progress_step_format", current=0, total=0))
        self._step_label.pack(pady=(0, 10))

        self._elapsed_time_label = Status(self, self._app.i18n.t("progress_time_format", mins=0, secs=0), muted=True)
        self._elapsed_time_label.pack(pady=(5, 10))

        self._tag_cards = {}
        for tag, (key, tint) in TAG_CARDS.items():
            self._tag_cards[tag] = Card(self, tint=tint)
            self._tag_cards[tag].add_text(self._app.i18n.t(key))
        self._show_tag_cards([])

        self._patching_thread = None
        self._events: SimpleQueue = SimpleQueue()
        self._patching_complete = False
        self._patching_error = None
        self._stop_requested = False
        self.patcher = None

    def on_enter(self):
        self._patching_complete = False
        self._patching_error = None
        self._stop_requested = False
        self._progress_bar.set(0)
        self._step_progress_bar.set(0)
        self._show_status(self._app.i18n.t("progress_preparing"))
        self._show_tag_cards([])

        self._total_components = 0
        self._current_component = 0
        self._start_time = time.time()
        self._update_timer()

        self.patcher = Patcher(
            self._app.context,
            self._app.app_config,
            component_callback=self._on_component_start_threadsafe,
            step_callback=self._on_step_start_threadsafe,
            stage_callback=self._on_stage_threadsafe,
        )
        self._events = SimpleQueue()
        self._patching_thread = threading.Thread(target=self._run_patching, daemon=True)
        self._patching_thread.start()
        self.after(50, self._drain_events)

    def _post(self, callback, *args):
        self._events.put((callback, args))

    def _drain_events(self):
        while True:
            try:
                callback, args = self._events.get_nowait()
            except Empty:
                break
            callback(*args)
        if self.is_patching() or not self._events.empty():
            self.after(50, self._drain_events)

    def _update_timer(self):
        if not self._patching_complete and not self._patching_error:
            elapsed = int(time.time() - self._start_time)
            mins, secs = divmod(elapsed, 60)
            self._elapsed_time_label.configure(text=self._app.i18n.t("progress_time_format", mins=mins, secs=secs))
            self.after(1000, self._update_timer)

    def _run_patching(self):
        try:
            context = self._app.context
            selected_games = Planner(context.games).plan(context.selected_components)
            self._total_components = self.patcher.count_components(selected_games)
            self.patcher.run(selected_games)
            self._patching_complete = True
            self._on_patching_complete_threadsafe()
        except Exception as e:
            self._patching_error = str(e)
            if self._stop_requested:
                logger.info("Patching stopped by user")
            else:
                logger.exception("Patching failed")
                self._post(self._on_collecting_logs)
                report = FailureReport(self._app.context, self._app.app_config, self.patcher.timeline,
                                       self.patcher.executor).write(e)
                self._on_patching_error_threadsafe(self._patching_error, report)

    def _on_stage_threadsafe(self, stage: str):
        self._post(self._on_stage, stage)

    def _on_stage(self, stage: str):
        key = "progress_backing_up" if stage == "backup" else "progress_preparing"
        self._show_status(self._app.i18n.t(key))

    def _show_status(self, text: str):
        self._game_row.pack_forget()
        self._status_label.configure(text=text)

    def _show_game(self, component: Component):
        self._icon = self._load_icon(component.steam_app_id)
        self._icon_label.configure(image=self._icon or "")
        if self._icon:
            self._icon_label.pack(side="left", padx=(0, 12))
        else:
            self._icon_label.pack_forget()
        self._name_label.configure(text=component.name)
        self._game_row.pack(after=self._status_label, pady=(0, 5))

    def _load_icon(self, app_id: int) -> tkinter.Image | None:
        try:
            path = SteamIcons.find(app_id)
            if path:
                return tkinter.Image("nsimage", master=self, cnf={"source": str(path), "as": "file",
                                                                  "width": ICON_SIZE, "height": ICON_SIZE})
        except (OSError, tkinter.TclError) as e:
            logger.warning(f"Couldn't load the Steam icon for app {app_id}: {e}")
        return None

    def _on_component_start_threadsafe(self, component: Component):
        self._post(self._on_component_start, component)

    def _on_component_start(self, component: Component):
        if self._total_components > 0:
            self._progress_bar.set(self._current_component / self._total_components)
        self._current_component += 1
        self._show_status(self._app.i18n.t("progress_patching_count", current=self._current_component,
                                           total=self._total_components))
        self._show_game(component)

    def _on_step_start_threadsafe(self, current: int, total: int, tags: list[str]):
        self._post(self._on_step_start, current, total, tags)

    def _on_step_start(self, current: int, total: int, tags: list[str]):
        self._step_label.configure(text=self._app.i18n.t("progress_step_format", current=current, total=total))
        if total > 0:
            self._step_progress_bar.set(current / total)
        self._show_tag_cards(tags)

    def _show_tag_cards(self, tags: list[str]):
        for card in self._tag_cards.values():
            card.pack_forget()
        for tag, card in self._tag_cards.items():
            if tag in tags:
                card.pack(fill="x", padx=20, pady=5)

    def _on_patching_complete_threadsafe(self):
        self._post(self._on_patching_complete)

    def _on_patching_complete(self):
        if self._patching_error:
            return
        self._progress_bar.set(1.0)
        self._step_progress_bar.set(1.0)
        self._show_status(self._app.i18n.t("progress_complete"))
        self._step_label.configure(text=self._app.i18n.t("progress_done"))
        self._show_tag_cards([])
        self._app.router.show_page(PageRoute.SUCCESS)

    def _on_collecting_logs(self):
        self._show_status(self._app.i18n.t("progress_collecting_logs"))

    def _on_patching_error_threadsafe(self, error: str, report: Path | None):
        self._post(self._on_patching_error_sync, error, report)

    def _on_patching_error_sync(self, error: str, report: Path | None):
        self._app.context.patching_error = error
        self._app.context.failure_report = report
        self._app.router.show_page(PageRoute.FAILURE)

    def stop_patching(self):
        self._stop_requested = True
        self._show_status(self._app.i18n.t("progress_stopping"))
        if self.patcher:
            self.patcher.stop()

    def is_patching(self) -> bool:
        return self._patching_thread is not None and self._patching_thread.is_alive()

    def get_title(self) -> str:
        return self._app.i18n.t("progress_title")

    def show_back_button(self) -> bool:
        return False

    def show_next_button(self) -> bool:
        return False
