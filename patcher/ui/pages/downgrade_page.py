import hashlib
from stat import S_ISREG
import customtkinter as ctk
from patcher.core import Planner
from patcher.ui.base_page import BasePage
from patcher.ui.guide_window import BaseGuideWindow
from patcher.ui.page_route import PageRoute
from patcher.ui.widgets import ERROR, SUCCESS, SUCCESS_BUTTON, Card


class DowngradePage(BasePage):
    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        self._check_job = None
        self._cards = {}
        self._file_hashes = {}
        self._guides = {}

    def on_enter(self):
        for widget in self.winfo_children():
            widget.destroy()

        self._cards.clear()
        self._file_hashes.clear()
        self._guides.clear()

        self._scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self._scroll_frame.pack(fill="both", expand=True)

        context = self._app.context

        components_to_downgrade = Planner(context.games).find_components_to_downgrade(context.selected_components)

        groups = {}
        for game, component in components_to_downgrade:
            group_key = component.downgrade_group if component.downgrade_group else component.subfolder
            key = (game.path, group_key)
            if key not in groups:
                groups[key] = {
                    'game': game,
                    'group_key': group_key,
                    'components': []
                }
            groups[key]['components'].append(component)

        for key, group in groups.items():
            game = group['game']
            group_key = group['group_key']
            components = group['components']

            card = Card(self._scroll_frame)

            if len(components) == 1:
                title_text = components[0].name
            else:
                others_count = len(components) - 1
                suffix = self._app.i18n.t("downgrade_group_others", count=others_count)
                title_text = f"{components[0].name}{suffix}"

            card.add_title(title_text)
            card_btn = card.add_button(self._app.i18n.t("downgrade_guide_btn"),
                                       lambda g_key=group_key: self._open_downgrade_guide(g_key))

            card_key = f"{game.name}_{group_key}"
            self._cards[card_key] = {
                'frame': card,
                'btn': card_btn,
                'game': game,
                'components': components,
                'orig_fg': card_btn.cget("fg_color"),
                'orig_hover': card_btn.cget("hover_color")
            }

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

    def _check_downgrades(self):
        all_match = True
        remaining_count = 0

        for card_key, card_info in self._cards.items():
            game = card_info['game']
            components = card_info['components']
            group_match = True

            for component in components:
                comp_match = all(self._matches_requirement(game.path / filename, expected_hash)
                                 for filename, expected_hash in component.downgrade_requires.items())
                if not comp_match:
                    group_match = False
                    remaining_count += 1

            if group_match:
                card_info['btn'].configure(
                    text=self._app.i18n.t("downgraded_success_btn"),
                    state="disabled",
                    **SUCCESS_BUTTON
                )
            else:
                all_match = False
                card_info['btn'].configure(
                    text=self._app.i18n.t("downgrade_guide_btn"),
                    fg_color=card_info['orig_fg'],
                    hover_color=card_info['orig_hover'],
                    state="normal"
                )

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

        self._app.footer.set_next_enabled(all_match)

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
        self._status_label = ctk.CTkLabel(
            frame,
            text="",
            font=ctk.CTkFont(weight="bold", size=11),
            justify="center",
            wraplength=130,
        )
        self._status_label.pack(expand=True, fill="both")
        return frame
