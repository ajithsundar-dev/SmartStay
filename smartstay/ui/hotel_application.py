"""Complete hotel screens built on the room-management desktop shell."""

import tkinter as tk
from tkinter import messagebox, ttk

from smartstay.models.hotel import K2703191_BookingStatus, currency, parse_date
from smartstay.models.room import ROOM_CLASSES
from smartstay.storage.json_store import K2703191_StorageError
from smartstay.ui.application import K2703191_SmartStayApp
from smartstay.ui.booking_dialog import K2703191_BookingDialog
from smartstay.ui.guest_dialog import K2703191_GuestDialog
from smartstay.ui.invoice_window import K2703191_InvoiceWindow
from smartstay.ui.password_dialog import K2703191_PasswordDialog
from smartstay.ui.theme import configure_styles


class K2703191_RoomServiceAdapter:
    """Let the existing room screen use the transactional hotel service."""

    def __init__(self, hotel):
        self.hotel = hotel

    def search(self, query="", status="All statuses"):
        return self.hotel.rooms(query, status)

    def get(self, room_id):
        return self.hotel.get_room(room_id)

    def add(self, *details):
        return self.hotel.save_room(*details)

    def update(self, *details):
        return self.hotel.save_room(*details, editing=True)

    def remove(self, room_id):
        return self.hotel.remove_room(room_id)


