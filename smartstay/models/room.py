"""Room objects and the four packages specified in the coursework brief."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
import re


class K2703191_RoomStatus(StrEnum):
    AVAILABLE = "Available"
    RESERVED = "Reserved"
    MAINTENANCE = "Under Maintenance"


class K2703191_BedType(StrEnum):
    SINGLE = "Single"
    DOUBLE = "Double"
    QUEEN = "Queen"
    KING = "King"


@dataclass(frozen=True)
class K2703191_RoomPackage:
    name: str
    daily_rate: Decimal
    breakfast: bool
    extra_guest_charge: Decimal
    tax_rate: Decimal


class K2703191_Room(ABC):
    """An abstract room with validated details and package-specific pricing."""

    def __init__(self, room_id: str, bed_type: str, status: str) -> None:
        identifier = room_id.strip().upper()
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{0,19}", identifier):
            raise ValueError("Room ID must contain 1-20 letters, numbers or hyphens.")
        self._room_id = identifier
        self._bed_type = K2703191_BedType(bed_type)
        self._status = K2703191_RoomStatus(status)

    @property
    def room_id(self) -> str:
        return self._room_id

    @property
    def bed_type(self) -> K2703191_BedType:
        return self._bed_type

    @property
    def status(self) -> K2703191_RoomStatus:
        return self._status

    @property
    def capacity(self) -> int:
        # The brief does not give capacities; these assumptions are documented.
        return 4 if self.package.name == "Family Suite" else 2

    @property
    @abstractmethod
    def package(self) -> K2703191_RoomPackage:
        """Each room subclass supplies its own package."""

    def to_record(self) -> dict[str, str]:
        return {
            "room_id": self.room_id,
            "room_type": self.package.name,
            "bed_type": self.bed_type.value,
            "status": self.status.value,
        }


class K2703191_StandardRoom(K2703191_Room):
    @property
    def package(self) -> K2703191_RoomPackage:
        return K2703191_RoomPackage("Standard", Decimal("6000"), False, Decimal("1000"), Decimal("0.10"))


class K2703191_DeluxeRoom(K2703191_Room):
    @property
    def package(self) -> K2703191_RoomPackage:
        return K2703191_RoomPackage("Deluxe", Decimal("9000"), True, Decimal("1500"), Decimal("0.12"))


class K2703191_SuiteRoom(K2703191_Room):
    @property
    def package(self) -> K2703191_RoomPackage:
        return K2703191_RoomPackage("Suite", Decimal("14000"), True, Decimal("2000"), Decimal("0.15"))


class K2703191_FamilySuiteRoom(K2703191_Room):
    @property
    def package(self) -> K2703191_RoomPackage:
        return K2703191_RoomPackage("Family Suite", Decimal("18000"), True, Decimal("2500"), Decimal("0.15"))


ROOM_CLASSES: dict[str, type[K2703191_Room]] = {
    "Standard": K2703191_StandardRoom,
    "Deluxe": K2703191_DeluxeRoom,
    "Suite": K2703191_SuiteRoom,
    "Family Suite": K2703191_FamilySuiteRoom,
}


def create_room(room_type: str, room_id: str, bed_type: str, status: str) -> K2703191_Room:
    """Reconstruct the appropriate subclass from a form or stored record."""
    if room_type not in ROOM_CLASSES:
        raise ValueError("Please select a valid room type.")
    return ROOM_CLASSES[room_type](room_id, bed_type, status)
