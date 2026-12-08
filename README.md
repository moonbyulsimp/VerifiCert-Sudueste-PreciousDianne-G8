# VerifiCert

**A Certificate Issuance and Duplicate Prevention System for School Organizations**

VerifiCert helps school organizations track event attendance, decide who is eligible for a certificate, issue certificates with unique numbers, and block duplicate issuance. It replaces manual spreadsheets and paper logs with one system that records every release.

## Deployment Link

**Live site:** https://verificert-sudueste-preciousdianne-g8.onrender.com

**GitHub repository:** https://github.com/moonbyulsimp/VerifiCert-Sudueste-PreciousDianne-G8

> The site runs on Render's free plan, so it sleeps when unused. The first load after a while can take up to a minute.

## Tech Stack

- Python and Django (full stack, Django templates for the frontend)
- PostgreSQL hosted on Supabase (no SQLite)
- HTML and CSS (`static/css/styles.css`)
- Deployment: Render (web service), Gunicorn (production server), WhiteNoise (static files)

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

### Hardening (Project Development 3)

- Server-side validation on all forms (events, participants, registrations, profile photo)
- Model constraints and validators enforced at the database level
- Atomic certificate issuance, so a failed step does not leave half-saved data
- Safe parsing of IDs in URLs and date rules for events
- Custom 404, 403 and 500 error pages
- Confirmation page before removing a registration
- Automated tests for issuance, validation and access control

### Deployment (Project Development 4)

- Deployed on Render from the `main` branch, connected to a hosted Supabase PostgreSQL database
- `DEBUG = False` in production, with secrets stored as environment variables
- Static files served with WhiteNoise, app served with Gunicorn

## Project Structure

```
accounts/        Custom user model, registration, login, profile, dashboards
certificates/    Events, participants, registrations, attendance, certificates
templates/       Base layout and all HTML templates
verificert/      Project settings and root URLs
docs/            Reports (PD2, PD3) and the Final SDD (VerifiCert-Sudueste-PreciousDianne-G8-SDD.pdf)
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

## Deployment Steps

These are the steps followed to deploy VerifiCert on Render.

### 1. Production settings

On the branch `deploy/production-settings` (created from `develop`):

- Added `gunicorn` and `whitenoise` to `requirements.txt`.
- In `verificert/settings.py`:
  - `SECRET_KEY` and database credentials are read from environment variables.
  - `DEBUG` is `False` unless the `DEBUG` environment variable is exactly `True`.
  - Render's domain (`RENDER_EXTERNAL_HOSTNAME`) is added to `ALLOWED_HOSTS`, and `CSRF_TRUSTED_ORIGINS` is built from it with `https://`.
  - `SECURE_PROXY_SSL_HEADER` is set because Render serves the site over HTTPS through a proxy.
  - Added `WhiteNoiseMiddleware` right after `SecurityMiddleware`.
  - Set `STATIC_ROOT = BASE_DIR / 'staticfiles'` and used WhiteNoise's compressed static file storage.
- Added `staticfiles/` to `.gitignore`.
- Tested locally with `collectstatic` and `runserver`, then merged: `deploy/production-settings` → `develop` → `main` through Pull Requests.

### 2. Render web service

1. Signed in to Render with GitHub and created a **New Web Service** from this repository.
2. Settings used:
   - **Branch:** `main`
   - **Runtime:** Python 3
   - **Build Command:**
     ```
     pip install -r requirements.txt && python manage.py collectstatic --no-input && python manage.py migrate
     ```
   - **Start Command:**
     ```
     gunicorn verificert.wsgi:application
     ```
   - **Instance type:** Free

### 3. Environment variables (set on Render, not in the code)

| Key | Value |
|---|---|
| `SECRET_KEY` | a new random secret key (different from the local one) |
| `DEBUG` | `False` |
| `DB_NAME` | Supabase database name |
| `DB_USER` | Supabase session pooler user (`postgres.<project-ref>`) |
| `DB_PASSWORD` | Supabase database password |
| `DB_HOST` | Supabase session pooler host (`*.pooler.supabase.com`) |
| `DB_PORT` | `5432` |
| `PYTHON_VERSION` | `3.13.0` |

### 4. Database, accounts and checks

- Migrations run on every deploy through the build command, so the hosted Supabase database is always up to date.
- One test account per role was created and set up with the correct role in `/admin/`.
- Sample events, participants, attendance and certificates were added to demonstrate the core feature.
- Checked in a private window: login for each role, certificate issuance and duplicate prevention, CSS and images loading, and the custom 404 page on an invalid URL.

## Branching Strategy

- `main`: stable code only, no direct commits
- `develop`: integration branch, created from `main`
- `feature/<name>`: one branch per feature, created from `develop`
- `deploy/<task>`: deployment work (e.g. `deploy/production-settings`), created from `develop`
- `fix/<issue>`: bug fixes, created from `develop`

Workflow: work branch, Pull Request into `develop`, then a Pull Request from `develop` into `main` when the increment is done. Merged feature branches are not deleted.

## Test Accounts

Use these on the live site. These are test passwords only.

| Role | Username | Password |
|---|---|---|
| Organization Officer (Admin) | `officer` | `Test1234$` |
| Event Coordinator | `coordinator` | `Test1234$` |
| Faculty Adviser | `adviser` | `Test1234$` |

The live database has sample events, participants, attendance records and issued certificates so the core feature can be tested right away.

## Running the Tests

Activate the virtual environment, then run:

```bash
python manage.py test
```

Django creates a temporary test database on the configured PostgreSQL/Supabase server and deletes it when the tests finish.

## Author

Sudueste, Precious Dianne, Section G8
