"""Register and edit customer contact details."""

import tkinter as tk
from tkinter import ttk

from smartstay.storage.json_store import K2703191_StorageError


class K2703191_GuestDialog(tk.Toplevel):
    def __init__(self, parent, service, saved, guest=None) -> None:
        super().__init__(parent)
        self.service, self.saved, self.guest = service, saved, guest
        self.title("Edit guest" if guest else "Register guest")
        self.transient(parent)
        self.resizable(False, False)
        self.geometry(f"500x490+{parent.winfo_rootx()+220}+{parent.winfo_rooty()+80}")
        self.variables = {}
        self.error = tk.StringVar()
        frame = ttk.Frame(self, style="Card.TFrame", padding=24)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        ttk.Label(frame, text=self.title(), font=("Segoe UI Semibold", 20)).grid(row=0, column=0, sticky="w", pady=(0, 20))
        for i, (key, label) in enumerate((("document_id", "NIC / Passport"), ("full_name", "Full name"),
                                         ("phone", "Contact number"), ("email", "Email address"))):
            value = tk.StringVar(value=getattr(guest, key) if guest else "")
            self.variables[key] = value
            ttk.Label(frame, text=label, style="Muted.TLabel").grid(row=i*2+1, column=0, sticky="w", pady=(0, 4))
            entry = ttk.Entry(frame, textvariable=value)
            entry.grid(row=i*2+2, column=0, sticky="ew", pady=(0, 12))
            if i == 0:
                entry.focus_set()
        ttk.Label(frame, textvariable=self.error, foreground="#a83232", wraplength=440).grid(row=9, column=0, sticky="w", pady=(0, 12))
        buttons = ttk.Frame(frame, style="Card.TFrame")
        buttons.grid(row=10, column=0, sticky="ew")
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(buttons, text="Save guest", style="Primary.TButton", command=self.save).pack(side="right", padx=10)
        self.bind("<Escape>", lambda _event: self.destroy())
        self.bind("<Return>", lambda _event: self.save())
        self.grab_set()

    def save(self) -> None:
        try:
            guest = self.service.save_guest(
                **{key: value.get() for key, value in self.variables.items()},
                guest_id=self.guest.guest_id if self.guest else None,
            )
        except (ValueError, K2703191_StorageError) as error:
            self.error.set(str(error))
            return
        self.saved(guest)
        self.destroy()
