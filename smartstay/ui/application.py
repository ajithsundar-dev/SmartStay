"""Reusable desktop shell, room management screens and room editor dialog."""

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from smartstay.models.room import K2703191_BedType, ROOM_CLASSES, K2703191_Room, K2703191_RoomStatus
from smartstay.storage.json_store import K2703191_StorageError


NAVY = "#142b35"
TEAL = "#087f78"
BACKGROUND = "#f3f6f7"
TEXT = "#1c343e"
MUTED = "#5f727b"


def money(amount) -> str:
    return f"LKR {amount:,.2f}"


class K2703191_SmartStayApp:
    """Base GUI reused and extended by the complete Admin hotel application."""

    def __init__(self, root: tk.Tk, rooms) -> None:
        self.root = root
        self.rooms = rooms
        self.active_screen = "overview"
        self.room_tree = None
        self.stat_values: dict[str, tk.StringVar] = {}
        self.search_var = tk.StringVar()
        self.filter_var = tk.StringVar(value="All statuses")
        self.result_var = tk.StringVar()
        self.selection_var = tk.StringVar(value="Select a room to edit or remove it.")
        self.status_var = tk.StringVar(value="Ready. Room changes are saved automatically.")

        root.title("SmartStay | Hotel Management")
        root.geometry("1140x750")
        root.minsize(960, 660)
        root.configure(background=BACKGROUND)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)
        self._configure_styles()
        self._sidebar()
        self.content = ttk.Frame(root, style="Page.TFrame", padding=28)
        self.content.grid(row=0, column=1, sticky="nsew")
        ttk.Label(root, textvariable=self.status_var, style="Status.TLabel", padding=(20, 8)).grid(
            row=1, column=0, columnspan=2, sticky="ew"
        )
        self.search_var.trace_add("write", self._search_changed)
        self.filter_var.trace_add("write", self._search_changed)
        self.show_overview()

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), foreground=TEXT)
        style.configure("Page.TFrame", background=BACKGROUND)
        style.configure("Card.TFrame", background="white")
        style.configure("TLabel", background="white")
        style.configure("Title.TLabel", font=("Segoe UI Semibold", 23), background=BACKGROUND)
        style.configure("Subtitle.TLabel", foreground=MUTED, background=BACKGROUND)
        style.configure("Muted.TLabel", foreground=MUTED)
        style.configure("CardTitle.TLabel", font=("Segoe UI Semibold", 13))
        style.configure("Metric.TLabel", font=("Segoe UI Semibold", 27))
        style.configure("Status.TLabel", foreground=MUTED, background="#e8eef0", font=("Segoe UI", 9))
        style.configure("TButton", padding=(14, 9), background="white", borderwidth=1)
        style.map("TButton", background=[("active", "#e7f2f0")])
        style.configure("Primary.TButton", background=TEAL, foreground="white", borderwidth=0)
        style.map("Primary.TButton", background=[("active", "#066960")])
        style.configure("Danger.TButton", foreground="#a83232")
        style.configure("TEntry", padding=8, fieldbackground="white")
        style.configure("TCombobox", padding=7, fieldbackground="white")
        style.configure("Treeview", rowheight=39, borderwidth=0, background="white", fieldbackground="white")
        style.configure("Treeview.Heading", font=("Segoe UI Semibold", 10), padding=(8, 12), background="#eaf0f2")
        style.map("Treeview", background=[("selected", "#d7eeea")], foreground=[("selected", TEXT)])

    def _sidebar(self) -> None:
        sidebar = tk.Frame(self.root, background=NAVY, width=206)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)
        tk.Label(sidebar, text="S", font=("Segoe UI Semibold", 26), foreground="white", background=TEAL,
                 width=2).pack(anchor="w", padx=24, pady=(28, 15))
        tk.Label(sidebar, text="SmartStay", foreground="white", background=NAVY,
                 font=("Segoe UI Semibold", 20)).pack(anchor="w", padx=24)
        tk.Label(sidebar, text="HOTEL MANAGEMENT", foreground="#a9c1ca", background=NAVY,
                 font=("Segoe UI", 8)).pack(anchor="w", padx=25, pady=(4, 34))
        self.nav_buttons = {}
        for key, label, command in (
            ("overview", "01   Overview", self.show_overview),
            ("rooms", "02   Rooms", self.show_rooms),
        ):
            button = tk.Button(sidebar, text=label, command=command, anchor="w", relief="flat",
                               borderwidth=0, foreground="#d9e6eb", background=NAVY,
                               activebackground="#244450", activeforeground="white",
                               font=("Segoe UI", 11), padx=16, pady=13, cursor="hand2")
            button.pack(fill="x", padx=12, pady=3)
            self.nav_buttons[key] = button
        tk.Label(sidebar, text="Sri Lankan hospitality.\nThoughtfully organised.", justify="left",
                 foreground="#a9c1ca", background=NAVY, font=("Segoe UI", 9)).pack(
                     side="bottom", anchor="w", padx=24, pady=24
                 )

    def _reset_screen(self, name: str, title: str, subtitle: str) -> None:
        self.room_tree = None
        self.active_screen = name
        for widget in self.content.winfo_children():
            widget.destroy()
        self.stat_values.clear()
        for key, button in self.nav_buttons.items():
            button.configure(background="#244450" if key == name else NAVY)
        ttk.Label(self.content, text=title, style="Title.TLabel").pack(anchor="w")
        ttk.Label(self.content, text=subtitle, style="Subtitle.TLabel").pack(anchor="w", pady=(6, 24))
        self._metrics()

    def _metrics(self) -> None:
        row = ttk.Frame(self.content, style="Page.TFrame")
        row.pack(fill="x", pady=(0, 22))
        for column, label in enumerate(("Total rooms", "Available", "Reserved", "Under Maintenance")):
            row.columnconfigure(column, weight=1, uniform="metrics")
            card = ttk.Frame(row, style="Card.TFrame", padding=(16, 15))
            card.grid(row=0, column=column, sticky="nsew", padx=(0, 10 if column < 3 else 0))
            value = tk.StringVar()
            self.stat_values[label] = value
            ttk.Label(card, text=label, style="Muted.TLabel", font=("Segoe UI", 9)).pack(anchor="w")
            ttk.Label(card, textvariable=value, style="Metric.TLabel").pack(anchor="w", pady=(6, 0))
        self._update_metrics()

    def _update_metrics(self) -> None:
        rooms = self.rooms.search()
        for label, value in self.stat_values.items():
            count = len(rooms) if label == "Total rooms" else sum(room.status.value == label for room in rooms)
            value.set(str(count))

    def show_overview(self) -> None:
        self._reset_screen("overview", "Hotel overview", "Your room inventory, availability and packages in one place.")
        card = ttk.Frame(self.content, style="Card.TFrame", padding=22)
        card.pack(fill="x")
        heading = ttk.Frame(card, style="Card.TFrame")
        heading.pack(fill="x", pady=(0, 18))
        ttk.Label(heading, text="Room packages", style="CardTitle.TLabel").pack(side="left")
        ttk.Button(heading, text="Manage rooms", style="Primary.TButton", command=self.show_rooms).pack(side="right")
        tree = ttk.Treeview(card, columns=("type", "rate", "breakfast", "tax"), show="headings", height=4,
                            selectmode="none")
        for key, title, width in (("type", "Room type", 170), ("rate", "Daily rate", 170),
                                  ("breakfast", "Breakfast", 120), ("tax", "Tax rate", 80)):
            tree.heading(key, text=title, anchor="w")
            tree.column(key, width=width, minwidth=75, anchor="w")
        for name, room_class in ROOM_CLASSES.items():
            package = room_class("PREVIEW", "Double", "Available").package
            tree.insert("", "end", values=(name, money(package.daily_rate),
                                            "Included" if package.breakfast else "Not included",
                                            f"{package.tax_rate:.0%}"))
        tree.pack(fill="x")
        welcome = ttk.Frame(self.content, style="Card.TFrame", padding=22)
        welcome.pack(fill="x", pady=(18, 0))
        ttk.Label(welcome, text="Start with your rooms", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(welcome, text="Add your hotel's rooms, choose their packages and keep availability up to date.",
                  style="Muted.TLabel", wraplength=660).pack(anchor="w", pady=(8, 16))
        ttk.Button(welcome, text="Add a room", command=self.add_room).pack(anchor="w")

    def show_rooms(self) -> None:
        self._reset_screen("rooms", "Room management", "Create room records and keep your inventory up to date.")
        card = ttk.Frame(self.content, style="Card.TFrame", padding=18)
        card.pack(fill="both", expand=True)
        toolbar = ttk.Frame(card, style="Card.TFrame")
        toolbar.pack(fill="x", pady=(0, 14))
        toolbar.columnconfigure(0, weight=1)
        ttk.Label(toolbar, text="Search ID, room type or bed type", style="Muted.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 6))
        ttk.Label(toolbar, text="Availability", style="Muted.TLabel").grid(row=0, column=1, sticky="w", padx=12, pady=(0, 6))
        ttk.Entry(toolbar, textvariable=self.search_var).grid(row=1, column=0, sticky="ew")
        ttk.Combobox(toolbar, textvariable=self.filter_var, state="readonly", width=19,
                     values=["All statuses", *[status.value for status in K2703191_RoomStatus]]).grid(row=1, column=1, padx=12)
        ttk.Button(toolbar, text="+ Add room", style="Primary.TButton", command=self.add_room).grid(row=1, column=2)
        ttk.Label(card, textvariable=self.result_var, style="Muted.TLabel").pack(anchor="w", pady=(0, 10))
        table = ttk.Frame(card, style="Card.TFrame")
        table.pack(fill="both", expand=True)
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.room_tree = ttk.Treeview(table, columns=("id", "type", "bed", "rate", "status"),
                                     show="headings", selectmode="browse", height=7)
        for key, title, width in (("id", "Room ID", 90), ("type", "Room type", 140),
                                  ("bed", "Bed", 85), ("rate", "Daily rate", 135), ("status", "Status", 160)):
            self.room_tree.heading(key, text=title, anchor="w")
            self.room_tree.column(key, width=width, minwidth=70, anchor="w")
        self.room_tree.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(table, orient="vertical", command=self.room_tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.room_tree.configure(yscrollcommand=scrollbar.set)
        self.room_tree.tag_configure("maintenance", foreground="#a25a12")
        self.room_tree.bind("<<TreeviewSelect>>", self._selection_changed)
        self.room_tree.bind("<Double-1>", lambda _event: self.edit_room())
        footer = ttk.Frame(card, style="Card.TFrame")
        # Reserve the actions before allocating the remaining space to the table.
        footer.pack(side="bottom", fill="x", pady=(16, 0), before=table)
        ttk.Label(footer, textvariable=self.selection_var, style="Muted.TLabel", wraplength=360).pack(side="left")
        ttk.Button(footer, text="Remove", style="Danger.TButton", command=self.remove_room).pack(side="right")
        ttk.Button(footer, text="Edit room", command=self.edit_room).pack(side="right", padx=(0, 10))
        self._reload_rooms()

    def _search_changed(self, *_args) -> None:
        if self.room_tree is not None:
            self._reload_rooms()

    def _reload_rooms(self) -> None:
        if self.room_tree is None:
            return
        self.room_tree.delete(*self.room_tree.get_children())
        rooms = self.rooms.search(self.search_var.get(), self.filter_var.get())
        for room in rooms:
            self.room_tree.insert("", "end", iid=room.room_id,
                                  values=(room.room_id, room.package.name, room.bed_type.value,
                                          money(room.package.daily_rate), room.status.value),
                                  tags=("maintenance",) if room.status == K2703191_RoomStatus.MAINTENANCE else ())
        self.result_var.set(f"{len(rooms)} room(s) shown" if rooms else "No rooms found. Add a room or adjust your search.")
        self.selection_var.set("Select a room to edit or remove it.")
        self._update_metrics()

    def _selected_room(self) -> K2703191_Room | None:
        selected = self.room_tree.selection() if self.room_tree is not None else ()
        if not selected:
            messagebox.showinfo("Select a room", "Please select a room in the table first.", parent=self.root)
            return None
        return self.rooms.get(selected[0])

    def _selection_changed(self, _event=None) -> None:
        selected = self.room_tree.selection() if self.room_tree is not None else ()
        if selected:
            room = self.rooms.get(selected[0])
            self.selection_var.set(f"{room.room_id}  |  {room.package.name}  |  {room.bed_type.value} bed")

    def add_room(self) -> None:
        K2703191_RoomDialog(self.root, self._save_new_room)

    def _save_new_room(self, room_id: str, room_type: str, bed_type: str, status: str) -> None:
        room = self.rooms.add(room_id, room_type, bed_type, status)
        self.status_var.set(f"Room {room.room_id} added and saved.")
        self._refresh_current()

    def edit_room(self) -> None:
        room = self._selected_room()
        if room is not None:
            K2703191_RoomDialog(self.root, self._save_existing_room, room)

    def _save_existing_room(self, room_id: str, room_type: str, bed_type: str, status: str) -> None:
        self.rooms.update(room_id, room_type, bed_type, status)
        self.status_var.set(f"Room {room_id} updated and saved.")
        self._refresh_current()

    def remove_room(self) -> None:
        room = self._selected_room()
        if room is None:
            return
        if not messagebox.askyesno("Remove room", f"Remove room {room.room_id}?", parent=self.root):
            return
        try:
            self.rooms.remove(room.room_id)
        except (ValueError, K2703191_StorageError) as error:
            messagebox.showerror("Room could not be removed", str(error), parent=self.root)
            return
        self.status_var.set(f"Room {room.room_id} removed and saved.")
        self._reload_rooms()

    def _refresh_current(self) -> None:
        if self.active_screen == "rooms":
            self._reload_rooms()
        else:
            self.show_overview()


class K2703191_RoomDialog(tk.Toplevel):
    """A shared form for creating and editing validated room records."""

    def __init__(self, parent: tk.Tk, submit: Callable, room: K2703191_Room | None = None) -> None:
        super().__init__(parent)
        self.submit = submit
        self.title("Edit room" if room else "Add room")
        self.configure(background="white")
        self.resizable(False, False)
        self.transient(parent)
        self.geometry(f"490x510+{parent.winfo_rootx() + 230}+{parent.winfo_rooty() + 90}")
        self.variables = {
            "room_id": tk.StringVar(value=room.room_id if room else ""),
            "room_type": tk.StringVar(value=room.package.name if room else "Standard"),
            "bed_type": tk.StringVar(value=room.bed_type.value if room else "Double"),
            "status": tk.StringVar(value=room.status.value if room else "Available"),
        }
        self.error_var = tk.StringVar()
        self.package_var = tk.StringVar()
        form = ttk.Frame(self, style="Card.TFrame", padding=24)
        form.pack(fill="both", expand=True)
        form.columnconfigure(0, weight=1)
        ttk.Label(form, text="Edit room" if room else "Add a room", font=("Segoe UI Semibold", 19)).grid(row=0, column=0, sticky="w", pady=(0, 18))
        id_entry = None
        for index, (key, label, values) in enumerate((
            ("room_id", "Room ID", None),
            ("room_type", "Room type", list(ROOM_CLASSES)),
            ("bed_type", "Bed type", [bed.value for bed in K2703191_BedType]),
            ("status", "Availability status", [status.value for status in K2703191_RoomStatus]),
        )):
            row = index * 2 + 1
            ttk.Label(form, text=label, style="Muted.TLabel").grid(row=row, column=0, sticky="w", pady=(0, 4))
            if values is None:
                widget = ttk.Entry(form, textvariable=self.variables[key], state="readonly" if room else "normal")
                id_entry = widget
            else:
                widget = ttk.Combobox(form, textvariable=self.variables[key], values=values, state="readonly")
            widget.grid(row=row + 1, column=0, sticky="ew", pady=(0, 12))
        ttk.Label(form, textvariable=self.package_var, foreground=TEAL, wraplength=430).grid(row=9, column=0, sticky="w", pady=(0, 8))
        ttk.Label(form, textvariable=self.error_var, foreground="#ad3030", wraplength=430).grid(row=10, column=0, sticky="w", pady=(0, 8))
        buttons = ttk.Frame(form, style="Card.TFrame")
        buttons.grid(row=11, column=0, sticky="ew")
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(buttons, text="Save room", style="Primary.TButton", command=self.save).pack(side="right", padx=(0, 10))
        self.variables["room_type"].trace_add("write", self._update_package)
        self._update_package()
        self.bind("<Escape>", lambda _event: self.destroy())
        self.bind("<Return>", lambda _event: self.save())
        self.grab_set()
        if id_entry is not None:
            id_entry.focus_set()

    def _update_package(self, *_args) -> None:
        room_class = ROOM_CLASSES[self.variables["room_type"].get()]
        package = room_class("PREVIEW", "Double", "Available").package
        self.package_var.set(
            f"{money(package.daily_rate)} / night  |  Tax {package.tax_rate:.0%}\n"
            f"Breakfast {'included' if package.breakfast else 'not included'}"
        )

    def save(self) -> None:
        try:
            self.submit(*(self.variables[key].get() for key in ("room_id", "room_type", "bed_type", "status")))
        except (ValueError, K2703191_StorageError) as error:
            self.error_var.set(str(error))
            return
        self.destroy()
