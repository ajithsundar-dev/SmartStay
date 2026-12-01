"""Customer-facing room search, personal reservations and profile screens."""

from datetime import timedelta
import tkinter as tk
from tkinter import messagebox, ttk

from smartstay.models.hotel import K2703191_BookingStatus, currency, guest_count, parse_date
from smartstay.models.room import ROOM_CLASSES
from smartstay.storage.json_store import K2703191_StorageError
from smartstay.ui.booking_dialog import K2703191_BookingDialog
from smartstay.ui.invoice_window import K2703191_InvoiceWindow
from smartstay.ui.password_dialog import K2703191_PasswordDialog
from smartstay.ui.theme import BACKGROUND, NAVY, TEAL


class K2703191_CustomerPortal:
    def __init__(self, root, service, accounts, session, sign_out):
        self.root, self.service, self.accounts, self.session = root, service, accounts, session
        self.screen = "browse"
        self.status = tk.StringVar(value="Welcome. Find a room for your next stay.")
        self.error = tk.StringVar()
        start = service.now().date() + timedelta(days=2)
        self.search = {"check_in": tk.StringVar(value=start.isoformat()),
                       "check_out": tk.StringVar(value=(start + timedelta(days=1)).isoformat()),
                       "type": tk.StringVar(value="All types"), "guests": tk.StringVar(value="1")}
        self.booking_query = tk.StringVar()
        self.booking_check_in = tk.StringVar()
        root.rowconfigure(0, weight=1)
        root.columnconfigure(1, weight=1)
        sidebar = tk.Frame(root, background=NAVY, width=205)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)
        tk.Label(sidebar, text="S", background=TEAL, foreground="white", font=("Segoe UI Semibold", 25), width=2).pack(anchor="w", padx=24, pady=(26, 14))
        tk.Label(sidebar, text="SmartStay", background=NAVY, foreground="white", font=("Segoe UI Semibold", 20)).pack(anchor="w", padx=24)
        tk.Label(sidebar, text="CUSTOMER PORTAL", background=NAVY, foreground="#a9c1ca", font=("Segoe UI", 9)).pack(anchor="w", padx=25, pady=(6, 28))
        self.nav = {}
        for key, label, command in (("browse", "Find a room", self.show_browse), ("bookings", "My reservations", self.show_bookings),
                                     ("profile", "My profile", self.show_profile)):
            button = tk.Button(sidebar, text=label, command=command, anchor="w", relief="flat", borderwidth=0,
                               background=NAVY, foreground="white", activebackground="#244450", activeforeground="white",
                               font=("Segoe UI", 11), padx=18, pady=14)
            button.pack(fill="x", padx=12, pady=3)
            self.nav[key] = button
        ttk.Button(sidebar, text="Sign out", command=sign_out).pack(side="bottom", fill="x", padx=24, pady=24)
        self.content = ttk.Frame(root, style="Page.TFrame", padding=28)
        self.content.grid(row=0, column=1, sticky="nsew")
        ttk.Label(root, textvariable=self.status, style="Status.TLabel", padding=12).grid(row=1, column=0, columnspan=2, sticky="ew")
        for variable in self.search.values():
            variable.trace_add("write", self._invalidate_search)
        self.booking_query.trace_add("write", lambda *_args: self.refresh_bookings())
        self.show_browse()

    def _page(self, key, title, subtitle):
        self.screen = key
        for child in self.content.winfo_children():
            child.destroy()
        for name, button in self.nav.items():
            button.configure(background="#244450" if name == key else NAVY)
        self.error.set("")
        ttk.Label(self.content, text=title, style="Title.TLabel").pack(anchor="w")
        ttk.Label(self.content, text=subtitle, style="Subtitle.TLabel", wraplength=850).pack(anchor="w", pady=(7, 20))
        card = ttk.Frame(self.content, style="Card.TFrame", padding=20)
        card.pack(fill="both", expand=True)
        return card

    def _table(self, parent, columns):
        holder = ttk.Frame(parent, style="Card.TFrame")
        holder.pack(fill="both", expand=True)
        holder.columnconfigure(0, weight=1)
        holder.rowconfigure(0, weight=1)
        tree = ttk.Treeview(holder, columns=[key for key, label, width in columns], show="headings", height=5, selectmode="browse")
        for key, label, width in columns:
            tree.heading(key, text=label, anchor="w")
            tree.column(key, width=width, minwidth=65, anchor="w")
        tree.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(holder, orient="vertical", command=tree.yview)
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(holder, orient="horizontal", command=tree.xview)
        horizontal.grid(row=1, column=0, sticky="ew")
        tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        return tree

    def show_browse(self):
        guest = self.service.profile()
        card = self._page("browse", f"Welcome, {guest.full_name.split()[0]}", "Find an available room and see the full price for your stay.")
        form = ttk.Frame(card, style="Card.TFrame")
        form.pack(fill="x", pady=(0, 14))
        for index, (key, label) in enumerate((("check_in", "Check-in (YYYY-MM-DD)"), ("check_out", "Check-out (YYYY-MM-DD)"),
                                               ("type", "Room type"), ("guests", "Guests"))):
            form.columnconfigure(index, weight=1)
            ttk.Label(form, text=label, style="Muted.TLabel").grid(row=0, column=index, sticky="w", padx=(0, 10))
            if key == "type":
                field = ttk.Combobox(form, textvariable=self.search[key], values=["All types", *ROOM_CLASSES], state="readonly", width=17)
            else:
                field = ttk.Entry(form, textvariable=self.search[key], width=19 if key != "guests" else 6)
            field.grid(row=1, column=index, sticky="ew", padx=(0, 10), pady=(6, 12))
        ttk.Button(form, text="Search available rooms", style="Primary.TButton", command=self.search_rooms).grid(row=2, column=0, columnspan=4, sticky="ew")
        ttk.Label(card, textvariable=self.error, foreground="#a83232", wraplength=850).pack(anchor="w", pady=(0, 8))
        self.room_count = tk.StringVar()
        ttk.Label(card, textvariable=self.room_count, style="Muted.TLabel").pack(anchor="w", pady=(0, 10))
        self.room_tree = self._table(card, (("room", "Room", 80), ("type", "Room type", 135), ("bed", "Bed", 85),
                                          ("rate", "Per night", 135), ("total", "Total stay incl. tax", 165), ("capacity", "Capacity", 80)))
        footer = ttk.Frame(card, style="Card.TFrame")
        footer.pack(side="bottom", fill="x", pady=(16, 0), before=self.room_tree.master)
        ttk.Label(footer, text="Select a room to review and confirm your booking.", style="Muted.TLabel", wraplength=400).pack(side="left")
        self.book_button = ttk.Button(footer, text="Book selected room", style="Primary.TButton", command=self.book_selected)
        self.book_button.pack(side="right")
        self.book_button.state(["disabled"])
        self.room_tree.bind("<<TreeviewSelect>>", lambda _event: self.book_button.state(["!disabled"] if self.room_tree.selection() else ["disabled"]))
        self.search_rooms()

    def _invalidate_search(self, *_args):
        if self.screen == "browse" and hasattr(self, "room_tree") and self.room_tree.winfo_exists():
            self.room_tree.delete(*self.room_tree.get_children())
            self.room_count.set("Search again to refresh availability and prices.")
            self.book_button.state(["disabled"])

    def search_rooms(self):
        try:
            start, end = parse_date(self.search["check_in"].get()), parse_date(self.search["check_out"].get())
            count = guest_count(self.search["guests"].get())
            rooms = self.service.available_rooms(start, end, self.search["type"].get())
            self.room_tree.delete(*self.room_tree.get_children())
            for room in rooms:
                bill = self.service.quote(self.service.guest_id, room.room_id, start, end, count)
                self.room_tree.insert("", "end", iid=room.room_id, values=(room.room_id, room.package.name, room.bed_type.value,
                                                                          currency(room.package.daily_rate), currency(bill.total), room.capacity))
            self.room_count.set(f"{len(rooms)} room(s) available for your stay" if rooms else "No rooms available. Try another room type or dates.")
            self.error.set("")
        except (ValueError, K2703191_StorageError) as error:
            self.error.set(str(error))

    def book_selected(self):
        selected = self.room_tree.selection()
        if not selected:
            return
        initial = {key: variable.get() for key, variable in self.search.items()}
        initial["room_id"] = selected[0]
        K2703191_BookingDialog(self.root, self.service, self._booking_saved, customer_mode=True, initial=initial)

    def _booking_saved(self, booking):
        self.status.set(f"Your reservation {booking.booking_id} is confirmed. View its invoice below.")
        self.show_bookings()

    def show_bookings(self):
        card = self._page("bookings", "My reservations", "View your stays, open an invoice, or change an eligible booking.")
        filters = ttk.Frame(card, style="Card.TFrame")
        filters.pack(fill="x", pady=(0, 12))
        filters.columnconfigure(0, weight=1)
        ttk.Label(filters, text="Booking ID or your name", style="Muted.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 6))
        ttk.Label(filters, text="Check-in date (YYYY-MM-DD, optional)", style="Muted.TLabel").grid(row=0, column=1, sticky="w", padx=12, pady=(0, 6))
        ttk.Entry(filters, textvariable=self.booking_query).grid(row=1, column=0, sticky="ew")
        date_entry = ttk.Entry(filters, textvariable=self.booking_check_in, width=18)
        date_entry.grid(row=1, column=1, padx=12)
        date_entry.bind("<Return>", lambda _event: self.refresh_bookings())
        ttk.Button(filters, text="Filter", command=self.refresh_bookings).grid(row=1, column=2)
        ttk.Button(filters, text="Clear", command=self.clear_booking_filters).grid(row=1, column=3, padx=(8, 0))
        ttk.Label(card, textvariable=self.error, foreground="#a83232", wraplength=850).pack(anchor="w", pady=(0, 6))
        self.booking_count = tk.StringVar()
        ttk.Label(card, textvariable=self.booking_count, style="Muted.TLabel").pack(anchor="w", pady=(0, 10))
        self.booking_tree = self._table(card, (("id", "Booking ID", 100), ("room", "Room type", 150),
                                             ("in", "Check-in", 110), ("out", "Check-out", 110),
                                             ("guests", "Guests", 70), ("status", "Status", 105)))
        footer = ttk.Frame(card, style="Card.TFrame")
        footer.pack(side="bottom", fill="x", pady=(16, 0), before=self.booking_tree.master)
        ttk.Button(footer, text="Find another room", command=self.show_browse).pack(side="left")
        ttk.Button(footer, text="Cancel booking", style="Danger.TButton", command=self.cancel_booking).pack(side="right")
        ttk.Button(footer, text="Modify booking", command=self.edit_booking).pack(side="right", padx=10)
        ttk.Button(footer, text="View invoice", style="Primary.TButton", command=self.view_invoice).pack(side="right")
        self.booking_tree.bind("<Double-1>", lambda _event: self.view_invoice())
        self.refresh_bookings()

    def refresh_bookings(self):
        if self.screen != "bookings":
            return
        self.booking_tree.delete(*self.booking_tree.get_children())
        try:
            arrival = parse_date(self.booking_check_in.get()) if self.booking_check_in.get().strip() else None
            records = self.service.bookings(self.booking_query.get(), check_in=arrival)
        except (ValueError, K2703191_StorageError) as error:
            self.error.set(str(error))
            self.booking_count.set("Check the filter values and try again.")
            return
        self.error.set("")
        for booking in records:
            self.booking_tree.insert("", "end", iid=booking.booking_id,
                                     values=(booking.booking_id, f"{booking.room_type} / {booking.room_id}", booking.check_in,
                                             booking.check_out, booking.guests, booking.status.value))
        self.booking_count.set(f"{len(records)} reservation(s) in your account")

    def clear_booking_filters(self):
        self.booking_check_in.set("")
        self.booking_query.set("")
        self.refresh_bookings()

    def _selected_booking(self):
        selected = self.booking_tree.selection()
        if not selected:
            messagebox.showinfo("Select your booking", "Select a reservation first.", parent=self.root)
            return None
        return self.service.get_booking(selected[0])

    def _attempt(self, action):
        try:
            return action()
        except (ValueError, K2703191_StorageError) as error:
            messagebox.showerror("Unable to continue", str(error), parent=self.root)

    def view_invoice(self):
        booking = self._selected_booking()
        if booking:
            self._attempt(lambda: K2703191_InvoiceWindow(self.root, self.service.invoice(booking.booking_id)))

    def edit_booking(self):
        booking = self._selected_booking()
        if booking:
            def edit():
                self.service.quote(booking.guest_id, booking.room_id, booking.check_in, booking.check_out, booking.guests, booking)
                K2703191_BookingDialog(self.root, self.service, self._booking_saved, booking, customer_mode=True)
            self._attempt(edit)

    def cancel_booking(self):
        booking = self._selected_booking()
        if booking and messagebox.askyesno("Cancel your booking", f"Cancel {booking.booking_id}?\nIf eligible, your LKR 10,000 advance will be refundable.", parent=self.root):
            def cancel():
                self.service.cancel(booking.booking_id)
                self.status.set(f"Booking {booking.booking_id} cancelled. Refundable advance: LKR 10,000.")
                self.show_bookings()
            self._attempt(cancel)

    def show_profile(self):
        guest = self.service.profile()
        card = self._page("profile", "My profile", "Keep your contact details up to date.")
        ttk.Label(card, text=f"NIC / Passport: {guest.document_id}", style="Muted.TLabel").pack(anchor="w", pady=(0, 20))
        self.profile_variables = {}
        for key, label in (("full_name", "Full name"), ("phone", "Contact number"), ("email", "Email address / sign-in email")):
            variable = tk.StringVar(value=getattr(guest, key))
            self.profile_variables[key] = variable
            ttk.Label(card, text=label, style="Muted.TLabel").pack(anchor="w", pady=(0, 5))
            ttk.Entry(card, textvariable=variable, width=55).pack(anchor="w", fill="x", pady=(0, 16))
        ttk.Label(card, textvariable=self.error, foreground="#a83232", wraplength=800).pack(anchor="w", pady=(0, 12))
        buttons = ttk.Frame(card, style="Card.TFrame")
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Save profile", style="Primary.TButton", command=self.save_profile).pack(side="left")
        ttk.Button(buttons, text="Change password", command=self.change_password).pack(side="left", padx=12)

    def save_profile(self):
        try:
            self.service.save_profile(**{key: variable.get() for key, variable in self.profile_variables.items()})
        except (ValueError, K2703191_StorageError) as error:
            self.error.set(str(error))
            return
        self.error.set("")
        self.status.set("Your profile has been saved. Use your current email address next time you sign in.")

    def change_password(self):
        def save(current, password, confirmation):
            self.accounts.change_customer_password(self.session, current, password, confirmation)
            self.status.set("Your password has been changed.")
        K2703191_PasswordDialog(self.root, "Change your password", "Enter your current password and choose a new one.", save, current_required=True)