class K2703191_HotelApp(K2703191_SmartStayApp):
    def __init__(self, root, hotel, accounts=None, session=None, sign_out=None):
        self.hotel = hotel
        self.accounts, self.session, self.sign_out = accounts, session, sign_out
        if accounts is not None:
            accounts.require(session, "admin")
        self.guest_query = tk.StringVar()
        self.booking_query = tk.StringVar()
        self.arrival_date = tk.StringVar()
        self.include_cancelled = tk.BooleanVar(value=True)
        self.record_count = tk.StringVar()
        super().__init__(root, K2703191_RoomServiceAdapter(hotel))
        root.title("SmartStay | Hotel Booking System")
        root.geometry("1220x790")
        root.minsize(1050, 680)
        configure_styles(root)
        self.guest_query.trace_add("write", lambda *_args: self.refresh_guests())
        self.booking_query.trace_add("write", lambda *_args: self.refresh_bookings())
        self.include_cancelled.trace_add("write", lambda *_args: self.refresh_bookings())

    def _sidebar(self):
        super()._sidebar()
        sidebar = self.nav_buttons["rooms"].master
        for key, label, command in (("guests", "03   Guests", self.show_guests),
                                     ("bookings", "04   Reservations", self.show_bookings)):
            button = tk.Button(sidebar, text=label, command=command, anchor="w", relief="flat", borderwidth=0,
                               foreground="#d9e6eb", background="#142b35", activebackground="#244450",
                               activeforeground="white", font=("Segoe UI", 11), padx=16, pady=13, cursor="hand2")
            button.pack(fill="x", padx=12, pady=3)
            self.nav_buttons[key] = button
        if self.sign_out:
            ttk.Button(sidebar, text="Sign out of Admin", command=self.sign_out).pack(side="bottom", fill="x", padx=24, pady=12)

    def _metrics(self):
        row = ttk.Frame(self.content, style="Page.TFrame")
        row.pack(fill="x", pady=(0, 20))
        for column, label in enumerate(self.hotel.summary()):
            row.columnconfigure(column, weight=1, uniform="metrics")
            card = ttk.Frame(row, style="Card.TFrame", padding=(16, 13))
            card.grid(row=0, column=column, sticky="nsew", padx=(0, 10 if column < 3 else 0))
            value = tk.StringVar()
            self.stat_values[label] = value
            ttk.Label(card, text=label, style="Muted.TLabel", font=("Segoe UI", 9)).pack(anchor="w")
            ttk.Label(card, textvariable=value, style="Metric.TLabel").pack(anchor="w", pady=(5, 0))
        self._update_metrics()

    def _update_metrics(self):
        for label, count in self.hotel.summary().items():
            if label in self.stat_values:
                self.stat_values[label].set(str(count))

    def show_overview(self):
        self._reset_screen("overview", "Hotel overview", "Rooms, registered guests and upcoming stays at a glance.")
        card = ttk.Frame(self.content, style="Card.TFrame", padding=22)
        card.pack(fill="both", expand=True)
        bar = ttk.Frame(card, style="Card.TFrame")
        bar.pack(fill="x", pady=(0, 18))
        ttk.Label(bar, text="Room packages", style="CardTitle.TLabel").pack(side="left")
        ttk.Button(bar, text="New reservation", style="Primary.TButton", command=self.new_booking).pack(side="right")
        tree = self._table(card, (("type", "Room type", 150), ("rate", "Daily rate", 150),
                                 ("capacity", "Capacity", 75), ("breakfast", "Breakfast", 125),
                                 ("extra", "Extra guest / night", 160), ("tax", "Tax", 60)), height=4)
        for name, room_class in ROOM_CLASSES.items():
            room = room_class("PREVIEW", "Double", "Available")
            package = room.package
            tree.insert("", "end", values=(name, currency(package.daily_rate), room.capacity,
                                             "Included" if package.breakfast else "Not included",
                                             currency(package.extra_guest_charge), f"{package.tax_rate:.0%}"))
        ttk.Label(card, text="Prepare your rooms, register a guest, then create a reservation.",
                  style="Muted.TLabel").pack(anchor="w", pady=(20, 14))
        actions = ttk.Frame(card, style="Card.TFrame")
        actions.pack(fill="x")
        ttk.Button(actions, text="Manage rooms", command=self.show_rooms).pack(side="left")
        ttk.Button(actions, text="Register guest", command=self.new_guest).pack(side="left", padx=10)
        ttk.Button(actions, text="View reservations", command=self.show_bookings).pack(side="left")

    def show_rooms(self):
        super().show_rooms()
        card = self.content.winfo_children()[-1]
        footer = card.winfo_children()[-1]
        ttk.Button(footer, text="Sample rooms", command=self.sample_rooms).pack(side="left", padx=12)

    def sample_rooms(self):
        def add():
            self.hotel.add_sample_rooms()
            self.status_var.set("Six sample rooms added. Edit them to match your hotel.")
            self.show_rooms()
        self._attempt(add)

    def _table(self, parent, columns, height=7):
        frame = ttk.Frame(parent, style="Card.TFrame")
        frame.pack(fill="both", expand=True)
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings", height=height, selectmode="browse")
        for key, title, width in columns:
            tree.heading(key, text=title, anchor="w")
            tree.column(key, width=width, minwidth=55, anchor="w")
        tree.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        horizontal.grid(row=1, column=0, sticky="ew")
        tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        tree.tag_configure("cancelled", foreground="#8b9297")
        return tree

    def show_guests(self):
        self._reset_screen("guests", "Guest registration", "Register customers and maintain their contact details.")
        card = ttk.Frame(self.content, style="Card.TFrame", padding=18)
        card.pack(fill="both", expand=True)
        bar = ttk.Frame(card, style="Card.TFrame")
        bar.pack(fill="x", pady=(0, 14))
        ttk.Label(bar, text="Search name, NIC/passport, email or contact number", style="Muted.TLabel").pack(anchor="w", pady=(0, 6))
        ttk.Button(bar, text="+ Register guest", style="Primary.TButton", command=self.new_guest).pack(side="right", padx=(12, 0))
        ttk.Entry(bar, textvariable=self.guest_query).pack(side="left", fill="x", expand=True)
        ttk.Label(card, textvariable=self.record_count, style="Muted.TLabel").pack(anchor="w", pady=(0, 10))
        self.guest_tree = self._table(card, (("id", "Guest ID", 90), ("name", "Full name", 180),
                                             ("document", "NIC / Passport", 140), ("phone", "Contact", 140), ("email", "Email", 230)))
        self.guest_tree.bind("<Double-1>", lambda _event: self.edit_guest())
        ttk.Button(card, text="Edit selected guest", command=self.edit_guest).pack(
            side="bottom", anchor="e", pady=(14, 0), before=self.guest_tree.master)
        if self.accounts is not None:
            ttk.Button(card, text="Set customer sign-in password", command=self.customer_access).pack(
                side="bottom", anchor="w", pady=(12, 0), before=self.guest_tree.master)
        self.refresh_guests()

    def customer_access(self):
        identifier = self._selection(self.guest_tree)
        if not identifier:
            return
        guest = self.hotel.get_guest(identifier)
        def save(password, confirmation):
            self.accounts.set_customer_access(self.session, identifier, password, confirmation)
            self.status_var.set(f"Customer sign-in enabled for {guest.full_name} using {guest.email}.")
        K2703191_PasswordDialog(self.root, "Customer access", f"Set or reset the sign-in password for {guest.full_name} ({guest.email}).", save)

    def refresh_guests(self):
        if self.active_screen != "guests":
            return
        self.guest_tree.delete(*self.guest_tree.get_children())
        records = self.hotel.guests(self.guest_query.get())
        for guest in records:
            self.guest_tree.insert("", "end", iid=guest.guest_id,
                                   values=(guest.guest_id, guest.full_name, guest.document_id, guest.phone, guest.email))
        self.record_count.set(f"{len(records)} guest(s) shown")

    def new_guest(self):
        K2703191_GuestDialog(self.root, self.hotel, self._guest_saved)

    def _guest_saved(self, guest):
        self.status_var.set(f"Guest {guest.guest_id} saved.")
        self.show_guests()

    def edit_guest(self):
        identifier = self._selection(self.guest_tree)
        if identifier:
            K2703191_GuestDialog(self.root, self.hotel, self._guest_saved, self.hotel.get_guest(identifier))

    def show_bookings(self):
        self._reset_screen("bookings", "Reservations", "Search by booking ID or guest name. Results are ordered by check-in date.")
        card = ttk.Frame(self.content, style="Card.TFrame", padding=18)
        card.pack(fill="both", expand=True)
        bar = ttk.Frame(card, style="Card.TFrame")
        bar.pack(fill="x", pady=(0, 12))
        bar.columnconfigure(0, weight=1)
        ttk.Label(bar, text="Booking ID or guest name", style="Muted.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 5))
        ttk.Label(bar, text="Check-in date (optional)", style="Muted.TLabel").grid(row=0, column=1, sticky="w", padx=10, pady=(0, 5))
        ttk.Entry(bar, textvariable=self.booking_query).grid(row=1, column=0, sticky="ew")
        entry = ttk.Entry(bar, textvariable=self.arrival_date, width=15)
        entry.grid(row=1, column=1, padx=10)
        entry.bind("<Return>", lambda _event: self.refresh_bookings())
        ttk.Button(bar, text="Filter", command=self.refresh_bookings).grid(row=1, column=2)
        ttk.Button(bar, text="+ New booking", style="Primary.TButton", command=self.new_booking).grid(row=1, column=3, padx=(10, 0))
        ttk.Checkbutton(card, text="Show cancelled reservations", variable=self.include_cancelled).pack(anchor="w")
        ttk.Label(card, textvariable=self.record_count, style="Muted.TLabel").pack(anchor="w", pady=(8, 10))
        self.booking_tree = self._table(card, (("id", "Booking ID", 95), ("guest", "Guest", 180), ("room", "Room", 70),
                                               ("in", "Check-in", 105), ("out", "Check-out", 105),
                                               ("count", "Guests", 65), ("status", "Status", 100)))
        self.booking_tree.bind("<Double-1>", lambda _event: self.view_invoice())
        footer = ttk.Frame(card, style="Card.TFrame")
        footer.pack(side="bottom", fill="x", pady=(14, 0), before=self.booking_tree.master)
        ttk.Button(footer, text="Clear date filter", command=self.clear_date).pack(side="left")
        ttk.Button(footer, text="Cancel reservation", style="Danger.TButton", command=self.cancel_booking).pack(side="right")
        ttk.Button(footer, text="Modify", command=self.edit_booking).pack(side="right", padx=10)
        ttk.Button(footer, text="View invoice", style="Primary.TButton", command=self.view_invoice).pack(side="right")
        self.refresh_bookings()

    def refresh_bookings(self):
        if self.active_screen != "bookings":
            return
        self.booking_tree.delete(*self.booking_tree.get_children())
        try:
            arrival = parse_date(self.arrival_date.get()) if self.arrival_date.get().strip() else None
        except ValueError:
            self.record_count.set("Enter the full date as YYYY-MM-DD, or clear the date filter.")
            return
        records = self.hotel.bookings(self.booking_query.get(), arrival, self.include_cancelled.get())
        for booking in records:
            self.booking_tree.insert("", "end", iid=booking.booking_id,
                                     values=(booking.booking_id, self.hotel.get_guest(booking.guest_id).full_name, booking.room_id,
                                             booking.check_in, booking.check_out, booking.guests, booking.status.value),
                                     tags=("cancelled",) if booking.status == K2703191_BookingStatus.CANCELLED else ())
        self.record_count.set(f"{len(records)} reservation(s) shown")

    def clear_date(self):
        self.arrival_date.set("")
        self.refresh_bookings()

    def new_booking(self):
        if not self.hotel.rooms():
            messagebox.showinfo("Add rooms first", "Create rooms before making a reservation.", parent=self.root)
            self.show_rooms()
        elif not self.hotel.guests():
            messagebox.showinfo("Register a guest", "Register a guest before making a reservation.", parent=self.root)
            self.show_guests()
        else:
            K2703191_BookingDialog(self.root, self.hotel, self._booking_saved)

    def _booking_saved(self, booking):
        self.status_var.set(f"Reservation {booking.booking_id} saved. Booking advance: LKR 10,000.")
        self.show_bookings()

    def edit_booking(self):
        identifier = self._selection(self.booking_tree)
        if identifier:
            def edit():
                booking = self.hotel.get_booking(identifier)
                self.hotel.quote(booking.guest_id, booking.room_id, booking.check_in, booking.check_out,
                                 booking.guests, existing=booking)
                K2703191_BookingDialog(self.root, self.hotel, self._booking_saved, booking)
            self._attempt(edit)

    def cancel_booking(self):
        identifier = self._selection(self.booking_tree)
        if identifier and messagebox.askyesno("Cancel reservation", f"Cancel {identifier}?\nThe LKR 10,000 advance will be marked refundable.", parent=self.root):
            def cancel():
                self.hotel.cancel(identifier)
                self.status_var.set(f"Reservation {identifier} cancelled. Advance refundable: LKR 10,000.")
                self.show_bookings()
            self._attempt(cancel)

    def view_invoice(self):
        identifier = self._selection(self.booking_tree)
        if identifier:
            self._attempt(lambda: K2703191_InvoiceWindow(self.root, self.hotel.invoice(identifier)))

    def _selection(self, tree):
        selected = tree.selection()
        if not selected:
            messagebox.showinfo("Select a record", "Select a record in the table first.", parent=self.root)
            return None
        return selected[0]

    def _attempt(self, action):
        try:
            return action()
        except (ValueError, K2703191_StorageError) as error:
            messagebox.showerror("Action could not be completed", str(error), parent=self.root)
            return None
