# SmartStay Hotel Booking System

SmartStay is a Python desktop hotel-booking application with separate Admin and Customer interfaces. It uses Tkinter for the GUI, object-oriented domain models and local JSON storage.

**Author:** Ajithsundar Manoharan

**Kingston student ID:** K2703191

## Features

- Admin dashboard, room inventory, guest records and reservation management.
- Customer registration, sign-in, room searches, personal reservations and profile management.
- Standard, Deluxe, Suite and Family Suite room packages.
- Date validation and overlapping-reservation checks.
- Itemised invoices with extra-guest charges, discounts, tax, recorded advances and refunds.
- HTML and text invoice export.
- Salted password hashes, role checks and customer-record ownership checks.
- Atomic JSON saving and legacy room-data migration.

All 33 application classes use the `K2703191_` prefix.

## Requirements

- Python 3.14 with Tkinter installed.
- A graphical desktop for the application and GUI tests.
- VS Code is optional. The project uses only Python's standard library.

On Windows, the Python installer can include Tcl/Tk. On Linux, install your distribution's matching Tkinter package if it is not already available.

## Run the demonstration

From the repository folder:

```sh
python app.py --demo
```

The first demonstration launch creates fictional records in `data/demo_hotel.json`.

| Role | Sign-in details |
| --- | --- |
| Admin | Password: `AdminDemo!2026` |
| Customer | Email: `guest@example.test`; password: `GuestDemo!2026` |

These are demonstration credentials. The demo uses a separate data file from the live application.

## Run the live application

```sh
python app.py
```

On first use, choose Admin and create your administrator password. Use **Sample rooms** to populate an empty inventory, or add rooms individually. Customers can then register and make bookings.

Live records are created in `data/hotel.json`. Generated data files and account records are excluded from Git.

Windows launchers are also included: `Start_SmartStay.pyw` opens the live application and `Demo_SmartStay.pyw` opens the demo. They require a working Python file association.

## VS Code

Open this repository folder, install the recommended Python extension and select your Python 3.14 interpreter. The included workspace settings were prepared on Windows; choose the matching local interpreter on another computer.

Run and Debug provides **Run SmartStay** and **Run SmartStay Demo**. Supporting configuration, tests and data folders are hidden in Explorer by the workspace settings, but remain available on disk.

## Project structure

| Path | Responsibility |
| --- | --- |
| `app.py` | Application entry point and object construction |
| `smartstay/models/` | Rooms, guests, reservations, invoices, credentials and sessions |
| `smartstay/services/` | Business rules, account access, ownership checks and searching |
| `smartstay/storage/` | JSON loading, saving and migration |
| `smartstay/ui/` | Admin and Customer screens, dialogs and shared styles |
| `tests/` | Business/account tests and two GUI smoke workflows |
| `.vscode/` | Editor, debugger and extension recommendations |
| `data/` | Generated local records |

## Object-oriented design

`K2703191_Room` is an abstract base class with four concrete room subclasses. Their overridden package properties provide room-specific rates and services. Domain objects validate their own values; services receive collaborators through constructors. `K2703191_CustomerService` provides a customer-facing facade, while `K2703191_RoomServiceAdapter` connects the reusable room interface to the hotel service.

## Tests

Run the 57 business and account tests:

```sh
python -B -m unittest discover -s tests -p "test_*.py" -v
```

Run the two graphical workflows separately:

```sh
python -B tests/gui_smoke.py
python -B tests/roles_gui_smoke.py
```

The GUI test windows open and close automatically. Each script prints `PASS:` after its checks complete. Tests use isolated temporary data.

## Scope

SmartStay is a single-writer local prototype. It records advance payments and refunds; it does not process real payments. It has no shared database or concurrent multi-user transaction mechanism. Guest records are stored in local JSON files, so this prototype should be used with demonstration data for evaluation.

The academic report is maintained separately from this source repository.
