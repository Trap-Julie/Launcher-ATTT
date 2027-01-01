"""Common Windows/Tk shell."""
from .i18n import t_, diagnostic
import ctypes
import os
import tkinter as tk
from tkinter import ttk, messagebox
import traceback
from .workspace import LOGS, PACKAGES, PROJECTS, LOCAL, save

BG, PANEL, CARD = "#0e151d", "#15212c", "#223342"
TEXT, DIM, GOLD, GREEN, RED = "#edf3f7", "#a9bdcc", "#ffc66d", "#63efc4", "#ff947d"


def root(title, width, height):
    if os.name == "nt":
        ctypes.windll.user32.SetProcessDPIAware()
    w = tk.Tk()
    w.title(title)
    for d in (LOGS, PACKAGES, PROJECTS, LOCAL):
        d.mkdir(exist_ok=True)
    width, height = min(width, w.winfo_screenwidth()-40), min(height, w.winfo_screenheight()-90)
    w.geometry(f"{width}x{height}+{(w.winfo_screenwidth()-width)//2}+{max(0,(w.winfo_screenheight()-height)//2-25)}")
    w.minsize(min(1100, width), min(710, height))
    w.configure(bg=BG)
    w.option_add("*Font", "{Segoe UI} 10")
    w.option_add("*TCombobox*Listbox.background", CARD)
    w.option_add("*TCombobox*Listbox.foreground", TEXT)
    st = ttk.Style(w)
    st.theme_use("clam")
    st.configure(".", background=PANEL, foreground=TEXT, fieldbackground=CARD,
                 bordercolor=CARD, lightcolor=CARD, darkcolor=CARD, arrowcolor=DIM)
    st.configure("Treeview", background=PANEL, fieldbackground=PANEL, rowheight=31, borderwidth=0)
    st.configure("Treeview.Heading", background=CARD, foreground=DIM, padding=6)
    st.map("Treeview", background=[("selected", "#235769")], foreground=[("selected", "white")])
    st.map("Treeview.Heading", background=[("active", CARD)])
    st.map("TCombobox", fieldbackground=[("readonly", CARD)], foreground=[("readonly", TEXT)],
           selectbackground=[("readonly", CARD)], selectforeground=[("readonly", TEXT)])
    st.configure("TCombobox", padding=4)
    st.configure("Vertical.TScrollbar", troughcolor=PANEL, background=CARD, arrowsize=11)
    def exception(t, v, tb):
        save(LOGS/"interface.log", "".join(traceback.format_exception(t, v, tb)).encode(), LOGS)
        messagebox.showerror(t_("Opération interrompue"), diagnostic(v) or t.__name__, parent=w)
    w.report_callback_exception = exception
    return w


def panel(parent, bg=PANEL, **kw):
    return tk.Frame(parent, bg=bg, **kw)


def label(parent, text="", color=TEXT, size=10, bold=False, **kw):
    return tk.Label(parent, text=text, bg=parent["bg"], fg=color, anchor="w",
                    font=("Segoe UI", size, "bold" if bold else "normal"), **kw)


def btn(parent, text, cmd, accent=False, **kw):
    return tk.Button(parent, text=text, command=cmd, relief="flat", borderwidth=0,
                     cursor="hand2", bg=GREEN if accent else CARD, fg=BG if accent else TEXT,
                     activebackground="#83cfcb" if accent else "#365469",
                     activeforeground=BG if accent else TEXT, disabledforeground="#718390",
                     padx=10, pady=6, font=("Segoe UI", 10, "bold" if accent else "normal"), **kw)


def entry(parent, var, width=20):
    return tk.Entry(parent, textvariable=var, width=width, bg=CARD, fg=TEXT,
                    insertbackground=TEXT, relief="flat", highlightthickness=1,
                    highlightbackground=CARD, highlightcolor=GREEN)


def checkbox(parent, text, var, cmd):
    return tk.Checkbutton(parent, text=text, variable=var, command=cmd, fg=TEXT, selectcolor=CARD,
                          bg=parent["bg"], activeforeground=GREEN, activebackground=parent["bg"],
                          borderwidth=0, highlightthickness=0, cursor="hand2")


def tree(parent, fields):
    host = panel(parent)
    host.pack(fill="both", expand=True)
    tr = ttk.Treeview(host, columns=[k for k,_,_ in fields], show="headings", selectmode="browse")
    for k,title,width in fields:
        tr.heading(k, text=title, anchor="w")
        tr.column(k, width=width, minwidth=30, anchor="w")
    scroll = ttk.Scrollbar(host, command=tr.yview)
    tr.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    tr.pack(fill="both", expand=True)
    return tr


def preferences(w):
    from . import i18n
    win = tk.Toplevel(w,bg=PANEL)
    win.title("Paramètres / Settings")
    win.transient(w)
    win.resizable(False,False)
    label(win,"Langue / Language",GREEN,13,True).pack(anchor="w",padx=20,pady=12)
    choice = tk.StringVar(win,value=i18n.read_language())
    for code,name in (("fr","Français"),("en","English")):
        tk.Radiobutton(win,text=name,variable=choice,value=code,bg=PANEL,fg=TEXT,
                       activebackground=PANEL,activeforeground=GREEN,selectcolor=CARD).pack(anchor="w",padx=20)
    label(win,"Redémarre les deux logiciels pour appliquer ce choix.\n"
              "Restart both applications to apply this setting.\n\n"
              "Le jeu utilise ses propres paramètres de langue.\n"
              "The game uses its own language settings.",DIM,justify="left").pack(padx=20,pady=12)
    def apply():
        i18n.set_language(choice.get())
        win.destroy()
    btn(win,t_("Enregistrer"),apply,True).pack(pady=(0,14))
    win.grab_set()
    return win


def details(w, title, content):
    top = tk.Toplevel(w, bg=PANEL)
    top.title(title)
    top.geometry("850x600")
    area = tk.Text(top, bg=PANEL, fg=TEXT, font=("Consolas", 10), wrap="word", padx=16, pady=15)
    scroll = ttk.Scrollbar(top, command=area.yview)
    area.config(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    area.pack(fill="both", expand=True)
    area.insert("1.0", content)
    area.config(state="disabled")
