"""Authentication, migration and customer ownership tests."""

from datetime import date, datetime
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from smartstay.models.accounts import K2703191_AuthSession, K2703191_Credential
from smartstay.models.hotel import COLOMBO
from smartstay.services.account_service import K2703191_AccountService
from smartstay.services.hotel_service import K2703191_HotelService
from smartstay.storage.hotel_store import K2703191_HotelStore
from smartstay.storage.json_store import K2703191_StorageError

PASSWORD = "Customer!2026"


class AccountWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "hotel.json"
        self.hotel = K2703191_HotelService(K2703191_HotelStore(self.path),
                                         clock=lambda: datetime(2026, 12, 1, 10, tzinfo=COLOMBO))
        self.hotel.save_room("R101", "Standard", "Double", "Available")
        self.hotel.save_room("R201", "Deluxe", "Queen", "Available")
        self.accounts = K2703191_AccountService(self.hotel)

    def register(self, suffix="1"):
        return self.accounts.register_customer("PASS" + suffix, "Customer " + suffix, "0771234567",
                                               f"customer{suffix}@example.test", PASSWORD, PASSWORD)

    def book(self, customer, room="R101"):
        return customer.reserve(customer.guest_id, room, date(2026, 12, 3), date(2026, 12, 8), 3,
                                advance_received=True)

    def two_customers(self):
        first = self.accounts.customer_service(self.register("1"))
        second = self.accounts.customer_service(self.register("2"))
        return first, second

    def test_admin_setup_login_and_restart(self):
        session = self.accounts.setup_admin("Admin!2026", "Admin!2026")
        self.assertEqual(self.accounts.require(session, "admin").role, "admin")
        restarted = K2703191_AccountService(K2703191_HotelService(K2703191_HotelStore(self.path)))
        self.assertEqual(restarted.login_admin("Admin!2026").role, "admin")

    def test_admin_setup_cannot_replace_an_existing_password(self):
        self.accounts.setup_admin("Admin!2026", "Admin!2026")
        with self.assertRaisesRegex(ValueError, "already configured"):
            self.accounts.setup_admin("Another!2026", "Another!2026")
        with self.assertRaises(ValueError):
            self.accounts.login_admin("incorrect")

    def test_registration_creates_account_and_profile_atomically(self):
        session = self.register()
        customer = self.accounts.customer_service(session)
        self.assertEqual(customer.profile().email, "customer1@example.test")
        self.assertEqual(len(self.hotel.guests()), 1)
        self.assertEqual(self.accounts.login_customer(" CUSTOMER1@EXAMPLE.TEST ", PASSWORD).guest_id, session.guest_id)

    def test_passwords_are_salted_and_not_stored_as_plain_text(self):
        one = K2703191_Credential.create(PASSWORD)
        two = K2703191_Credential.create(PASSWORD)
        self.assertNotEqual(one.salt_hex, two.salt_hex)
        self.assertNotEqual(one.hash_hex, two.hash_hex)
        self.assertTrue(one.verify(PASSWORD))
        self.assertFalse(one.verify("wrong"))
        self.register()
        self.assertNotIn(PASSWORD, self.path.read_text())

    def test_invalid_password_and_confirmation_do_not_create_guest(self):
        for password, confirmation in (("short", "short"), (PASSWORD, "different"), ("x" * 129, "x" * 129)):
            with self.subTest(password_length=len(password)), self.assertRaises(ValueError):
                self.accounts.register_customer("PASS1", "Customer One", "0771234567", "one@example.test", password, confirmation)
        self.assertEqual(self.hotel.guests(), [])

    def test_wrong_and_unknown_customer_credentials_have_generic_error(self):
        self.register()
        for email in ("customer1@example.test", "missing@example.test"):
            with self.assertRaisesRegex(ValueError, "email or password is incorrect"):
                self.accounts.login_customer(email, "incorrect")

    def test_existing_guest_cannot_be_claimed_by_self_registration(self):
        self.hotel.save_guest("PASS1", "Existing Guest", "0771234567", "existing@example.test")
        with self.assertRaisesRegex(ValueError, "already registered"):
            self.register()
        self.assertEqual(self.hotel._state.customer_accounts, {})

    def test_duplicate_login_email_is_rejected_without_extra_profile(self):
        self.register()
        with self.assertRaisesRegex(ValueError, "email is already"):
            self.accounts.register_customer("PASS2", "Other Guest", "0771234567", "customer1@example.test", PASSWORD, PASSWORD)
        self.assertEqual(len(self.hotel.guests()), 1)

    def test_customer_only_sees_own_reservations_and_profile(self):
        first, second = self.two_customers()
        own = self.book(first)
        self.book(second, "R201")
        self.assertEqual(first.bookings(), [own])
        self.assertEqual(len(first.guests()), 1)
        with self.assertRaises(ValueError):
            first.get_guest(second.guest_id)
        self.assertFalse(hasattr(first, "save_room"))
        self.assertFalse(hasattr(first, "remove_room"))

    def test_customer_cannot_read_or_cancel_another_invoice(self):
        first, second = self.two_customers()
        foreign = self.book(second)
        for operation in (first.get_booking, first.invoice, first.cancel):
            with self.subTest(operation=operation.__name__), self.assertRaises(ValueError):
                operation(foreign.booking_id)
        self.assertEqual(self.hotel.get_booking(foreign.booking_id).status.value, "Confirmed")

    def test_customer_search_combines_name_id_and_exact_arrival_without_foreign_records(self):
        first, second = self.two_customers()
        own = self.book(first)
        foreign = self.book(second, "R201")
        self.assertEqual(first.bookings("customer 1", date(2026, 12, 3)), [own])
        self.assertEqual(first.bookings(own.booking_id, date(2026, 12, 3)), [own])
        self.assertEqual(first.bookings("customer", date(2026, 12, 4)), [])
        self.assertEqual(first.bookings(foreign.booking_id, date(2026, 12, 3)), [])

    def test_customer_cannot_modify_another_reservation_or_exclude_it(self):
        first, second = self.two_customers()
        foreign = self.book(second)
        with self.assertRaises(ValueError):
            first.reserve(first.guest_id, "R201", foreign.check_in, foreign.check_out, 2, booking_id=foreign.booking_id)
        with self.assertRaises(ValueError):
            first.available_rooms(foreign.check_in, foreign.check_out, exclude_booking=foreign.booking_id)
        with self.assertRaises(ValueError):
            first.quote(first.guest_id, "R201", foreign.check_in, foreign.check_out, 2, existing=foreign)

    def test_customer_cannot_book_using_another_guest_id(self):
        first, second = self.two_customers()
        with self.assertRaises(ValueError):
            first.reserve(second.guest_id, "R101", date(2026, 12, 3), date(2026, 12, 4), 1, advance_received=True)
        self.assertEqual(self.hotel.bookings(), [])

    def test_customer_can_book_modify_cancel_and_view_own_invoice(self):
        customer = self.accounts.customer_service(self.register())
        old = self.book(customer)
        self.assertEqual(str(customer.invoice(old.booking_id).balance), "24540.00")
        changed = customer.reserve(customer.guest_id, old.room_id, old.check_in, old.check_out, 4, booking_id=old.booking_id)
        self.assertEqual(changed.guests, 4)
        customer.cancel(old.booking_id)
        self.assertEqual(str(customer.invoice(old.booking_id).refund), "10000.00")

    def test_sign_out_revokes_customer_service_access(self):
        session = self.register()
        customer = self.accounts.customer_service(session)
        self.accounts.sign_out(session)
        for operation in (customer.profile, customer.bookings):
            with self.assertRaisesRegex(ValueError, "sign in again"):
                operation()

    def test_forged_role_and_session_are_rejected(self):
        session = self.register()
        forged = K2703191_AuthSession("admin", None, session.token)
        with self.assertRaises(ValueError):
            self.accounts.require(forged, "admin")
        with self.assertRaises(ValueError):
            self.accounts.customer_service(K2703191_AuthSession("customer", session.guest_id, "fake-token"))

    def test_admin_can_enable_existing_guest_access_and_revoke_old_login(self):
        guest = self.hotel.save_guest("EXIST123", "Existing Guest", "0771234567", "existing@example.test")
        admin = self.accounts.setup_admin("Admin!2026", "Admin!2026")
        self.accounts.set_customer_access(admin, guest.guest_id, PASSWORD, PASSWORD)
        old = self.accounts.login_customer(guest.email, PASSWORD)
        self.accounts.set_customer_access(admin, guest.guest_id, "Replacement!2026", "Replacement!2026")
        with self.assertRaises(ValueError):
            self.accounts.customer_service(old)
        with self.assertRaises(ValueError):
            self.accounts.login_customer(guest.email, PASSWORD)
        self.assertEqual(self.accounts.login_customer(guest.email, "Replacement!2026").guest_id, guest.guest_id)

    def test_customer_cannot_enable_other_accounts(self):
        session = self.register()
        with self.assertRaises(ValueError):
            self.accounts.set_customer_access(session, session.guest_id, "Other!2026", "Other!2026")

    def test_profile_email_change_updates_sign_in(self):
        customer = self.accounts.customer_service(self.register())
        customer.save_profile("New Name", "0777654321", "new@example.test")
        self.assertEqual(self.accounts.login_customer("new@example.test", PASSWORD).guest_id, customer.guest_id)
        with self.assertRaises(ValueError):
            self.accounts.login_customer("customer1@example.test", PASSWORD)

    def test_profile_email_cannot_take_another_login(self):
        first, second = self.two_customers()
        with self.assertRaises(ValueError):
            first.save_profile(first.profile().full_name, first.profile().phone, second.profile().email)
        self.assertEqual(first.profile().email, "customer1@example.test")

    def test_password_change_requires_current_password(self):
        session = self.register()
        with self.assertRaises(ValueError):
            self.accounts.change_customer_password(session, "wrong", "NewPassword!2026", "NewPassword!2026")
        self.accounts.change_customer_password(session, PASSWORD, "NewPassword!2026", "NewPassword!2026")
        with self.assertRaises(ValueError):
            self.accounts.login_customer("customer1@example.test", PASSWORD)
        self.assertEqual(self.accounts.login_customer("customer1@example.test", "NewPassword!2026").guest_id, session.guest_id)

    def test_failed_registration_save_preserves_existing_state(self):
        before = self.path.read_bytes()
        with patch("smartstay.storage.hotel_store.os.replace", side_effect=PermissionError("Write blocked")):
            with self.assertRaises(K2703191_StorageError):
                self.register()
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.hotel.guests(), [])
        self.assertEqual(self.hotel._state.customer_accounts, {})

    def test_schema_two_records_upgrade_without_losing_bookings(self):
        guest = self.hotel.save_guest("LEGACY1", "Legacy Guest", "0771234567", "legacy@example.test")
        booking = self.hotel.reserve(guest.guest_id, "R101", date(2026, 12, 3), date(2026, 12, 4), 1, advance_received=True)
        payload = json.loads(self.path.read_text())
        payload["schema_version"] = 2
        payload.pop("admin_credential")
        payload.pop("customer_accounts")
        self.path.write_text(json.dumps(payload), encoding="utf-8")
        restarted = K2703191_HotelService(K2703191_HotelStore(self.path))
        accounts = K2703191_AccountService(restarted)
        accounts.setup_admin("Admin!2026", "Admin!2026")
        self.assertEqual(restarted.get_booking(booking.booking_id), booking)
        self.assertEqual(json.loads(self.path.read_text())["schema_version"], 3)


if __name__ == "__main__":
    unittest.main()
