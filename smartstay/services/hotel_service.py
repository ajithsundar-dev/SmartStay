"""Room, guest and booking workflows, independent of the GUI."""

from copy import deepcopy
from dataclasses import replace
from datetime import date, datetime, time, timedelta

from smartstay.models.hotel import (
    ADVANCE, COLOMBO, K2703191_BillingService, K2703191_BookingStatus, K2703191_Guest, K2703191_Reservation,
    guest_count, local_now,
)
from smartstay.models.room import K2703191_RoomStatus, create_room
from smartstay.storage.hotel_store import K2703191_HotelStore


def merge_sort_reservations(bookings: list[K2703191_Reservation]) -> list[K2703191_Reservation]:
    """Stable merge sort by check-in date, then booking ID: O(n log n)."""
    if len(bookings) <= 1:
        return list(bookings)
    middle = len(bookings) // 2
    left = merge_sort_reservations(bookings[:middle])
    right = merge_sort_reservations(bookings[middle:])
    result, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        if (left[i].check_in, left[i].booking_id) <= (right[j].check_in, right[j].booking_id):
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1
    return result + left[i:] + right[j:]


class K2703191_HotelService:
    def __init__(self, store: K2703191_HotelStore, clock=local_now) -> None:
        self.store = store
        self.clock = clock
        self._state = store.load()

    def now(self) -> datetime:
        value = self.clock()
        return value.replace(tzinfo=COLOMBO) if value.tzinfo is None else value.astimezone(COLOMBO)

    def _commit(self, state) -> None:
        self.store.save(state)
        self._state = state

    @staticmethod
    def _next_id(prefix: str, records: dict) -> str:
        numbers = [int(key[len(prefix):]) for key in records if key.startswith(prefix) and key[len(prefix):].isdigit()]
        return f"{prefix}{max(numbers, default=0) + 1:05d}"

    def rooms(self, query: str = "", status: str = "All statuses") -> list:
        needle = query.strip().casefold()
        return sorted([
            room for room in self._state.rooms.values()
            if (status == "All statuses" or room.status.value == status)
            and (not needle or needle in " ".join((room.room_id, room.package.name, room.bed_type.value)).casefold())
        ], key=lambda room: room.room_id)

    def get_room(self, room_id: str):
        try:
            return self._state.rooms[room_id.strip().upper()]
        except KeyError as error:
            raise ValueError("The selected room does not exist.") from error

    def _future_bookings(self, room_id: str) -> list:
        return [booking for booking in self._state.reservations.values()
                if booking.room_id == room_id and booking.status == K2703191_BookingStatus.CONFIRMED
                and booking.check_out > self.now().date()]

    def save_room(self, room_id: str, room_type: str, bed_type: str, status: str, editing=False):
        room = create_room(room_type, room_id, bed_type, status)
        exists = room.room_id in self._state.rooms
        if exists and not editing:
            raise ValueError("A room with this ID already exists.")
        if editing and not exists:
            raise ValueError("The room no longer exists.")
        if editing and self._future_bookings(room.room_id):
            old = self.get_room(room.room_id)
            if (room.package.name, room.bed_type, room.status) != (old.package.name, old.bed_type, old.status):
                raise ValueError("This room has active bookings. Resolve those bookings before changing its details.")
        state = deepcopy(self._state)
        state.rooms[room.room_id] = room
        self._commit(state)
        return room

    def remove_room(self, room_id: str) -> None:
        room = self.get_room(room_id)
        if room.status == K2703191_RoomStatus.RESERVED or self._future_bookings(room.room_id):
            raise ValueError("A reserved room or a room with active bookings cannot be removed.")
        state = deepcopy(self._state)
        del state.rooms[room.room_id]
        self._commit(state)

    def add_sample_rooms(self) -> None:
        if self._state.rooms:
            raise ValueError("Sample rooms can only be added to an empty inventory.")
        state = deepcopy(self._state)
        for details in (
            ("Standard", "R101", "Single", "Available"),
            ("Standard", "R102", "Double", "Available"),
            ("Deluxe", "R201", "Queen", "Available"),
            ("Deluxe", "R202", "King", "Available"),
            ("Suite", "R301", "King", "Available"),
            ("Family Suite", "R401", "King", "Available"),
        ):
            room = create_room(*details)
            state.rooms[room.room_id] = room
        self._commit(state)

    def guests(self, query="") -> list[K2703191_Guest]:
        needle = query.strip().casefold()
        return sorted([guest for guest in self._state.guests.values()
                       if needle in " ".join((guest.guest_id, guest.full_name, guest.document_id,
                                              guest.phone, guest.email)).casefold()],
                      key=lambda guest: (guest.full_name.casefold(), guest.guest_id))

    def get_guest(self, guest_id: str) -> K2703191_Guest:
        try:
            return self._state.guests[guest_id]
        except KeyError as error:
            raise ValueError("Please select a registered guest.") from error

    def save_guest(self, document_id: str, full_name: str, phone: str, email: str, guest_id=None) -> K2703191_Guest:
        if guest_id is not None:
            self.get_guest(guest_id)
        identifier = guest_id or self._next_id("G", self._state.guests)
        guest = K2703191_Guest(identifier, document_id, full_name, phone, email)
        if any(existing.document_id == guest.document_id and existing.guest_id != identifier
               for existing in self._state.guests.values()):
            raise ValueError("A guest with this NIC/passport is already registered.")
        state = deepcopy(self._state)
        state.guests[identifier] = guest
        if identifier in state.customer_accounts:
            if any(account.email == guest.email and account.guest_id != identifier
                   for account in state.customer_accounts.values()):
                raise ValueError("This email is already used by another customer account.")
            state.customer_accounts[identifier] = replace(state.customer_accounts[identifier], email=guest.email)
        self._commit(state)
        return guest

    def _validate_dates(self, check_in: date, check_out: date, existing=None) -> None:
        if check_out <= check_in:
            raise ValueError("Check-out must be after check-in.")
        if check_in < self.now().date():
            raise ValueError("Check-in cannot be in the past.")
        if (existing is None or check_in != existing.check_in) and check_in < self.now().date() + timedelta(days=2):
            raise ValueError("Reservations must be made at least two calendar days before check-in.")

    def available_rooms(self, check_in: date, check_out: date, room_type="All types", exclude_booking=None) -> list:
        existing = self.get_booking(exclude_booking) if exclude_booking else None
        self._validate_dates(check_in, check_out, existing)
        occupied = {
            booking.room_id for booking in self._state.reservations.values()
            if booking.booking_id != exclude_booking and booking.status == K2703191_BookingStatus.CONFIRMED
            and check_in < booking.check_out and check_out > booking.check_in
        }
        return [room for room in self.rooms()
                if room.status == K2703191_RoomStatus.AVAILABLE and room.room_id not in occupied
                and (room_type == "All types" or room.package.name == room_type)]

    def get_booking(self, booking_id: str) -> K2703191_Reservation:
        try:
            return self._state.reservations[booking_id]
        except KeyError as error:
            raise ValueError("Please select an existing reservation.") from error

    def bookings(self, query="", check_in=None, include_cancelled=True) -> list[K2703191_Reservation]:
        needle = query.strip().casefold()
        records = [booking for booking in self._state.reservations.values()
                   if (include_cancelled or booking.status == K2703191_BookingStatus.CONFIRMED)
                   and (check_in is None or booking.check_in == check_in)
                   and (not needle or needle in booking.booking_id.casefold()
                        or needle in self.get_guest(booking.guest_id).full_name.casefold())]
        return merge_sort_reservations(records)

    def _ensure_change_allowed(self, booking: K2703191_Reservation) -> None:
        if booking.status != K2703191_BookingStatus.CONFIRMED:
            raise ValueError("A cancelled reservation cannot be modified or cancelled again.")
        arrival = datetime.combine(booking.check_in, time(14), tzinfo=COLOMBO)
        if arrival - self.now() <= timedelta(hours=24):
            raise ValueError("Modification and cancellation are blocked at or within 24 hours of check-in.")

    def _proposal(self, guest_id, room_id, check_in, check_out, guests, existing=None) -> K2703191_Reservation:
        self.get_guest(guest_id)
        count = guest_count(guests)
        self._validate_dates(check_in, check_out, existing)
        room = self.get_room(room_id)
        available = self.available_rooms(check_in, check_out, exclude_booking=existing.booking_id if existing else None)
        if room.room_id not in {item.room_id for item in available}:
            raise ValueError("This room is not available for the requested dates.")
        if existing is not None and existing.room_id == room.room_id:
            return replace(existing, guest_id=guest_id, check_in=check_in, check_out=check_out, guests=count)
        package = room.package
        return K2703191_Reservation(
            existing.booking_id if existing else self._next_id("B", self._state.reservations),
            guest_id, room.room_id, check_in, check_out, count,
            existing.created_at if existing else self.now(),
            package.name, room.bed_type.value, package.daily_rate, room.capacity,
            package.extra_guest_charge, package.tax_rate, package.breakfast,
        )

    def quote(self, guest_id, room_id, check_in, check_out, guests, existing=None):
        if existing is not None:
            self._ensure_change_allowed(existing)
        booking = self._proposal(guest_id, room_id, check_in, check_out, guests, existing)
        return K2703191_BillingService.calculate(booking, self.get_guest(guest_id))

    def reserve(self, guest_id, room_id, check_in, check_out, guests, advance_received=False, booking_id=None):
        existing = self.get_booking(booking_id) if booking_id else None
        if existing is not None:
            self._ensure_change_allowed(existing)
        elif not advance_received:
            raise ValueError("Confirm receipt of the LKR 10,000 booking advance before reserving.")
        booking = self._proposal(guest_id, room_id, check_in, check_out, guests, existing)
        state = deepcopy(self._state)
        state.reservations[booking.booking_id] = booking
        self._commit(state)
        return booking

    def cancel(self, booking_id: str) -> K2703191_Reservation:
        booking = self.get_booking(booking_id)
        self._ensure_change_allowed(booking)
        cancelled = replace(booking, status=K2703191_BookingStatus.CANCELLED)
        state = deepcopy(self._state)
        state.reservations[booking_id] = cancelled
        self._commit(state)
        return cancelled

    def invoice(self, booking_id: str):
        booking = self.get_booking(booking_id)
        return K2703191_BillingService.calculate(booking, self.get_guest(booking.guest_id))

    def summary(self) -> dict[str, int]:
        today = self.now().date()
        occupied = {booking.room_id for booking in self._state.reservations.values()
                    if booking.status == K2703191_BookingStatus.CONFIRMED and booking.check_in <= today < booking.check_out}
        return {
            "Total rooms": len(self._state.rooms),
            "Available today": sum(room.status == K2703191_RoomStatus.AVAILABLE and room.room_id not in occupied for room in self.rooms()),
            "Registered guests": len(self._state.guests),
            "Active bookings": sum(booking.status == K2703191_BookingStatus.CONFIRMED and booking.check_out > today
                                   for booking in self._state.reservations.values()),
        }
