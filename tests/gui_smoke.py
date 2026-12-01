"""Exercise actual Tk forms using isolated test data, without user records."""

from datetime import date, datetime
from pathlib import Path
import sys
import tempfile
import tkinter as tk
from tkinter import ttk

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from smartstay.models.hotel import COLOMBO
from smartstay.services.hotel_service import K2703191_HotelService
from smartstay.storage.hotel_store import K2703191_HotelStore
from smartstay.ui.booking_dialog import K2703191_BookingDialog
from smartstay.ui.guest_dialog import K2703191_GuestDialog
from smartstay.ui.hotel_application import K2703191_HotelApp
from smartstay.ui.invoice_window import K2703191_InvoiceWindow


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


def run():
    with tempfile.TemporaryDirectory() as temporary:
        service = K2703191_HotelService(K2703191_HotelStore(Path(temporary) / "hotel.json"),
                               clock=lambda: datetime(2026, 12, 1, 10, tzinfo=COLOMBO))
        root = tk.Tk()
        try:
            app = K2703191_HotelApp(root, service)
            root.update()
            app.show_rooms()
            service.add_sample_rooms()
            app.show_rooms()
            root.update()
            assert len(app.room_tree.get_children()) == 6
            form = K2703191_GuestDialog(root, service, app._guest_saved)
            for key, value in dict(document_id="TEST1234", full_name="GUI Test Guest",
                                   phone="0771234567", email="gui@example.test").items():
                form.variables[key].set(value)
            form.save()
            root.update()
            assert len(app.guest_tree.get_children()) == 1
            form = K2703191_BookingDialog(root, service, app._booking_saved)
            form.variables["check_out"].set("2026-12-08")
            form.variables["guests"].set("3")
            form.search()
            form.tree.selection_set("R101")
            form._preview()
            root.update()
            assert "24,540.00" in form.quote_text.get()
            form.advance.set(True)
            form.save()
            root.update()
            assert len(app.booking_tree.get_children()) == 1
            booking = service.bookings()[0]
            form = K2703191_BookingDialog(root, service, app._booking_saved, booking)
            form.variables["guests"].set("4")
            form.search()
            form.tree.selection_set("R101")
            form.save()
            root.update()
            assert service.get_booking(booking.booking_id).guests == 4
            app.booking_query.set("GUI TEST")
            root.update()
            assert app.booking_tree.get_children() == (booking.booking_id,)
            app.arrival_date.set("2026-12-03")
            app.refresh_bookings()
            assert app.booking_tree.get_children() == (booking.booking_id,)
            invoice = K2703191_InvoiceWindow(root, service.invoice(booking.booking_id))
            root.update()
            texts = [child for child in descendants(invoice) if isinstance(child, tk.Text)]
            assert "FINAL PAYABLE" in texts[0].get("1.0", "end")
            invoice.destroy()
            service.cancel(booking.booking_id)
            app.show_bookings()
            app.include_cancelled.set(False)
            root.update()
            assert app.booking_tree.get_children() == ()
            root.geometry("1050x680")
            root.update()
            for screen in (app.show_overview, app.show_rooms, app.show_guests, app.show_bookings):
                screen()
                root.update()
                assert all(child.winfo_height() > 0 for child in app.content.winfo_children())
                for button in (child for child in descendants(app.content) if isinstance(child, ttk.Button)):
                    assert button.winfo_ismapped(), f"Hidden action button: {button.cget('text')}"
                    assert button.winfo_rooty() + button.winfo_height() <= root.winfo_rooty() + root.winfo_height(), button.cget('text')
            assert app.booking_tree.winfo_height() > 100
        finally:
            root.destroy()
    print("PASS: room screen, guest form, booking quote, confirmation, modification, searches, invoice, cancellation filter and minimum-size GUI checks.")


if __name__ == "__main__":
    run()
