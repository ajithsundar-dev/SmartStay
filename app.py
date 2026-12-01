"""Launch the SmartStay desktop application."""

from pathlib import Path
from datetime import timedelta
import sys
from tkinter import messagebox
import tkinter as tk

from smartstay.services.hotel_service import K2703191_HotelService
from smartstay.storage.hotel_store import K2703191_HotelStore
from smartstay.storage.json_store import K2703191_StorageError
from smartstay.ui.roles import K2703191_RoleRouter


def main(demo: bool = False) -> None:
    root = tk.Tk()
    root.withdraw()
    try:
        data_name = "demo_hotel.json" if demo else "hotel.json"
        store = K2703191_HotelStore(Path(__file__).parent / "data" / data_name)
        service = K2703191_HotelService(store)
        if demo and not store.path.exists():
            service.add_sample_rooms()
            guest = service.save_guest("DEMO1234", "Demo Guest", "0771234567", "guest@example.test")
            second = service.save_guest("DEMO5678", "Sample Visitor", "0777654321", "visitor@example.test")
            start = service.now().date() + timedelta(days=3)
            service.reserve(guest.guest_id, "R201", start, start + timedelta(days=5), 3, advance_received=True)
            service.reserve(second.guest_id, "R401", start + timedelta(days=2), start + timedelta(days=4), 5, advance_received=True)
        K2703191_RoleRouter(root, service, demo_mode=demo)
    except (K2703191_StorageError, ValueError) as error:
        messagebox.showerror("SmartStay could not start", str(error), parent=root)
        root.destroy()
        return
    root.deiconify()
    if sys.platform == "win32":
        root.state("zoomed")
    root.mainloop()


if __name__ == "__main__":
    main(demo="--demo" in sys.argv)
