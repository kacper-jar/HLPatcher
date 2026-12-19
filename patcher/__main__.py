import os
import threading
import tkinter
from tkinter import messagebox
import certifi
import patcher
from patcher.app import App
from patcher.core import AppConfig, CommandExecutor, SessionLog, I18n, InstanceLock, PatchContext
from pathlib import Path

os.environ["SSL_CERT_FILE"] = certifi.where()

patcher.__version__ = os.environ.get("HLPATCHER_VERSION", "indev")

debug_mode = os.environ.get("HLPATCHER_DEBUG") == "1"
python_bin = os.environ.get("HLPATCHER_PYTHON_BIN")
config = AppConfig(debug=debug_mode, python_bin=Path(python_bin) if python_bin else None)

instance_lock = InstanceLock(PatchContext().working_dir.with_suffix(".lock"))
if not instance_lock.acquire():
    data_dir = Path(__file__).resolve().parent.parent / "data"
    i18n = I18n(data_dir / "locales")
    root = tkinter.Tk()
    root.withdraw()
    root.iconphoto(True, tkinter.PhotoImage(file=data_dir / "icon.png"))
    messagebox.showinfo("HLPatcher", i18n.t("already_running_title"), detail=i18n.t("already_running_desc"))
    raise SystemExit

SessionLog.start(config.debug)
threading.Thread(target=SessionLog.compress_old, daemon=True).start()

CommandExecutor.end_running_commands_on_exit()

app = App(config)
app.mainloop()
