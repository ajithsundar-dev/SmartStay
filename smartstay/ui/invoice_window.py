"""View and export a complete reservation invoice."""

from html import escape
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


class K2703191_InvoiceWindow(tk.Toplevel):
    def __init__(self, parent, invoice) -> None:
        super().__init__(parent)
        self.invoice = invoice
        self.title(f"Invoice | {invoice.reservation.booking_id}")
        self.geometry("840x760")
        self.minsize(720, 580)
        self.transient(parent)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        bar = ttk.Frame(self, style="Card.TFrame", padding=16)
        bar.grid(row=0, column=0, sticky="ew")
        ttk.Label(bar, text="Reservation invoice", style="CardTitle.TLabel").pack(side="left")
        ttk.Button(bar, text="Export invoice", style="Primary.TButton", command=self.export).pack(side="right")
        text_frame = ttk.Frame(self)
        text_frame.grid(row=1, column=0, sticky="nsew")
        text_frame.rowconfigure(0, weight=1)
        text_frame.columnconfigure(0, weight=1)
        text = tk.Text(text_frame, font=("Consolas", 11), wrap="none", background="white",
                       foreground="#1c343e", relief="flat", padx=24, pady=20)
        text.insert("1.0", invoice.to_text())
        text.configure(state="disabled")
        text.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(text_frame, orient="vertical", command=text.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(text_frame, orient="horizontal", command=text.xview)
        horizontal.grid(row=1, column=0, sticky="ew")
        text.configure(yscrollcommand=scroll.set, xscrollcommand=horizontal.set)
        ttk.Label(self, text="Export as HTML to open in a browser and print or save as PDF.",
                  style="Status.TLabel", padding=12).grid(row=2, column=0, sticky="ew")

    def export(self) -> None:
        path = filedialog.asksaveasfilename(parent=self, title="Save invoice",
                                           initialfile=f"Invoice_{self.invoice.reservation.booking_id}.html",
                                           defaultextension=".html",
                                           filetypes=[("HTML invoice", "*.html"), ("Text invoice", "*.txt")])
        if not path:
            return
        target = Path(path)
        text = self.invoice.to_text()
        if target.suffix.lower() != ".txt":
            text = ("<!doctype html><html lang='en'><meta charset='utf-8'>"
                    "<title>SmartStay invoice</title><style>body{max-width:850px;margin:40px auto;"
                    "padding:24px;color:#142b35}pre{font:14px/1.7 Consolas,monospace;white-space:pre-wrap}"
                    "@media print{body{margin:0;padding:10mm}}</style><pre>"
                    + escape(text) + "</pre></html>")
        try:
            target.write_text(text, encoding="utf-8")
        except OSError as error:
            messagebox.showerror("Export failed", str(error), parent=self)
            return
        messagebox.showinfo("Invoice saved", f"Saved to:\n{target}", parent=self)
