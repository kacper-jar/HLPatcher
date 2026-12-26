import hashlib
import time
import tkinter

import customtkinter as ctk

AVAILABLE_SPACE = ["summary_available", "summary_available_est gb=28.1",
                   "summary_clearable", "summary_available_est gb=2.9"]


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def eventually(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.01)
    return condition()


def closed(window):
    try:
        window.winfo_exists()
    except tkinter.TclError:
        return True
    return False


def run_until(window, condition, timeout=5.0):
    deadline = time.monotonic() + timeout

    def check():
        try:
            done = condition() or time.monotonic() > deadline
        except Exception:
            window.quit()
            raise
        if done:
            window.quit()
        else:
            window.after(10, check)

    if not closed(window):
        window.after(10, check)
        window.mainloop()
    return condition()


def widgets(parent, kind):
    found = []
    for child in parent.winfo_children():
        if isinstance(child, kind):
            found.append(child)
        found += widgets(child, kind)
    return found


def texts(parent):
    return [text for label in widgets(parent, ctk.CTkLabel) if (text := label.cget("text"))]


def find(parent, kind, text):
    return next(widget for widget in widgets(parent, kind) if widget.cget("text") == text)
