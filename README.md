# 📱 QR Code Student Attendance System

**CSE 350 - Introduction to Software Engineering (Semester Project)**
*A web-based attendance app using class QR codes, configurable session times, location checks, and instructor reports.*

**Team Members:**
* **Brandon Cleveland** | Database Engineer
* **Tey Adamah** | Software Engineer
* **Joshua Messe** | HTML Developer
* **Devin Tooley** | UI/UX Designer

---

## 📖 Project Overview

The system provides a scan-first attendance workflow:

1. **Configure:** An instructor signs in and creates a class session with a time window and classroom GPS location.
2. **Display:** The app generates a QR code containing the active session URL.
3. **Check in:** A student scans the QR code with a phone camera, enters their name and 8-digit student ID, and shares their current location.
4. **Validate:** The backend checks that the QR token is active, the check-in is within the configured local time window and location radius, and the student has not already checked in.
5. **Report:** The instructor dashboard shows attendance and can export a CSV report.

Student names and IDs are entered for attendance identification; they are not verified identity credentials.

### ✨ Implemented Features

* **FR1-FR6:** QR-based check-in, student information, time/location checks, duplicate prevention, and attendance recording.
* **FR7:** Instructor dashboard with attendance data that refreshes every three seconds, plus paginated, date-filterable attendance history.
* **FR8:** CSV export for the active session, one owned session, or filtered attendance history.
* **NFR4:** A database unique constraint prevents duplicate attendance for the same student/session.
* **Time-zone support:** New sessions store the instructor browser's UTC offset, so time checks work when the server runs in UTC.
* **Check-in timestamps:** Recorded from UTC and displayed as the class session's local time, independent of the database server's timezone.
* **Student details:** Submitted names are trimmed and saved as a snapshot on each attendance record, so later check-ins cannot rewrite older reports.
* **Instructor accounts:** Registration requires a private invitation code; courses and active sessions are scoped to the signed-in instructor.
* **Developer console:** Supports separate per-maintainer email/password hashes, records destructive actions in an audit log, and continues to accept the legacy single-admin configuration.
* **Abuse controls:** Shared MySQL-backed per-IP rate limits protect login, registration, QR scanning, attendance submission, and session creation; request bodies are capped at 64 KB.
* **Readiness:** `/health` checks application-to-database connectivity without revealing connection details.
* **Request protections:** Passwords are hashed, state-changing instructor/admin forms require CSRF tokens, QR expiry is enforced, and dashboard data is rendered as text rather than HTML.

---

## 🏗️ Architecture

`Student/Instructor Browser` → `Flask Application` → `MySQL Database`

* **Backend:** Python, Flask, MySQL Connector, Werkzeug password hashing.
* **Application structure:** `app.py` remains the `app:app` deployment entry point; application setup, shared helpers, database access, and public/instructor/developer routes live in focused `attendance_app` modules.
* **Behavior:** Existing page paths, API URLs, and user workflows are preserved by the refactor.
* **Frontend:** HTML, CSS, JavaScript, and browser geolocation.
* **QR codes:** Generated server-side from the active QR token and current site URL. Students scan using their phone's camera; the app does not currently have an in-page camera scanner.
* **Local server:** Flask development server on port `5000`.
* **Online server:** Gunicorn on Render, served over HTTPS.

---

## 📂 Repository Directory Tree

