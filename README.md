# VerifiCert

**A Certificate Issuance and Duplicate Prevention System for School Organizations**

VerifiCert helps school organizations track event attendance, decide who is eligible for a certificate, issue certificates with unique numbers, and block duplicate issuance. It replaces manual spreadsheets and paper logs with one system that records every release.

## Tech Stack

- Python and Django (full stack, Django templates for the frontend)
- PostgreSQL hosted on Supabase (no SQLite)
- HTML and CSS (inline in `templates/base.html`)

## User Roles

| Role | What they do |
|---|---|
| **Organization Officer (Admin)** | Manages events and participants, registers participants to events, issues certificates, updates claim status, voids certificates |
| **Event Coordinator** | Views assigned events and marks attendance (this determines eligibility) |
| **Faculty Adviser** | Views the issuance list and certificate details (read-only) |

Students and guest participants do not log in. They are records managed by officers.

## Features

### Account Feature (Project Development 1)

- Registration with validation, hashed passwords, and success/error messages
- Login and logout, with protected pages that redirect to the login page
- Role-based dashboards (users cannot open another role's dashboard by URL)
- User profile (view and edit own profile, including photo)

### Core Feature: Certificate Issuance with Duplicate Prevention (Project Development 2)

The main purpose of the system: issue certificates only to eligible participants, and never twice to the same person for the same event.

**Flow:**

1. The Officer creates an event and assigns a coordinator.
2. The Officer adds participants and registers them to the event.
3. The Coordinator marks attendance, which makes participants eligible.
4. The Officer issues a certificate from the eligible list. A unique certificate number is generated (format `VC-<year>-<event id>-<registration id>`).
5. The Officer updates the claim status (Unclaimed / Claimed) or voids an unclaimed certificate.
6. The Adviser views and filters the issuance list.

**Duplicate prevention (two layers):**

- **Application level:** the view checks whether the registration already has a certificate and shows an error message.
- **Database level:** `Certificate.registration` is a `OneToOneField`, and `certificate_number` is unique, so PostgreSQL rejects a second certificate even if the application check is bypassed.

**Other business rules:**

- A certificate can only be issued if attendance was recorded.
- Attendance is locked once a certificate is issued.
- A claimed certificate cannot be voided.
- A participant cannot be registered twice to the same event.
- Students must have a student ID, and participant emails must be unique.

**Models:** `Event`, `Participant`, `Registration`, `Certificate` (see `certificates/models.py`).

## Project Structure

```
accounts/        Custom user model, registration, login, profile, dashboards
certificates/    Events, participants, registrations, attendance, certificates
templates/       Base layout and all HTML templates
verificert/      Project settings and root URLs
docs/            Reports (PD2 completion report)
```

## Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/moonbyulsimp/VerifiCert-Sudueste-PreciousDianne-G8.git
cd VerifiCert-Sudueste-PreciousDianne-G8
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # Mac/Linux
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Create the `.env` file

Create a file named `.env` in the project root (next to `manage.py`). Get the values from your Supabase project: **Connect > Direct > Session pooler**.

```
SECRET_KEY=your-long-random-secret-key
DEBUG=True
DB_NAME=postgres
DB_USER=postgres.<your-project-ref>
DB_PASSWORD=your-database-password
DB_HOST=<your-pooler-host>.pooler.supabase.com
DB_PORT=5432
```

`.env` is listed in `.gitignore` and must never be committed.

### 5. Apply migrations

```bash
python manage.py migrate
```

### 6. Create an admin account

```bash
python manage.py createsuperuser
```

Then log in at `/admin/`, open your user under **Custom users**, and set **Role** to **Organization Officer (Admin)**.

### 7. Run the server

```bash
python manage.py runserver
```

Open `http://127.0.0.1:8000/login/`.

## Branching Strategy

- `main`: stable code only, no direct commits
- `develop`: integration branch, created from `main`
- `feature/<name>`: one branch per feature, created from `develop`

Workflow: feature branch, Pull Request into `develop`, then a Pull Request from `develop` into `main` when the increment is done. Merged feature branches are not deleted.

## Test Accounts

Test accounts for each role are listed in the PD2 report inside the `docs/` folder.

## Running the Tests

Activate the virtual environment, then run:

```bash
python manage.py test
```

Django creates a temporary test database on the configured PostgreSQL/Supabase server an

## Author

Sudueste, Precious Dianne, Section G8
