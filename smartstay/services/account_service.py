"""Authenticate roles and restrict customer operations to the signed-in guest."""

from copy import deepcopy
from dataclasses import replace
import secrets

from smartstay.models.accounts import K2703191_AuthSession, K2703191_Credential, K2703191_CustomerAccount
from smartstay.models.hotel import K2703191_Guest


class K2703191_AccountService:
    def __init__(self, hotel):
        self.hotel = hotel
        self._sessions = {}
        self._dummy = K2703191_Credential.create(secrets.token_urlsafe(24))

    @staticmethod
    def validate_password(password, confirmation):
        if not isinstance(password, str) or not 8 <= len(password) <= 128:
            raise ValueError("Use a password containing 8-128 characters.")
        if password != confirmation:
            raise ValueError("The passwords do not match.")

    def admin_is_configured(self):
        return self.hotel._state.admin_credential is not None

    def _session(self, role, guest_id=None):
        session = K2703191_AuthSession(role, guest_id, secrets.token_urlsafe(32))
        self._sessions[session.token] = session
        return session

    def require(self, session, role):
        if not isinstance(session, K2703191_AuthSession) or self._sessions.get(session.token) != session or session.role != role:
            raise ValueError("Please sign in again to continue.")
        return session

    def sign_out(self, session):
        if isinstance(session, K2703191_AuthSession):
            self._sessions.pop(session.token, None)

    def setup_admin(self, password, confirmation):
        if self.admin_is_configured():
            raise ValueError("Administrator access is already configured. Please sign in.")
        self.validate_password(password, confirmation)
        state = deepcopy(self.hotel._state)
        state.admin_credential = K2703191_Credential.create(password)
        self.hotel._commit(state)
        return self._session("admin")

    def login_admin(self, password):
        credential = self.hotel._state.admin_credential
        if credential is None or not credential.verify(password):
            raise ValueError("The administrator password is incorrect.")
        return self._session("admin")

    def login_customer(self, email, password):
        email = email.strip().lower()
        account = next((item for item in self.hotel._state.customer_accounts.values() if item.email == email), None)
        credential = account.credential if account else self._dummy
        correct = credential.verify(password)
        if account is None or not correct:
            raise ValueError("The email or password is incorrect.")
        return self._session("customer", account.guest_id)

    def register_customer(self, document_id, full_name, phone, email, password, confirmation):
        self.validate_password(password, confirmation)
        identifier = self.hotel._next_id("G", self.hotel._state.guests)
        guest = K2703191_Guest(identifier, document_id, full_name, phone, email)
        if any(existing.document_id == guest.document_id for existing in self.hotel._state.guests.values()):
            raise ValueError("This NIC/passport is already registered. Sign in or ask Admin to enable customer access.")
        if any(account.email == guest.email for account in self.hotel._state.customer_accounts.values()):
            raise ValueError("This email is already registered. Please sign in.")
        credential = K2703191_Credential.create(password)
        state = deepcopy(self.hotel._state)
        state.guests[identifier] = guest
        state.customer_accounts[identifier] = K2703191_CustomerAccount(identifier, guest.email, credential)
        self.hotel._commit(state)
        return self._session("customer", identifier)

    def set_customer_access(self, admin_session, guest_id, password, confirmation):
        self.require(admin_session, "admin")
        self.validate_password(password, confirmation)
        guest = self.hotel.get_guest(guest_id)
        if any(account.email == guest.email and account.guest_id != guest_id
               for account in self.hotel._state.customer_accounts.values()):
            raise ValueError("This email is already used by another customer account.")
        state = deepcopy(self.hotel._state)
        state.customer_accounts[guest_id] = K2703191_CustomerAccount(guest_id, guest.email,
                                                                  K2703191_Credential.create(password))
        self.hotel._commit(state)
        for token, session in list(self._sessions.items()):
            if session.role == "customer" and session.guest_id == guest_id:
                del self._sessions[token]

    def customer_service(self, session):
        self.require(session, "customer")
        return K2703191_CustomerService(self, session)

    def change_customer_password(self, session, current, password, confirmation):
        self.require(session, "customer")
        account = self.hotel._state.customer_accounts[session.guest_id]
        if not account.credential.verify(current):
            raise ValueError("Your current password is incorrect.")
        self.validate_password(password, confirmation)
        state = deepcopy(self.hotel._state)
        state.customer_accounts[session.guest_id] = replace(account, credential=K2703191_Credential.create(password))
        self.hotel._commit(state)


class K2703191_CustomerService:
    """A customer-facing service; every record operation checks ownership."""

    def __init__(self, accounts, session):
        self._accounts, self._session = accounts, session
        self._hotel = accounts.hotel

    @property
    def guest_id(self):
        return self._accounts.require(self._session, "customer").guest_id

    def now(self):
        self.guest_id
        return self._hotel.now()

    def profile(self):
        return self._hotel.get_guest(self.guest_id)

    def guests(self, query=""):
        return [self.profile()]

    def get_guest(self, guest_id):
        if guest_id != self.guest_id:
            raise ValueError("You can only access your own customer profile.")
        return self.profile()

    def available_rooms(self, check_in, check_out, room_type="All types", exclude_booking=None):
        self.guest_id
        if exclude_booking:
            self.get_booking(exclude_booking)
        return self._hotel.available_rooms(check_in, check_out, room_type, exclude_booking)

    def get_booking(self, booking_id):
        guest_id = self.guest_id
        booking = self._hotel.get_booking(booking_id)
        if booking.guest_id != guest_id:
            raise ValueError("This reservation is not available in your account.")
        return booking

    def bookings(self, query="", check_in=None, include_cancelled=True):
        guest_id = self.guest_id
        return [booking for booking in self._hotel.bookings(query, check_in, include_cancelled)
                if booking.guest_id == guest_id]

    def quote(self, guest_id, room_id, check_in, check_out, guests, existing=None):
        self.get_guest(guest_id)
        if existing:
            existing = self.get_booking(existing.booking_id)
        return self._hotel.quote(guest_id, room_id, check_in, check_out, guests, existing)

    def reserve(self, guest_id, room_id, check_in, check_out, guests, advance_received=False, booking_id=None):
        self.get_guest(guest_id)
        if booking_id:
            self.get_booking(booking_id)
        return self._hotel.reserve(guest_id, room_id, check_in, check_out, guests, advance_received, booking_id)

    def invoice(self, booking_id):
        self.get_booking(booking_id)
        return self._hotel.invoice(booking_id)

    def cancel(self, booking_id):
        self.get_booking(booking_id)
        return self._hotel.cancel(booking_id)

    def save_profile(self, full_name, phone, email):
        guest = self.profile()
        return self._hotel.save_guest(guest.document_id, full_name, phone, email, guest_id=guest.guest_id)
