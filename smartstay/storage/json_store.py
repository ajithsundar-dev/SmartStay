"""Load and atomically save room records without overwriting unreadable data."""

import json
import os
from pathlib import Path
import tempfile

from smartstay.models.room import K2703191_Room, create_room


class K2703191_StorageError(Exception):
    """A saved data file could not be safely loaded or written."""


class K2703191_JsonRoomStore:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def load(self) -> list[K2703191_Room]:
        if not self.path.exists():
            return []
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict) or payload.get("schema_version") != 1:
                raise ValueError("Unsupported room data format.")
            records = payload.get("rooms")
            if not isinstance(records, list):
                raise ValueError("The rooms field must be a list.")
            rooms = []
            for record in records:
                if not isinstance(record, dict):
                    raise ValueError("A room record is not an object.")
                fields = [record.get(key) for key in ("room_type", "room_id", "bed_type", "status")]
                if not all(isinstance(value, str) for value in fields):
                    raise ValueError("A room record has missing or invalid details.")
                rooms.append(create_room(*fields))
            identifiers = [room.room_id for room in rooms]
            if len(identifiers) != len(set(identifiers)):
                raise ValueError("Duplicate room IDs were found in saved data.")
            return rooms
        except (OSError, UnicodeError, ValueError, TypeError) as error:
            raise K2703191_StorageError(
                f"Room data could not be read: {error}\n\n"
                "The existing file has not been changed. Check data/rooms.json before restarting."
            ) from error

    def save(self, rooms: list[K2703191_Room]) -> None:
        temporary_path = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"schema_version": 1, "rooms": [room.to_record() for room in rooms]}
            # Replace only after a complete file has been written successfully.
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.path.parent,
                prefix="rooms-", suffix=".tmp", delete=False,
            ) as handle:
                temporary_path = Path(handle.name)
                json.dump(payload, handle, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_path, self.path)
        except OSError as error:
            raise K2703191_StorageError(f"Rooms could not be saved: {error}") from error
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink(missing_ok=True)
