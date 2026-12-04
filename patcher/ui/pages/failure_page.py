import subprocess
import webbrowser
import customtkinter as ctk
from patcher.core import PATCHING_ISSUE_URL
from patcher.ui.base_page import BasePage
from patcher.ui.widgets import ERROR, Card, Note


class FailurePage(BasePage):
    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, app, **kwargs)

        t = self._app.i18n.t

        details = Card(self)
        details.add_title(t("failure_details"))
        self._error_label = details.add_text("", color=ERROR)

        self._help = Card(self)
        self._help_label = self._help.add_text(t("failure_help"))
        self._report_button = ctk.CTkButton(self._help.body, text=t("failure_report_btn"), command=self._show_report)
        self._issue_button = self._help.add_button(t("failure_issue_btn"), self._open_github_issue)
        self._help.add(Note(self._help.body, t("failure_note")))

    def _open_github_issue(self):
        webbrowser.open(PATCHING_ISSUE_URL)

    def _show_report(self):
        subprocess.run(["open", "-R", str(self._app.failure_report)])

    def on_enter(self):
        error_message = self._app.patching_error or self._app.i18n.t("failure_unknown")
        self._error_label.configure(text=error_message)
        if self._app.failure_report:
            self._help_label.configure(text=self._app.i18n.t("failure_help_report"))
            self._help.add(self._report_button, gap=10, before=self._issue_button)
        else:
            self._help_label.configure(text=self._app.i18n.t("failure_help"))
            self._report_button.pack_forget()

    def get_title(self) -> str:
        return self._app.i18n.t("failure_title")

    def show_back_button(self) -> bool:
        return False

    def show_next_button(self) -> bool:
        return False
