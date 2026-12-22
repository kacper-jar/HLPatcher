import hashlib
from pathlib import Path
from stat import S_ISREG
import customtkinter as ctk
from patcher.core import Component, Planner
from patcher.ui.base_page import BasePage
from patcher.ui.guide_window import BaseGuideWindow
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import DONE_BUTTON, ERROR, SECONDARY_BUTTON, SUCCESS, Card, FooterStatus


class DowngradePage(BasePage):
    step = 4

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        self._check_job = None
        self._cards: list[tuple[Path, list[Component], ctk.CTkButton]] = []
        self._file_hashes = {}
        self._guides = {}

    def on_enter(self):
        for widget in self.winfo_children():
            widget.destroy()

        self._cards.clear()
        self._file_hashes.clear()
        self._guides.clear()

        context = self._app.context

        components_to_downgrade = Planner(context.games).find_components_to_downgrade(context.selected_components)

        groups: dict[tuple[Path, str], list[Component]] = {}
        for game, component in components_to_downgrade:
            group_key = component.downgrade_group or component.subfolder
            groups.setdefault((game.path, group_key), []).append(component)

        for (game_path, group_key), components in groups.items():
            title = components[0].name
            if len(components) > 1:
                title += self._app.i18n.t("downgrade_group_others", count=len(components) - 1)

            card = Card(self)
            card.add_title(title)
            button = card.add_button(self._app.i18n.t("downgrade_guide_btn"),
                                     lambda key=group_key: self._open_downgrade_guide(key))
            self._cards.append((game_path, components, button))

        self._app.footer.set_next_enabled(False)

        self._check_job = self.after(100, self._check_downgrades)

    def on_leave(self):
        if self._check_job:
            self.after_cancel(self._check_job)
            self._check_job = None
        self._file_hashes.clear()

    def _open_downgrade_guide(self, group_key):
        guide = self._guides.get(group_key)
        if guide and guide.winfo_exists():
            guide.lift()
            guide.focus()
            return

        config = self._app.guide_registry.get_guide(group_key)
        if config:
            guide = BaseGuideWindow(self, self._app, title=self._app.i18n.t(config.title))
            self._guides[group_key] = guide
            for step in config.steps:
                guide.add_step(
                    title_key=step.step_title,
                    desc_key=step.step_description,
                    command=step.step_command,
                    button_url=step.step_button_url,
                    button_text_key=step.step_button_text
                )

    def _matches_requirement(self, file_path, expected_hash):
        try:
            info = file_path.stat()
            if S_ISREG(info.st_mode):
                if expected_hash == "":
                    return True

                signature = (info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_dev, info.st_ino)
                cached_signature, digest = self._file_hashes.get(file_path, (None, None))
                if signature != cached_signature:
                    with file_path.open("rb") as file:
                        digest = hashlib.file_digest(file, "sha256").hexdigest()
                    self._file_hashes[file_path] = (signature, digest)
                return digest == expected_hash
        except OSError:
            pass

        self._file_hashes.pop(file_path, None)
        return False

    def _is_downgraded(self, game_path: Path, component: Component) -> bool:
        return all(self._matches_requirement(game_path / filename, expected_hash)
                   for filename, expected_hash in component.downgrade_requires.items())

    def _check_downgrades(self):
        remaining_count = 0

        for game_path, components, button in self._cards:
            remaining = sum(not self._is_downgraded(game_path, component) for component in components)
            remaining_count += remaining
            if remaining:
                button.configure(text=self._app.i18n.t("downgrade_guide_btn"), state="normal", **SECONDARY_BUTTON)
            else:
                button.configure(text=self._app.i18n.t("downgraded_success_btn"), state="disabled", **DONE_BUTTON)

        if remaining_count > 0:
            self._status_label.configure(
                text=self._app.i18n.t("downgrade_status_remaining", count=remaining_count),
                text_color=ERROR
            )
        else:
            self._status_label.configure(
                text=self._app.i18n.t("downgrade_status_all"),
                text_color=SUCCESS
            )

        self._app.footer.set_next_enabled(remaining_count == 0)

        self._check_job = self.after(1000, self._check_downgrades)

    def get_title(self) -> str:
        return self._app.i18n.t("downgrade_title")

    def get_next_page_key(self) -> PageRoute:
        return PageRoute.PROGRESS

    def get_back_page_key(self) -> PageRoute:
        return PageRoute.LIMITATIONS

    def get_next_button_text(self) -> str:
        return self._app.i18n.t("btn_patch")

    def get_custom_footer_widget(self, parent: ctk.CTkFrame) -> ctk.CTkFrame | None:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        self._status_label = FooterStatus(frame)
        self._status_label.pack(expand=True, fill="both")
        return frame
