"""Exercise role selection, registration and the customer booking journey."""

from datetime import datetime
from pathlib import Path
import sys
import tempfile
import tkinter as tk

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from smartstay.models.hotel import COLOMBO
from smartstay.services.hotel_service import K2703191_HotelService
from smartstay.storage.hotel_store import K2703191_HotelStore
from smartstay.ui.booking_dialog import K2703191_BookingDialog
from smartstay.ui.roles import K2703191_RoleRouter


def run():
    with tempfile.TemporaryDirectory() as directory:
        hotel = K2703191_HotelService(K2703191_HotelStore(Path(directory) / "hotel.json"),
                                    clock=lambda: datetime(2026, 12, 1, 10, tzinfo=COLOMBO))
        root = tk.Tk()
        try:
            router = K2703191_RoleRouter(root, hotel)
            root.update()
            assert set(router.role_buttons) == {"admin", "customer"}
            router.role_buttons["admin"].invoke()
            router.form_variables["password"].set("Admin!2026")
            router.form_variables["confirmation"].set("Admin!2026")
            router.submit_button.invoke()
            root.update()
            assert router.session.role == "admin"
            router.active_view.sample_rooms()
            router.show_landing()
            router.role_buttons["customer"].invoke()
            router.show_customer_registration()
            for key, value in dict(document_id="SELF1234", full_name="Self Service Guest", phone="0771234567",
                                   email="self@example.test", password="Customer!2026", confirmation="Customer!2026").items():
                router.form_variables[key].set(value)
            router.submit_button.invoke()
            root.update()
            portal = router.active_view
            assert set(portal.nav) == {"browse", "bookings", "profile"}
            assert len(portal.room_tree.get_children()) == 6
            portal.search["check_out"].set("2026-12-08")
            portal.search["guests"].set("3")
            portal.search_rooms()
            portal.room_tree.selection_set("R101")
            portal.book_selected()
            root.update()
            form = next(child for child in root.winfo_children() if isinstance(child, K2703191_BookingDialog))
            assert form.customer_mode and len(form.guests) == 1
            assert "24,540.00" in form.quote_text.get()
            form.advance.set(True)
            form.save()
            root.update()
            assert len(portal.booking_tree.get_children()) == 1
            assert "confirmed" in portal.status.get()
            own_id = portal.booking_tree.get_children()[0]
            portal.booking_query.set("self service")
            portal.booking_check_in.set("2026-12-03")
            portal.refresh_bookings()
            assert portal.booking_tree.get_children() == (own_id,)
            portal.booking_check_in.set("2026-12-04")
            portal.refresh_bookings()
            assert not portal.booking_tree.get_children()
            portal.booking_check_in.set("2026-02-30")
            portal.refresh_bookings()
            assert portal.error.get() and not portal.booking_tree.get_children()
            portal.clear_booking_filters()
            assert portal.booking_tree.get_children() == (own_id,) and not portal.error.get()
            scoped_service = portal.service
            portal.show_profile()
            portal.profile_variables["full_name"].set("Updated Customer")
            portal.save_profile()
            assert scoped_service.profile().full_name == "Updated Customer"
            root.geometry("1050x680")
            for screen in (portal.show_browse, portal.show_bookings, portal.show_profile):
                screen()
                root.update()
            router.show_landing()
            try:
                scoped_service.bookings()
                raise AssertionError("Signed-out customer still has access")
            except ValueError:
                pass
            router.show_customer_login()
            router.form_variables["email"].set("self@example.test")
            router.form_variables["password"].set("Customer!2026")
            router.submit_button.invoke()
            root.update()
            router.active_view.show_bookings()
            assert len(router.active_view.booking_tree.get_children()) == 1
        finally:
            root.destroy()
    print("PASS: Admin/Customer chooser, administrator setup, customer self-registration, room search, private booking confirmation, name/date filters and invalid-date recovery, profile, logout and customer sign-in.")


if __name__ == "__main__":
    run()