```text
CSE_350_FinalProj/
│
├── app.py                         # Compatible app:app entry point and local runner
├── attendance_app/
│   ├── __init__.py                # Flask app factory, configuration, and CSRF protection
│   ├── database.py                # MySQL connection
│   ├── developer_auth.py          # Individual developer credentials and rotation checks
│   ├── security.py                # Shared authentication and validation helpers
│   ├── routes/
│   │   ├── public.py              # Student QR scan and attendance submission
│   │   ├── instructor.py          # Instructor account, sessions, reports, and export
│   │   ├── developer.py           # Separate developer console and audit history
│   │   └── health.py              # Database readiness check
│   └── rate_limits.py             # Shared request throttling
├── Procfile                       # Gunicorn start command for Render
├── requirements.txt               # Python dependencies
├── .env                           # Local settings; create locally, not committed
├── .gitignore                     # Ignores credentials, caches, and virtualenvs
├── README.md                      # Setup, demo, deployment, and usage guide
├── Updates.md                     # Version 1.2.0 release notes and history
├── TESTING.md                     # Manual and automated test documentation
├── BUILD_LOG.pdf                  # Detailed implementation/troubleshooting history
├── BUILD_LOG.md                   # Editable source for the PDF build log
├── test_app.py                    # Pytest endpoint and attendance validation tests
│
├── database/
│   ├── schema.sql                 # Fresh MySQL schema and indexes
│   ├── migrate_local_schema.sql   # One-time upgrade for older local databases
│   ├── disable_demo_instructor.sql # Disables the old seeded account and password
│   ├── add_attendance_name_snapshot.sql # Backfills names into attendance records
│   ├── add_session_timezone_offset.sql # One-time timezone-column migration
│   ├── add_rate_limits_and_audit.sql # One-time operational/security migration
│   ├── OPERATIONS.md              # Backup, restore, monitoring, and recovery runbook
│   ├── queries.sql                # Example/reporting queries
│   ├── README.md                  # Database setup and schema details
│   ├── QR_Attendance_ER_Model.mwb # MySQL Workbench model
│   └── QR_Attendance_ER_Diagram.pdf
│
└── templates/
    ├── index.html                 # QR-token landing and validation page
    ├── instructor-login.html      # Instructor login and registration forms
    ├── dashboard.html             # Attendance dashboard and CSV link
    ├── attendance-history.html    # Filterable, paginated instructor history
    ├── setup.html                 # Class session configuration
    ├── display-qr.html            # Active session QR display
    ├── student-info.html          # Student attendance form
    ├── dev-login.html             # Separate developer administrator login
    └── dev.html                   # Authenticated developer console
```

---

## 🚀 Local Setup

### 1. Create the database

Start your local MySQL server. In MySQL Workbench, connect to it and run `database/schema.sql` to create the database and tables. No demo instructor or attendance records are seeded.

### 2. Configure local environment

Create a `.env` file in the project root:

```text
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_local_mysql_password
DB_NAME=qr_attendance
SECRET_KEY=replace-with-a-random-local-secret
# Generate a long random code and privately share it only with approved instructors.
INSTRUCTOR_INVITE_CODE=replace-with-a-long-random-invitation-code
# Optional: unique developer identities (JSON email-to-hash map).
DEV_ADMIN_ACCOUNTS={"admin@example.edu":"replace-with-werkzeug-password-hash"}
```

Keep `.env` private; it is ignored by Git. **Never copy database passwords or `SECRET_KEY` into source control.**

Generate a long random invitation code locally with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Put the result in `INSTRUCTOR_INVITE_CODE`, restart the app, and share it only with approved instructors through a private channel. Do not put the generated code in this README or commit it.

For an existing database, do not rerun `schema.sql`. Back up the database, select the intended schema, and run `database/add_rate_limits_and_audit.sql` once before deploying this version. It creates rate-limit/audit tables and reporting indexes. Check existing index names before running the migration; do not run it twice. Existing databases that still need earlier migrations must apply those separately. To disable the legacy sample instructor while retaining its course/session history, select the intended schema (`qr_attendance` locally or `defaultdb` on Render) and run `database/disable_demo_instructor.sql` once.

Before deploying this version to an existing database, apply `database/add_attendance_name_snapshot.sql` once if the attendance name columns are missing. It backfills old attendance names and allows the legacy student-name columns to be null; do not apply it to a fresh schema or run it twice.

