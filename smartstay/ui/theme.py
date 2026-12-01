"""Shared colours and readable ttk styles."""

from tkinter import ttk

NAVY = "#142b35"
TEAL = "#087f78"
BACKGROUND = "#f3f6f7"
TEXT = "#1c343e"
MUTED = "#5f727b"


def configure_styles(root) -> None:
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=("Segoe UI", 10), foreground=TEXT)
    style.configure("Page.TFrame", background=BACKGROUND)
    style.configure("Card.TFrame", background="white")
    style.configure("TLabel", background="white")
    style.configure("Title.TLabel", font=("Segoe UI Semibold", 23), background=BACKGROUND)
    style.configure("Subtitle.TLabel", foreground=MUTED, background=BACKGROUND)
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("CardTitle.TLabel", font=("Segoe UI Semibold", 13))
    style.configure("Metric.TLabel", font=("Segoe UI Semibold", 26))
    style.configure("Status.TLabel", foreground=MUTED, background="#e8eef0", font=("Segoe UI", 9))
    style.configure("TButton", padding=(12, 9), background="white", borderwidth=1)
    style.map("TButton", background=[("active", "#e7f2f0")])
    style.configure("Primary.TButton", background=TEAL, foreground="white", borderwidth=0)
    style.map("Primary.TButton", background=[("active", "#066960")])
    style.configure("Danger.TButton", foreground="#a83232")
    style.configure("TEntry", padding=7, fieldbackground="white")
    style.configure("TCombobox", padding=7, fieldbackground="white")
    style.configure("TCheckbutton", background="white")
    style.configure("Treeview", rowheight=36, borderwidth=0, background="white", fieldbackground="white")
    style.configure("Treeview.Heading", font=("Segoe UI Semibold", 10), padding=(8, 11), background="#eaf0f2")
    style.map("Treeview", background=[("selected", "#d7eeea")], foreground=[("selected", TEXT)])
