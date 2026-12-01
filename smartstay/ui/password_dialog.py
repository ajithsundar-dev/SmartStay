"""A masked password form used for account access and password changes."""

import tkinter as tk
from tkinter import ttk

from smartstay.storage.json_store import K2703191_StorageError


class K2703191_PasswordDialog(tk.Toplevel):
    def __init__(self, parent, title, description, saved, current_required=False):
        super().__init__(parent)
        self.saved = saved
        self.current_required = current_required
        self.title(title)
        self.geometry("540x430" if current_required else "540x360")
        self.resizable(False, False)
        self.transient(parent)
        frame = ttk.Frame(self, style="Card.TFrame", padding=24)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=title, font=("Segoe UI Semibold", 19)).pack(anchor="w")
        ttk.Label(frame, text=description, style="Muted.TLabel", wraplength=485).pack(anchor="w", pady=(8, 14))
        self.variables = {}
        fields = [("current", "Current password")] if current_required else []
        fields += [("password", "New password (8-128 characters)"), ("confirmation", "Confirm new password")]
        for key, label in fields:
            value = tk.StringVar()
            self.variables[key] = value
            ttk.Label(frame, text=label, style="Muted.TLabel").pack(anchor="w", pady=(0, 4))
            ttk.Entry(frame, textvariable=value, show="*").pack(fill="x", pady=(0, 10))
        self.error = tk.StringVar()
        ttk.Label(frame, textvariable=self.error, foreground="#a83232", wraplength=485).pack(anchor="w", pady=(0, 10))
        ttk.Button(frame, text="Save password", style="Primary.TButton", command=self.save).pack(anchor="e")
        self.bind("<Escape>", lambda _event: self.destroy())
        self.grab_set()

    def save(self):
        try:
            self.saved(**{key: variable.get() for key, variable in self.variables.items()})
        except (ValueError, K2703191_StorageError) as error:
            self.error.set(str(error))
            return
        self.destroy()
