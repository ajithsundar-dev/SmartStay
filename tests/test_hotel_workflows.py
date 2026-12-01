"""Business-rule, billing, persistence and regression tests for SmartStay."""

from datetime import date, datetime, timedelta
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from smartstay.models.hotel import COLOMBO, K2703191_BookingStatus, K2703191_Guest, parse_date
from smartstay.models.room import ROOM_CLASSES, K2703191_RoomPackage, K2703191_StandardRoom
from smartstay.services.hotel_service import K2703191_HotelService
from smartstay.storage.hotel_store import K2703191_HotelStore
from smartstay.storage.json_store import K2703191_JsonRoomStore, K2703191_StorageError


class HotelWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "hotel.json"
        self.clock = datetime(2026, 12, 1, 10, tzinfo=COLOMBO)
        self.service = K2703191_HotelService(K2703191_HotelStore(self.path), clock=lambda: self.clock)
        for values in (("R101", "Standard", "Double", "Available"),
                       ("R201", "Deluxe", "Queen", "Available"),
                       ("R301", "Suite", "King", "Available"),
                       ("R401", "Family Suite", "King", "Available"),
                       ("R501", "Standard", "Single", "Under Maintenance"),
                       ("R502", "Standard", "Double", "Reserved")):
            self.service.save_room(*values)
        self.guest = self.service.save_guest("N1234567", "Test Guest", "+94 77 123 4567", "guest@example.test")

    def book(self, room="R101", start=date(2026, 12, 3), end=date(2026, 12, 4), guests=2):
        return self.service.reserve(self.guest.guest_id, room, start, end, guests, advance_received=True)

    def test_guest_registration_normalises_and_survives_restart(self):
        guest = self.service.save_guest(" ab123456 ", "  Tamil   Guest  ", "0771234568", "NEW@EXAMPLE.TEST")
        self.assertEqual((guest.document_id, guest.full_name, guest.email), ("AB123456", "Tamil Guest", "new@example.test"))
        self.assertEqual(K2703191_HotelService(K2703191_HotelStore(self.path)).get_guest(guest.guest_id), guest)

    def test_duplicate_document_rejected(self):
        with self.assertRaisesRegex(ValueError, "already registered"):
            self.service.save_guest("n1234567", "Another Guest", "0771234568", "other@example.test")

    def test_invalid_contact_details_rejected(self):
        for field, bad in (("full_name", ""), ("phone", "abc"), ("phone", "123"), ("email", "missing-at"), ("document_id", "")):
            values = dict(document_id="P12345", full_name="Valid Guest", phone="0771234568", email="valid@example.test")
            values[field] = bad
            with self.subTest(field=field, value=bad), self.assertRaises(ValueError):
                self.service.save_guest(**values)

    def test_unicode_guest_name_is_preserved(self):
        guest = self.service.save_guest("P12345", "????? ???????", "0771234568", "tamil@example.test")
        self.assertEqual(K2703191_HotelService(K2703191_HotelStore(self.path)).get_guest(guest.guest_id).full_name, "????? ???????")

    def test_room_id_is_case_insensitive(self):
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.service.save_room("r101", "Suite", "King", "Available")

    def test_all_package_values_match_brief(self):
        expected = (("Standard", "6000", "1000", "0.10", False, 2),
                    ("Deluxe", "9000", "1500", "0.12", True, 2),
                    ("Suite", "14000", "2000", "0.15", True, 2),
                    ("Family Suite", "18000", "2500", "0.15", True, 4))
        for kind, rate, extra, tax, breakfast, capacity in expected:
            room = ROOM_CLASSES[kind]("TEST", "Double", "Available")
            self.assertEqual((room.package.daily_rate, room.package.extra_guest_charge, room.package.tax_rate,
                              room.package.breakfast, room.capacity),
                             (Decimal(rate), Decimal(extra), Decimal(tax), breakfast, capacity))

    def test_two_calendar_day_boundary_accepted(self):
        self.assertEqual(self.book().check_in, date(2026, 12, 3))

    def test_one_day_notice_rejected(self):
        with self.assertRaisesRegex(ValueError, "two calendar days"):
            self.book(start=date(2026, 12, 2), end=date(2026, 12, 3))

    def test_equal_or_reversed_dates_rejected(self):
        for end in (date(2026, 12, 3), date(2026, 12, 2)):
            with self.subTest(end=end), self.assertRaisesRegex(ValueError, "after check-in"):
                self.book(end=end)

    def test_invalid_guest_counts_rejected(self):
        for count in (0, -1, "1.5", "abc", True):
            with self.subTest(count=count), self.assertRaises(ValueError):
                self.book(guests=count)

    def test_iso_date_validation(self):
        self.assertEqual(parse_date("2026-12-03"), date(2026, 12, 3))
        for invalid in ("03/12/2026", "2026-02-30", "20261203", ""):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                parse_date(invalid)

    def test_advance_must_be_confirmed(self):
        with self.assertRaisesRegex(ValueError, "advance"):
            self.service.reserve(self.guest.guest_id, "R101", date(2026, 12, 3), date(2026, 12, 4), 1)
        self.assertEqual(self.service.bookings(), [])

    def test_reserved_and_maintenance_rooms_rejected(self):
        for room in ("R501", "R502"):
            with self.subTest(room=room), self.assertRaisesRegex(ValueError, "not available"):
                self.book(room=room)

    def test_partial_and_containing_overlaps_rejected(self):
        self.book(start=date(2026, 12, 5), end=date(2026, 12, 8))
        for start, end in ((4, 6), (6, 9), (5, 8), (4, 9), (6, 7)):
            with self.subTest(start=start, end=end), self.assertRaisesRegex(ValueError, "not available"):
                self.book(start=date(2026, 12, start), end=date(2026, 12, end))

    def test_adjacent_stays_do_not_overlap(self):
        self.book(start=date(2026, 12, 5), end=date(2026, 12, 8))
        before = self.book(start=date(2026, 12, 3), end=date(2026, 12, 5))
        after = self.book(start=date(2026, 12, 8), end=date(2026, 12, 9))
        self.assertNotEqual(before.booking_id, after.booking_id)

    def test_type_and_date_room_search(self):
        self.book(room="R201")
        self.assertEqual(self.service.available_rooms(date(2026, 12, 3), date(2026, 12, 4), "Deluxe"), [])
        self.assertEqual([r.room_id for r in self.service.available_rooms(date(2026, 12, 4), date(2026, 12, 5), "Deluxe")], ["R201"])

    def test_four_nights_has_no_discount(self):
        booking = self.book(end=date(2026, 12, 7))
        bill = self.service.invoice(booking.booking_id)
        self.assertEqual((bill.base, bill.discount, bill.tax, bill.balance), tuple(map(Decimal, ("24000", "0", "2400", "16400"))))

    def test_five_nights_discount_only_applies_to_base(self):
        booking = self.book(end=date(2026, 12, 8), guests=3)
        bill = self.service.invoice(booking.booking_id)
        self.assertEqual((bill.base, bill.extra, bill.discount, bill.tax, bill.total, bill.balance),
                         tuple(map(Decimal, ("30000", "5000", "3600", "3140", "34540", "24540"))))

    def test_deluxe_invoice_hand_calculated(self):
        booking = self.book(room="R201", end=date(2026, 12, 8), guests=3)
        bill = self.service.invoice(booking.booking_id)
        self.assertEqual((bill.extra, bill.discount, bill.tax, bill.total, bill.balance),
                         tuple(map(Decimal, ("7500", "5400", "5652", "52752", "42752"))))

    def test_suite_and_family_invoice_hand_calculated(self):
        for room, guests, expected in (("R301", 3, "82340"), ("R401", 6, "119830")):
            with self.subTest(room=room):
                booking = self.book(room=room, end=date(2026, 12, 8), guests=guests)
                self.assertEqual(self.service.invoice(booking.booking_id).total, Decimal(expected))

    def test_excess_advance_is_refundable_instead_of_negative_balance(self):
        bill = self.service.invoice(self.book().booking_id)
        self.assertEqual((bill.balance, bill.refund), (Decimal("0"), Decimal("3400")))

    def test_cancellation_refunds_advance_and_releases_room(self):
        booking = self.book()
        self.service.cancel(booking.booking_id)
        bill = self.service.invoice(booking.booking_id)
        self.assertEqual((bill.total, bill.balance, bill.refund), (Decimal("0"), Decimal("0"), Decimal("10000")))
        self.assertEqual(bill.reservation.status, K2703191_BookingStatus.CANCELLED)
        self.assertNotEqual(self.book().booking_id, booking.booking_id)

    def test_exact_24_hour_cancellation_boundary_is_blocked(self):
        booking = self.book()
        self.clock = datetime(2026, 12, 2, 14, tzinfo=COLOMBO)
        with self.assertRaisesRegex(ValueError, "24 hours"):
            self.service.cancel(booking.booking_id)

    def test_one_second_before_boundary_is_allowed(self):
        booking = self.book()
        self.clock = datetime(2026, 12, 2, 13, 59, 59, tzinfo=COLOMBO)
        self.assertEqual(self.service.cancel(booking.booking_id).status, K2703191_BookingStatus.CANCELLED)

    def test_modification_boundary_is_blocked(self):
        booking = self.book()
        self.clock = datetime(2026, 12, 2, 14, tzinfo=COLOMBO)
        with self.assertRaisesRegex(ValueError, "24 hours"):
            self.service.reserve(booking.guest_id, booking.room_id, booking.check_in, booking.check_out,
                                 3, booking_id=booking.booking_id)

    def test_modification_keeps_id_creation_time_and_single_advance(self):
        old = self.book()
        self.clock += timedelta(hours=2)
        new = self.service.reserve(old.guest_id, "R201", old.check_in, old.check_out + timedelta(days=1),
                                   3, booking_id=old.booking_id)
        self.assertEqual((new.booking_id, new.created_at, new.advance), (old.booking_id, old.created_at, Decimal("10000")))
        self.assertEqual(len(self.service.bookings()), 1)

    def test_cancelled_booking_cannot_be_modified_or_cancelled_again(self):
        booking = self.book()
        self.service.cancel(booking.booking_id)
        with self.assertRaisesRegex(ValueError, "cancelled"):
            self.service.cancel(booking.booking_id)
        with self.assertRaisesRegex(ValueError, "cancelled"):
            self.service.reserve(booking.guest_id, booking.room_id, booking.check_in, booking.check_out, 2, booking_id=booking.booking_id)

    def test_room_with_active_booking_cannot_be_deleted_or_reclassified(self):
        self.book()
        with self.assertRaisesRegex(ValueError, "active bookings"):
            self.service.remove_room("R101")
        with self.assertRaisesRegex(ValueError, "active bookings"):
            self.service.save_room("R101", "Deluxe", "Queen", "Available", editing=True)

    def test_invoice_keeps_the_agreed_package_rate(self):
        booking = self.book(end=date(2026, 12, 8))
        different = K2703191_RoomPackage("Standard", Decimal("7000"), False, Decimal("2000"), Decimal("0.2"))
        with patch.object(K2703191_StandardRoom, "package", property(lambda _self: different)):
            bill = self.service.invoice(booking.booking_id)
            self.assertEqual((bill.base, bill.tax), (Decimal("30000"), Decimal("2640")))

    def test_search_by_name_id_and_check_in_and_sort(self):
        later = self.book(start=date(2026, 12, 10), end=date(2026, 12, 11))
        earlier = self.book()
        self.assertEqual([b.booking_id for b in self.service.bookings("TEST")], [earlier.booking_id, later.booking_id])
        self.assertEqual(self.service.bookings(later.booking_id), [later])
        self.assertEqual(self.service.bookings(check_in=earlier.check_in), [earlier])

    def test_all_records_survive_restart(self):
        booking = self.book()
        restarted = K2703191_HotelService(K2703191_HotelStore(self.path), clock=lambda: self.clock)
        self.assertEqual(restarted.get_booking(booking.booking_id), booking)
        self.assertEqual(restarted.invoice(booking.booking_id).to_text(), self.service.invoice(booking.booking_id).to_text())

    def test_failed_save_preserves_disk_and_memory(self):
        before = self.path.read_bytes()
        with patch("smartstay.storage.hotel_store.os.replace", side_effect=PermissionError("Write blocked")):
            with self.assertRaises(K2703191_StorageError):
                self.book()
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.service.bookings(), [])
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])

    def test_corrupt_saved_data_is_not_overwritten(self):
        self.path.write_text("{ broken", encoding="utf-8")
        with self.assertRaises(K2703191_StorageError):
            K2703191_HotelService(K2703191_HotelStore(self.path))
        self.assertEqual(self.path.read_text(), "{ broken")

    def test_legacy_room_inventory_migrates_without_changing_original(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            room = K2703191_StandardRoom("LEGACY", "Double", "Available")
            K2703191_JsonRoomStore(path / "rooms.json").save([room])
            original = (path / "rooms.json").read_bytes()
            migrated = K2703191_HotelService(K2703191_HotelStore(path / "hotel.json"), clock=lambda: self.clock)
            self.assertEqual(migrated.get_room("LEGACY").room_id, "LEGACY")
            migrated.save_guest("N45678", "Migration Guest", "0771234568", "migration@example.test")
            self.assertEqual((path / "rooms.json").read_bytes(), original)
            self.assertTrue((path / "hotel.json").exists())


if __name__ == "__main__":
    unittest.main()
