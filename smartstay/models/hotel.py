"""Validated guest, reservation and invoice domain objects."""

from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from enum import StrEnum
import re


COLOMBO = timezone(timedelta(hours=5, minutes=30), "Asia/Colombo")
ADVANCE = Decimal("10000.00")


def local_now() -> datetime:
    return datetime.now(COLOMBO)


def currency(value: Decimal) -> str:
    return f"LKR {value:,.2f}"


def rounded(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def parse_date(value: str) -> date:
    try:
        parsed = date.fromisoformat(value.strip())
        if parsed.isoformat() != value.strip():
            raise ValueError()
        return parsed
    except (ValueError, AttributeError) as error:
        raise ValueError("Enter dates as YYYY-MM-DD, for example 2026-12-15.") from error


def guest_count(value) -> int:
    if isinstance(value, bool) or not str(value).strip().isdigit():
        raise ValueError("Number of guests must be a positive whole number.")
    count = int(value)
    if count < 1:
        raise ValueError("At least one guest is required.")
    return count


class K2703191_BookingStatus(StrEnum):
    CONFIRMED = "Confirmed"
    CANCELLED = "Cancelled"


@dataclass(frozen=True)
class K2703191_Guest:
    guest_id: str
    document_id: str
    full_name: str
    phone: str
    email: str

    def __post_init__(self) -> None:
        if not re.fullmatch(r"G[0-9]{5,}", self.guest_id):
            raise ValueError("Guest ID is invalid.")
        for field in ("guest_id", "document_id", "full_name", "phone", "email"):
            if not isinstance(getattr(self, field), str):
                raise ValueError("Guest details must be text.")
        document = self.document_id.strip().upper()
        name = " ".join(self.full_name.split())
        phone = self.phone.strip()
        email = self.email.strip().lower()
        if not re.fullmatch(r"[A-Z0-9-]{4,24}", document):
            raise ValueError("NIC/passport must contain 4-24 letters, numbers or hyphens.")
        if len(name) < 2 or len(name) > 100:
            raise ValueError("Full name must contain 2-100 characters.")
        if not re.fullmatch(r"[+()\d\s-]+", phone) or not 7 <= len(re.sub(r"\D", "", phone)) <= 15:
            raise ValueError("Contact number must contain 7-15 digits.")
        if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ValueError("Enter a valid email address.")
        for key, value in (("document_id", document), ("full_name", name), ("phone", phone), ("email", email)):
            object.__setattr__(self, key, value)

    def to_record(self) -> dict:
        return dict(vars(self))


@dataclass(frozen=True)
class K2703191_Reservation:
    booking_id: str
    guest_id: str
    room_id: str
    check_in: date
    check_out: date
    guests: int
    created_at: datetime
    room_type: str
    bed_type: str
    daily_rate: Decimal
    capacity: int
    extra_rate: Decimal
    tax_rate: Decimal
    breakfast: bool
    advance: Decimal = ADVANCE
    status: K2703191_BookingStatus = K2703191_BookingStatus.CONFIRMED

    def __post_init__(self) -> None:
        if type(self.check_in) is not date or type(self.check_out) is not date:
            raise ValueError("Booking dates must be valid calendar dates.")
        if self.check_out <= self.check_in:
            raise ValueError("Check-out must be after check-in.")
        if self.guests != guest_count(self.guests) or type(self.capacity) is not int or self.capacity < 1:
            raise ValueError("Guest count and room capacity must be positive integers.")
        for value in (self.daily_rate, self.extra_rate, self.tax_rate, self.advance):
            if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
                raise ValueError("Saved booking contains an invalid monetary value.")
        if self.tax_rate > 1 or self.advance != ADVANCE:
            raise ValueError("Saved booking contains an invalid tax rate or advance.")
        if self.created_at.tzinfo is None:
            raise ValueError("Booking creation time must include its time zone.")
        object.__setattr__(self, "status", K2703191_BookingStatus(self.status))

    @property
    def nights(self) -> int:
        return (self.check_out - self.check_in).days

    def to_record(self) -> dict:
        result = dict(vars(self))
        for key in ("check_in", "check_out", "created_at"):
            result[key] = result[key].isoformat()
        for key in ("daily_rate", "extra_rate", "tax_rate", "advance"):
            result[key] = str(result[key])
        result["status"] = self.status.value
        return result

    @classmethod
    def from_record(cls, record: dict):
        fields = dict(record)
        for key in ("check_in", "check_out"):
            fields[key] = parse_date(fields[key])
        fields["created_at"] = datetime.fromisoformat(fields["created_at"])
        for key in ("daily_rate", "extra_rate", "tax_rate", "advance"):
            fields[key] = Decimal(fields[key])
        return cls(**fields)


@dataclass(frozen=True)
class K2703191_Invoice:
    reservation: K2703191_Reservation
    guest: K2703191_Guest
    base: Decimal
    extra: Decimal
    discount: Decimal
    tax: Decimal
    total: Decimal
    balance: Decimal
    refund: Decimal

    def to_text(self) -> str:
        booking = self.reservation
        lines = [
            "SMARTSTAY HOTEL", "DETAILED INVOICE", "=" * 62,
            f"Booking ID: {booking.booking_id}    Status: {booking.status.value}",
            f"Guest: {self.guest.full_name}", f"NIC / Passport: {self.guest.document_id}",
            f"Phone: {self.guest.phone}", f"Email: {self.guest.email}", "",
            f"Room: {booking.room_id}    Type: {booking.room_type}",
            f"Bed: {booking.bed_type}    Included capacity: {booking.capacity}",
            f"Daily rate: {currency(booking.daily_rate)}",
            f"Breakfast: {'Included' if booking.breakfast else 'Not included'}",
            f"Check-in: {booking.check_in} at 14:00 (Sri Lanka time)",
            f"Check-out: {booking.check_out}",
            f"Nights: {booking.nights}    Number of guests: {booking.guests}",
            f"Extra guests: {max(booking.guests - booking.capacity, 0)}",
            f"Extra rate: {currency(booking.extra_rate)} per extra guest / night", "",
        ]
        if booking.status == K2703191_BookingStatus.CANCELLED:
            lines += ["Reservation cancelled. No accommodation charges apply.",
                      f"Booking advance received:  {currency(booking.advance)}",
                      f"Advance refundable:         {currency(self.refund)}",
                      f"Final payable:              {currency(self.balance)}"]
        else:
            lines += [
                f"Base room charge:          {currency(self.base)}",
                f"Extra guest charges:       {currency(self.extra)}",
                f"Discount on room charge:  -{currency(self.discount)}",
                f"Tax ({booking.tax_rate:.0%}):                 {currency(self.tax)}",
                f"Total accommodation bill:  {currency(self.total)}",
                f"Booking advance deducted: -{currency(booking.advance)}",
                "-" * 62, f"FINAL PAYABLE:             {currency(self.balance)}",
            ]
            if self.refund:
                lines.append(f"Excess advance refundable: {currency(self.refund)}")
        lines += ["", "Tax applies to the discounted room charge plus extra guest charges.",
                  "The booking advance is a recorded payment; this app does not process payments."]
        return "\n".join(lines)


class K2703191_BillingService:
    @staticmethod
    def calculate(reservation: K2703191_Reservation, guest: K2703191_Guest) -> K2703191_Invoice:
        booking = reservation
        zero = Decimal("0.00")
        if booking.status == K2703191_BookingStatus.CANCELLED:
            return K2703191_Invoice(booking, guest, zero, zero, zero, zero, zero, zero, booking.advance)
        base = rounded(booking.daily_rate * booking.nights)
        extra = rounded(max(booking.guests - booking.capacity, 0) * booking.extra_rate * booking.nights)
        discount = rounded(base * Decimal("0.12")) if booking.nights >= 5 else zero
        tax = rounded((base - discount + extra) * booking.tax_rate)
        total = rounded(base - discount + extra + tax)
        return K2703191_Invoice(booking, guest, base, extra, discount, tax, total,
                       max(total - booking.advance, zero), max(booking.advance - total, zero))
