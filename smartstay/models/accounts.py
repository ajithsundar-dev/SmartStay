"""Password credentials, customer accounts and short-lived app sessions."""

from dataclasses import dataclass, field
import hashlib
import hmac
import re
import secrets


@dataclass(frozen=True)
class K2703191_Credential:
    salt_hex: str = field(repr=False)
    hash_hex: str = field(repr=False)
    iterations: int = 600_000

    def __post_init__(self):
        if not re.fullmatch(r"[0-9a-f]{32}", self.salt_hex) or not re.fullmatch(r"[0-9a-f]{64}", self.hash_hex):
            raise ValueError("Saved password credential is invalid.")
        if type(self.iterations) is not int or not 100_000 <= self.iterations <= 2_000_000:
            raise ValueError("Saved password work factor is invalid.")

    @classmethod
    def create(cls, password: str):
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 600_000)
        return cls(salt.hex(), digest.hex())

    def verify(self, password: str) -> bool:
        if not isinstance(password, str) or len(password) > 128:
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(self.salt_hex), self.iterations)
        return hmac.compare_digest(digest.hex(), self.hash_hex)

    def to_record(self):
        return dict(vars(self))


@dataclass(frozen=True)
class K2703191_CustomerAccount:
    guest_id: str
    email: str
    credential: K2703191_Credential = field(repr=False)

    def to_record(self):
        return {"guest_id": self.guest_id, "email": self.email, "credential": self.credential.to_record()}

    @classmethod
    def from_record(cls, record):
        return cls(record["guest_id"], record["email"], K2703191_Credential(**record["credential"]))


@dataclass(frozen=True)
class K2703191_AuthSession:
    role: str
    guest_id: str | None
    token: str = field(repr=False)
