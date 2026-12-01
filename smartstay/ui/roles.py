"""Role selection and account entry screens for administrators and customers."""

import tkinter as tk
from tkinter import ttk

from smartstay.services.account_service import K2703191_AccountService
from smartstay.storage.json_store import K2703191_StorageError
from smartstay.ui.customer_portal import K2703191_CustomerPortal
from smartstay.ui.hotel_application import K2703191_HotelApp
from smartstay.ui.theme import BACKGROUND, NAVY, TEAL, configure_styles

DEMO_ADMIN_PASSWORD = "AdminDemo!2026"
DEMO_CUSTOMER_PASSWORD = "GuestDemo!2026"


class K2703191_RoleRouter:
    def __init__(self, root, hotel, demo_mode=False):
        self.root, self.hotel, self.demo_mode = root, hotel, demo_mode
        self.accounts = K2703191_AccountService(hotel)
        self.session = None
        self.active_view = None
        self.form_variables = {}
        root.geometry("1220x790")
        root.minsize(1050, 680)
        configure_styles(root)
        if demo_mode:
            if not self.accounts.admin_is_configured():
                session = self.accounts.setup_admin(DEMO_ADMIN_PASSWORD, DEMO_ADMIN_PASSWORD)
            else:
                session = self.accounts.login_admin(DEMO_ADMIN_PASSWORD)
            for guest in hotel.guests():
                if guest.email in ("guest@example.test", "visitor@example.test") and guest.guest_id not in hotel._state.customer_accounts:
                    self.accounts.set_customer_access(session, guest.guest_id, DEMO_CUSTOMER_PASSWORD, DEMO_CUSTOMER_PASSWORD)
            self.accounts.sign_out(session)
        self.show_landing()

    def _clear(self):
        self.root.unbind("<Return>")
        for child in self.root.winfo_children():
            child.destroy()
        self.form_variables = {}
        for index in (0, 1):
            self.root.columnconfigure(index, weight=0)
            self.root.rowconfigure(index, weight=0)
        self.active_view = None
        self.root.configure(background=BACKGROUND)

    def _title(self, title):
        self.root.title(f"SmartStay | {title}" + (" | Demo" if self.demo_mode else ""))

    def _page(self):
        self._clear()
        page = ttk.Frame(self.root, style="Page.TFrame", padding=32)
        page.pack(fill="both", expand=True)
        brand = ttk.Frame(page, style="Page.TFrame")
        brand.pack(fill="x", pady=(0, 20))
        tk.Label(brand, text="S", background=TEAL, foreground="white", font=("Segoe UI Semibold", 24), width=2).pack(side="left")
        ttk.Label(brand, text="  SmartStay", style="Title.TLabel").pack(side="left")
        ttk.Label(brand, text="Sri Lankan hospitality. Thoughtfully organised.", style="Subtitle.TLabel").pack(side="right")
        return page

    def show_landing(self):
        self.accounts.sign_out(self.session)
        self.session = None
        page = self._page()
        self._title("Welcome")
        center = ttk.Frame(page, style="Page.TFrame")
        center.pack(expand=True, fill="x", padx=32)
        ttk.Label(center, text="Welcome to SmartStay", style="Title.TLabel").pack(anchor="center")
        ttk.Label(center, text="How would you like to continue?", style="Subtitle.TLabel").pack(anchor="center", pady=(10, 28))
        choices = ttk.Frame(center, style="Page.TFrame")
        choices.pack(fill="x")
        self.role_buttons = {}
        for column, (key, label, text, button_text, command) in enumerate((
            ("admin", "1. Admin", "Manage rooms, guest records and all hotel reservations.", "Continue as Admin", self.show_admin_login),
            ("customer", "2. Customer", "Find a room, book your stay and manage your own reservations.", "Continue as Customer", self.show_customer_login),
        )):
            choices.columnconfigure(column, weight=1, uniform="roles")
            card = ttk.Frame(choices, style="Card.TFrame", padding=30)
            card.grid(row=0, column=column, sticky="nsew", padx=(0, 16) if column == 0 else (16, 0))
            ttk.Label(card, text=label, font=("Segoe UI Semibold", 23)).pack(anchor="w")
            ttk.Label(card, text=text, style="Muted.TLabel", wraplength=370).pack(anchor="w", pady=(18, 26))
            button = ttk.Button(card, text=button_text, style="Primary.TButton", command=command)
            button.pack(fill="x")
            self.role_buttons[key] = button
        if self.demo_mode:
            ttk.Label(center, text="Demo Admin: " + DEMO_ADMIN_PASSWORD + "   |   Customer: guest@example.test / " + DEMO_CUSTOMER_PASSWORD,
                      style="Subtitle.TLabel", wraplength=950, justify="center").pack(pady=(24, 0))

    def _form(self, title, subtitle, fields, submit_text, submit, columns=1):
        page = self._page()
        self._title(title)
        ttk.Button(page, text="Back to Admin / Customer", command=self.show_landing).pack(anchor="w")
        card = ttk.Frame(page, style="Card.TFrame", padding=30)
        card.pack(expand=True, padx=36, pady=20)
        ttk.Label(card, text=title, font=("Segoe UI Semibold", 24)).pack(anchor="w")
        ttk.Label(card, text=subtitle, style="Muted.TLabel", wraplength=760 if columns == 2 else 470).pack(anchor="w", pady=(8, 22))
        grid = ttk.Frame(card, style="Card.TFrame")
        grid.pack(fill="x")
        self.form_variables = {}
        for index, (key, label, secret) in enumerate(fields):
            row, column = divmod(index, columns)
            grid.columnconfigure(column, weight=1)
            variable = tk.StringVar()
            self.form_variables[key] = variable
            padx = (0, 18) if columns == 2 and column == 0 else 0
            ttk.Label(grid, text=label, style="Muted.TLabel").grid(row=row*2, column=column, sticky="w", padx=padx)
            entry = ttk.Entry(grid, textvariable=variable, width=34 if columns == 2 else 48, show="*" if secret else "")
            entry.grid(row=row*2+1, column=column, sticky="ew", padx=padx, pady=(5, 15))
            if index == 0:
                entry.focus_set()
        self.form_error = tk.StringVar()
        ttk.Label(card, textvariable=self.form_error, foreground="#a83232", wraplength=760 if columns == 2 else 470).pack(anchor="w", pady=(0, 10))
        self.submit_button = ttk.Button(card, text=submit_text, style="Primary.TButton", command=submit)
        self.submit_button.pack(fill="x")
        self.root.bind("<Return>", lambda _event: submit())
        return card

    def show_admin_login(self):
        configured = self.accounts.admin_is_configured()
        fields = [("password", "Administrator password", True)]
        if not configured:
            fields.append(("confirmation", "Confirm password", True))
        self._form("Admin sign in" if configured else "Set up Admin access",
                   "Enter your administrator password." if configured else "Choose a password for this hotel's administrator. This is only required once.",
                   fields, "Sign in as Admin" if configured else "Create Admin access", self._submit_admin)

    def _submit_admin(self):
        try:
            values = {key: variable.get() for key, variable in self.form_variables.items()}
            session = self.accounts.login_admin(values["password"]) if self.accounts.admin_is_configured() else self.accounts.setup_admin(**values)
            self.open_admin(session)
        except (ValueError, K2703191_StorageError) as error:
            self.form_error.set(str(error))

    def open_admin(self, session):
        self.accounts.require(session, "admin")
        self.session = session
        self._clear()
        self.active_view = K2703191_HotelApp(self.root, self.hotel, self.accounts, session, self.show_landing)
        self._title("Admin")

    def show_customer_login(self):
        card = self._form("Customer sign in", "Welcome back. Sign in to book your stay and view your reservations.",
                          [("email", "Email address", False), ("password", "Password", True)],
                          "Sign in", self._submit_customer)
        ttk.Button(card, text="New customer? Create an account", command=self.show_customer_registration).pack(fill="x", pady=(12, 0))

    def _submit_customer(self):
        try:
            self.open_customer(self.accounts.login_customer(self.form_variables["email"].get(), self.form_variables["password"].get()))
        except (ValueError, K2703191_StorageError) as error:
            self.form_error.set(str(error))

    def show_customer_registration(self):
        self._form("Create your customer account", "Register once to make bookings and manage your own stays.",
                   [("full_name", "Full name", False), ("document_id", "NIC / Passport", False),
                    ("phone", "Contact number", False), ("email", "Email address", False),
                    ("password", "Password (8-128 characters)", True), ("confirmation", "Confirm password", True)],
                   "Create account and continue", self._submit_registration, columns=2)

    def _submit_registration(self):
        try:
            self.open_customer(self.accounts.register_customer(**{key: variable.get() for key, variable in self.form_variables.items()}))
        except (ValueError, K2703191_StorageError) as error:
            self.form_error.set(str(error))

    def open_customer(self, session):
        service = self.accounts.customer_service(session)
        self.session = session
        self._clear()
        self.active_view = K2703191_CustomerPortal(self.root, service, self.accounts, session, self.show_landing)
        self._title("Customer")