New check-in times and session dates use UTC as their source and the instructor's saved local UTC offset. Existing attendance timestamps are not automatically rewritten: their original database timezone is not reliably recorded, so shifting them could make historical data less accurate. Review the database timezone and records before any one-time historical correction.

### 3. Install the Python packages

Open a terminal in the project folder and run:

```powershell
pip install -r requirements.txt
```

### 4. Start the application

In the same terminal and project folder, run:

```powershell
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). To use a phone on the same Wi-Fi for local network testing, open the app on the computer with its LAN IP (for example `http://192.168.1.158:5000`) **before** creating a session; then the QR code will contain that address. The Flask server listens on `0.0.0.0`. Windows Firewall and Wi-Fi client isolation may still block phone-to-computer connections.

> **GPS note:** Browser geolocation requires a secure context. `localhost` works for local testing on that computer; a LAN IP over plain HTTP usually cannot use GPS. Use the Render HTTPS site to test check-in GPS from a phone.

---

## 🎮 How to Demo Locally

1. **Start the app** and open `http://127.0.0.1:5000`.
2. **Create an instructor account** using an invitation code from the project maintainer, then use it to sign in on later visits.
3. **Configure a session:** Choose the start/end times, set the classroom name and radius, then select **Capture My Current Location**. Submit the form to create the session.
4. **Display the QR code:** The app opens the active QR display page. A student can scan it using the phone's built-in camera. For a local phone demo, first open the instructor site using the computer's LAN IP and create a fresh session from there.
5. **Complete check-in:** Open the QR URL, enter the student's first name, last name, and 8-digit ID, and allow location access. The current time must be inside the configured session window and the phone must be within the allowed radius.
6. **Check attendance:** Return to the instructor dashboard; it refreshes automatically. A repeated check-in for the same student ID/session is rejected. The submitted name is saved with that attendance record.
7. **Export the report:** Select **Download CSV Report** on the dashboard.
8. **Use the developer console if you are an authorized maintainer:** Follow the team instructions below. Do not use its reset/end-session controls on a live class without the team's approval.

### 🛠️ Team Developer Console

The developer console is separate from instructor accounts and is intended for authorized project maintainers—not students or instructors using the attendance service.

* **On the live service:** Open `https://qr-code-attendance-sys.onrender.com/dev/login` and sign in with the developer credentials provided to you privately by the project maintainer. Do not put credentials in this README, source code, chat messages, or screenshots.
* **In a local environment:** Configure individual maintainer accounts in `DEV_ADMIN_ACCOUNTS` as a JSON map from email to Werkzeug password hash. The legacy `DEV_ADMIN_EMAIL` plus `DEV_ADMIN_PASSWORD_HASH` pair remains available for a single maintainer. To create a password hash without displaying the password, run:

  ```powershell
  .\venv\Scripts\python.exe -c "from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass('Developer password: ')))"
  ```

  Add each chosen email and generated hash to `.env`, then restart the local app. Never reuse a local test password for the live service.
* **Switching back:** Select **Log Out** in the developer console to end the admin session, then return to the attendance portal. Instructor sign-in and developer sign-in are separate.
* **Use caution:** The console can permanently delete attendance for the currently active session or end its QR session. Confirm which environment you are using before taking either action; on Render, these actions affect the shared live database.

Configure one distinct developer password hash per maintainer. The console records destructive actions with the signed-in email; only the newest 100 actions are shown. The project maintainer distributes invitation codes and live developer credentials privately; do not share them broadly.

### 🧰 Operations and readiness

