import customtkinter as ctk
import pytest

from patcher.ui.pages import FailurePage
from tests.helpers import find, texts


@pytest.mark.parametrize(("error", "shown"), [("git clone failed", "git clone failed"), ("", "failure_unknown")],
                         ids=["known-error", "unknown-error"])
def test_failure_page_shows_what_went_wrong(make_page, app, error, shown):
    app.context.patching_error = error
    page = make_page(FailurePage)

    page.on_enter()

    assert shown in texts(page)


def test_failure_page_offers_the_saved_log_file_in_finder(make_page, app, mocker, tmp_path):
    reveal = mocker.patch("patcher.ui.pages.failure_page.subprocess.run")
    app.context.failure_report = tmp_path / "HLPatcher-failure-2026-10-06_14-03-11.zip"
    page = make_page(FailurePage)

    page.on_enter()
    report_button = find(page, ctk.CTkButton, "failure_report_btn")
    report_button.invoke()

    shown = [widget.cget("text") for widget in report_button.master.pack_slaves() if isinstance(widget, ctk.CTkButton)]
    assert shown == ["failure_report_btn", "failure_issue_btn"]
    assert "failure_help_report" in texts(page)
    reveal.assert_called_once_with(["open", "-R", str(app.context.failure_report)])


def test_failure_page_asks_for_the_terminal_output_when_no_log_file_was_saved(make_page, app, tmp_path):
    app.context.failure_report = tmp_path / "HLPatcher-failure-2026-10-06_14-03-11.zip"
    page = make_page(FailurePage)
    page.on_enter()

    app.context.failure_report = None
    page.on_enter()

    assert "failure_help" in texts(page)
    assert "failure_help_report" not in texts(page)
    assert find(page, ctk.CTkButton, "failure_report_btn").winfo_manager() == ""
