import sys
import traceback
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
try:
    if "planner" in sys.argv:
        from attt.planner_ui import run
    else:
        from attt.loader_ui import run
    run()
except Exception as exc:
    from tkinter import messagebox
    from attt.workspace import LOGS,save
    save(LOGS/"demarrage.log",traceback.format_exc().encode(),LOGS)
    messagebox.showerror("ATTT",f"{exc}\n{LOGS}")
