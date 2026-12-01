"""Transactional persistence for the complete hotel state."""

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import tempfile

from smartstay.models.hotel import K2703191_Guest, K2703191_Reservation
from smartstay.models.accounts import K2703191_Credential, K2703191_CustomerAccount
from smartstay.models.room import K2703191_Room, create_room
from smartstay.storage.json_store import K2703191_JsonRoomStore, K2703191_StorageError


@dataclass
class K2703191_HotelState:
    rooms: dict[str, K2703191_Room] = field(default_factory=dict)
    guests: dict[str, K2703191_Guest] = field(default_factory=dict)
    reservations: dict[str, K2703191_Reservation] = field(default_factory=dict)
    customer_accounts: dict[str, K2703191_CustomerAccount] = field(default_factory=dict)
    admin_credential: K2703191_Credential | None = None


class K2703191_HotelStore:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def load(self) -> K2703191_HotelState:
        if not self.path.exists():
            # Preserve the starter inventory when upgrading; leave its file untouched.
            legacy = K2703191_JsonRoomStore(self.path.with_name("rooms.json")).load()
            return K2703191_HotelState(rooms={room.room_id: room for room in legacy})
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict) or payload.get("schema_version") not in (2, 3):
                raise ValueError("Unsupported hotel data format.")
            for key in ("rooms", "guests", "reservations"):
                if not isinstance(payload.get(key), list):
                    raise ValueError(f"Missing or invalid {key} list.")
            rooms = [create_room(r["room_type"], r["room_id"], r["bed_type"], r["status"]) for r in payload["rooms"]]
            guests = [K2703191_Guest(**r) for r in payload["guests"]]
            bookings = [K2703191_Reservation.from_record(r) for r in payload["reservations"]]
            state = K2703191_HotelState({r.room_id: r for r in rooms}, {g.guest_id: g for g in guests},
                               {b.booking_id: b for b in bookings})
            accounts = payload.get("customer_accounts", [])
            if not isinstance(accounts, list):
                raise ValueError("Invalid customer account list.")
            for record in accounts:
                account = K2703191_CustomerAccount.from_record(record)
                if account.guest_id not in state.guests or account.guest_id in state.customer_accounts:
                    raise ValueError("Customer account refers to an invalid or duplicate guest.")
                if account.email != state.guests[account.guest_id].email:
                    raise ValueError("Customer account email does not match its guest profile.")
                state.customer_accounts[account.guest_id] = account
            emails = [account.email for account in state.customer_accounts.values()]
            if len(emails) != len(set(emails)):
                raise ValueError("Duplicate customer login emails were found.")
            if payload.get("admin_credential") is not None:
                state.admin_credential = K2703191_Credential(**payload["admin_credential"])
            if any(len(items) != len(records) for items, records in (
                (state.rooms, rooms), (state.guests, guests), (state.reservations, bookings)
            )):
                raise ValueError("Duplicate record identifiers were found.")
            documents = [guest.document_id for guest in guests]
            if len(documents) != len(set(documents)):
                raise ValueError("Duplicate guest documents were found.")
            if any(booking.guest_id not in state.guests for booking in bookings):
                raise ValueError("A reservation refers to a missing guest.")
            return state
        except (OSError, UnicodeError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError) as error:
            raise K2703191_StorageError(f"Hotel data could not be read: {error}\nThe saved file has not been changed.") from error

    def save(self, state: K2703191_HotelState) -> None:
        temporary = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "schema_version": 3,
                "rooms": [room.to_record() for room in state.rooms.values()],
                "guests": [guest.to_record() for guest in state.guests.values()],
                "reservations": [booking.to_record() for booking in state.reservations.values()],
                "customer_accounts": [account.to_record() for account in state.customer_accounts.values()],
                "admin_credential": state.admin_credential.to_record() if state.admin_credential else None,
            }
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent,
                                             prefix="hotel-", suffix=".tmp", delete=False) as handle:
                temporary = Path(handle.name)
                json.dump(payload, handle, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        except OSError as error:
            raise K2703191_StorageError(f"Changes could not be saved: {error}") from error
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
