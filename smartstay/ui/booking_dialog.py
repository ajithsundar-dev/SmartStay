"""Search available rooms, preview prices and confirm or modify a booking."""

from datetime import timedelta
import tkinter as tk
from tkinter import ttk

from smartstay.models.hotel import currency, guest_count, parse_date
from smartstay.models.room import ROOM_CLASSES
from smartstay.storage.json_store import K2703191_StorageError


class K2703191_BookingDialog(tk.Toplevel):
    def __init__(self, parent, service, saved, existing=None, customer_mode=False, initial=None) -> None:
        super().__init__(parent)
        self.service, self.saved, self.existing = service, saved, existing
        self.customer_mode = customer_mode
        initial = initial or {}
        self.title("Modify reservation" if existing else "New reservation")
        self.geometry("1040x680")
        self.minsize(980, 650)
        self.transient(parent)
        self.configure(background="white")
        self.guests = {f"{guest.guest_id} | {guest.full_name}": guest.guest_id for guest in service.guests()}
        guest_label = next((label for label, identifier in self.guests.items()
                            if existing and identifier == existing.guest_id), next(iter(self.guests), ""))
        start = existing.check_in if existing else service.now().date() + timedelta(days=2)
        end = existing.check_out if existing else start + timedelta(days=1)
        self.variables = {
            "guest": tk.StringVar(value=guest_label), "type": tk.StringVar(value=initial.get("type", "All types")),
            "check_in": tk.StringVar(value=initial.get("check_in", start.isoformat())),
            "check_out": tk.StringVar(value=initial.get("check_out", end.isoformat())),
            "guests": tk.StringVar(value=initial.get("guests", str(existing.guests if existing else 1))),
        }
        self.advance = tk.BooleanVar(value=bool(existing))
        self.error = tk.StringVar()
        self.quote_text = tk.StringVar(value="Select an available room to see its price.")
        self.result = tk.StringVar()
        self._build()
        for key in ("type", "check_in", "check_out", "guests"):
            self.variables[key].trace_add("write", self._invalidate)
        self.variables["guest"].trace_add("write", lambda *_args: self._preview())
        self.bind("<Escape>", lambda _event: self.destroy())
        self.grab_set()
        self.search()
        if existing and self.tree.exists(existing.room_id):
            self.tree.selection_set(existing.room_id)
            self._preview()
        elif initial.get("room_id") and self.tree.exists(initial["room_id"]):
            self.tree.selection_set(initial["room_id"])
            self._preview()

    def _build(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        heading = ttk.Frame(self, style="Card.TFrame", padding=(24, 20))
        heading.grid(row=0, column=0, sticky="ew")
        ttk.Label(heading, text=self.title(), font=("Segoe UI Semibold", 21)).pack(anchor="w")
        ttk.Label(heading, text="Choose dates, find a room and review the complete price before confirming.",
                  style="Muted.TLabel").pack(anchor="w", pady=(6, 0))
        body = ttk.Frame(self, style="Card.TFrame", padding=(24, 0, 24, 12))
        body.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        left = ttk.Frame(body, style="Card.TFrame")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 22))
        left.columnconfigure(0, weight=1)
        left.columnconfigure(1, weight=1)
        if self.customer_mode:
            ttk.Label(left, text="Your booking", style="Muted.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
            ttk.Label(left, text=self.service.profile().full_name, style="CardTitle.TLabel").grid(
                row=1, column=0, columnspan=2, sticky="w", pady=(5, 15))
        else:
            ttk.Label(left, text="Registered guest", style="Muted.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
            ttk.Combobox(left, textvariable=self.variables["guest"], values=list(self.guests), state="readonly").grid(
                row=1, column=0, columnspan=2, sticky="ew", pady=(5, 15))
        for i, (key, label) in enumerate((("check_in", "Check-in (YYYY-MM-DD)"), ("check_out", "Check-out (YYYY-MM-DD)"))):
            ttk.Label(left, text=label, style="Muted.TLabel").grid(row=2, column=i, sticky="w")
            ttk.Entry(left, textvariable=self.variables[key]).grid(row=3, column=i, sticky="ew", padx=(0, 10) if i == 0 else 0, pady=(5, 14))
        ttk.Label(left, text="Room type", style="Muted.TLabel").grid(row=4, column=0, sticky="w")
        ttk.Label(left, text="Number of guests", style="Muted.TLabel").grid(row=4, column=1, sticky="w")
        ttk.Combobox(left, textvariable=self.variables["type"], values=["All types", *ROOM_CLASSES], state="readonly").grid(row=5, column=0, sticky="ew", padx=(0, 10), pady=(5, 12))
        ttk.Entry(left, textvariable=self.variables["guests"]).grid(row=5, column=1, sticky="ew", pady=(5, 12))
        ttk.Button(left, text="Search available rooms", style="Primary.TButton", command=self.search).grid(row=6, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ttk.Label(left, textvariable=self.result, style="Muted.TLabel").grid(row=7, column=0, columnspan=2, sticky="w", pady=(0, 8))
        table = ttk.Frame(left, style="Card.TFrame")
        table.grid(row=8, column=0, columnspan=2, sticky="nsew")
        left.rowconfigure(8, weight=1)
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(table, columns=("room", "type", "bed", "rate"), show="headings", height=5, selectmode="browse")
        for key, label, width in (("room", "Room", 75), ("type", "Type", 130), ("bed", "Bed", 80), ("rate", "Daily rate", 130)):
            self.tree.heading(key, text=label, anchor="w")
            self.tree.column(key, width=width, minwidth=60, anchor="w")
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<<TreeviewSelect>>", lambda _event: self._preview())
        quote = ttk.Frame(body, style="Card.TFrame", width=285)
        quote.grid(row=0, column=1, sticky="ns")
        ttk.Label(quote, text="Price breakdown", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 16))
        ttk.Label(quote, textvariable=self.quote_text, justify="left", wraplength=275,
                  font=("Segoe UI", 11)).pack(anchor="w", fill="x")
        ttk.Label(quote, text="Check-in time is 14:00, Sri Lanka time.\nA 12% room discount applies from 5 nights.",
                  style="Muted.TLabel", wraplength=275).pack(side="bottom", anchor="w", pady=14)
        footer = ttk.Frame(self, style="Card.TFrame", padding=(24, 8, 24, 20))
        footer.grid(row=2, column=0, sticky="ew")
        ttk.Label(footer, textvariable=self.error, foreground="#a83232", wraplength=940).pack(anchor="w", pady=(0, 8))
        if self.customer_mode and not self.existing:
            ttk.Label(footer, text="Prototype checkout: no real payment is taken.", style="Muted.TLabel").pack(anchor="w", pady=(0, 8))
        advance_label = "I confirm the LKR 10,000 booking advance" if self.customer_mode else "LKR 10,000 booking advance received"
        advance = ttk.Checkbutton(footer, text=advance_label, variable=self.advance)
        advance.pack(side="left")
        if self.existing:
            advance.state(["disabled"])
        ttk.Button(footer, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(footer, text="Save changes" if self.existing else "Confirm reservation", style="Primary.TButton",
                   command=self.save).pack(side="right", padx=10)

    def _inputs(self):
        if self.variables["guest"].get() not in self.guests:
            raise ValueError("Select a registered guest.")
        return (self.guests[self.variables["guest"].get()], parse_date(self.variables["check_in"].get()),
                parse_date(self.variables["check_out"].get()), guest_count(self.variables["guests"].get()))

    def _invalidate(self, *_args) -> None:
        self.tree.delete(*self.tree.get_children())
        self.result.set("Dates or guest count changed. Search again.")
        self.quote_text.set("Search available rooms to refresh the price.")
        self.error.set("")

    def search(self) -> None:
        try:
            _guest, start, end, _count = self._inputs()
            rooms = self.service.available_rooms(start, end, self.variables["type"].get(),
                                                 self.existing.booking_id if self.existing else None)
        except ValueError as error:
            self.error.set(str(error))
            return
        self.error.set("")
        self.tree.delete(*self.tree.get_children())
        for room in rooms:
            self.tree.insert("", "end", iid=room.room_id,
                             values=(room.room_id, room.package.name, room.bed_type.value, currency(room.package.daily_rate)))
        self.result.set(f"{len(rooms)} room(s) available" if rooms else "No available rooms match these dates.")
        self.quote_text.set("Select an available room to see its price.")
        if rooms:
            self.tree.selection_set(rooms[0].room_id)
            self._preview()

    def _preview(self) -> None:
        selected = self.tree.selection()
        if not selected:
            return
        try:
            guest_id, start, end, count = self._inputs()
            bill = self.service.quote(guest_id, selected[0], start, end, count, self.existing)
        except ValueError as error:
            self.error.set(str(error))
            return
        self.error.set("")
        booking = bill.reservation
        self.quote_text.set(
            f"{booking.room_type} | {booking.room_id}\n{booking.nights} night(s), {booking.guests} guest(s)\n"
            f"Included capacity: {booking.capacity}\n\n"
            f"Room charge: {currency(bill.base)}\n\nExtra guests: {currency(bill.extra)}\n\n"
            f"Discount: -{currency(bill.discount)}\n\nTax ({booking.tax_rate:.0%}): {currency(bill.tax)}\n\n"
            f"Total: {currency(bill.total)}\nAdvance: -{currency(booking.advance)}\n"
            f"Balance: {currency(bill.balance)}"
            + (f"\nRefundable: {currency(bill.refund)}" if bill.refund else "")
        )

    def save(self) -> None:
        try:
            guest_id, start, end, count = self._inputs()
            selected = self.tree.selection()
            if not selected:
                raise ValueError("Search and select an available room first.")
            booking = self.service.reserve(guest_id, selected[0], start, end, count,
                                           advance_received=self.advance.get(),
                                           booking_id=self.existing.booking_id if self.existing else None)
        except (ValueError, K2703191_StorageError) as error:
            self.error.set(str(error))
            return
        self.saved(booking)
        self.destroy()