* Configure `/health` as the hosting platform's health-check path. It returns `200` only when a database query succeeds and the Version 1.2 rate-limit/audit tables are present; otherwise it returns `503`.
* Existing databases require `database/add_rate_limits_and_audit.sql` before the new build starts. The application fails closed on rate-limited actions if that shared rate-limit table is unavailable.
* Rate limits are per source IP and endpoint: instructor/developer login 5 per 15 minutes; registration 5 per hour; QR scans 300 per minute; attendance submissions 180 per minute; session creation 10 per minute. Configure a hosting-provider edge/WAF limit too; application limits do not replace network-level DDoS protection.
* Backups and restore procedures depend on the database provider and must be configured and periodically tested. See [database/OPERATIONS.md](database/OPERATIONS.md).
* Automated tests use mocked DB access except the optional active-QR integration test. Passing local tests does not certify the hosted service; perform the deployment smoke tests in [TESTING.md](TESTING.md).

---

## ☁️ Full Deployment - Version 1.2.0 (Live Service)

**Version 1.2.0 is the release deployed to the public service.** The live service uses the production database and service configuration described below.

### 🧰 Tools Running the Live Version

* **Web hosting:** Render Web Service running the Flask application with Gunicorn.
* **Source and deployed code:** GitHub `ver-1.2.0` branch.
* **Database hosting:** Aiven for MySQL, using the online `defaultdb` database.
* **Public website:** [https://qr-code-attendance-sys.onrender.com](https://qr-code-attendance-sys.onrender.com)
* **Secure connection:** Render provides HTTPS for the website, which supports geolocation requests from phone browsers.
* **Configuration and secrets:** Render supplies the database variables, Flask secret, and private instructor/developer settings through service environment variables.
* **Database migration:** The live `defaultdb` schema includes `RequestRateLimits` and `DeveloperAuditLog` from `database/add_rate_limits_and_audit.sql`.

The live request flow is:

`Instructor/Student Browser` → `Render (Flask + Gunicorn)` → `Aiven MySQL (defaultdb)`

The instructor and developer sign-in systems are separate. Team members obtain private invitation codes and live developer credentials from the project maintainer; credentials must not be added to this README or source code.

### 🎓 How to Use the Live Service

1. **Open the website:** Visit [the public QR Attendance service](https://qr-code-attendance-sys.onrender.com).
2. **Instructor sign-in:** Create or sign in to an instructor account. Registration requires the private invitation code configured in the live Render environment.
3. **Create a session:** Select **Configure New Session**, set the class dates and start/end times, enter the classroom details, and capture the classroom GPS position. Starting a new session deactivates the previous QR session.
4. **Show the QR code:** Keep the active QR page open. Its URL points to the HTTPS live website.
5. **Student check-in:** Students scan the QR with their phone camera, enter their first and last names and 8-digit ID, and allow location access. Check-in must be within the configured session window and classroom radius.
6. **Monitor and export:** The dashboard refreshes automatically and shows attendance for the instructor's active session. Use the history and export controls for paginated, date-filterable reports.

A successful check-in saves the submitted name as a snapshot for that attendance record. Reusing the same ID in the same session is rejected; the ID can check in to a different session.

### 🔐 Live Version 1.2.0 Controls

* Database-backed, per-IP rate limits protect login, registration, QR scanning, attendance submission, and session creation.
* The `/health` endpoint reports database readiness and the required rate-limit/audit tables.
* The developer console uses separately configured maintainer accounts, and restricted actions are written to the developer audit log.
* State-changing forms require CSRF protection, instructor data is scoped by account, and stored/report text is rendered safely.

> **Security notes:** Student-entered names and IDs are not verified against a school directory. Browser GPS coordinates are only a proximity check and are not tamper-proof proof of physical presence.

---

## 🧪 Testing

Run the automated suite from the project root:

```powershell
venv\Scripts\python.exe -m pytest -q
```

See [TESTING.md](TESTING.md) for manual scenarios, test coverage, and database-dependent test notes.

## 📚 Project Documentation

* [Testing documentation](TESTING.md)
* [Current release notes](Updates.md)
* [Technical build log (PDF)](BUILD_LOG.pdf)
* [Editable technical build-log source](BUILD_LOG.md)
* [Database documentation](database/README.md)
