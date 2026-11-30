# CSE 350 | QR Code Attendance System

## Technical Build Log

**Project:** CSE 350 QR Code Student Attendance System  
**Document type:** Implementation, troubleshooting, deployment, and verification record  
**Coverage:** Initial work through November 30, 2026  
**Stack:** Python, Flask, MySQL, HTML, CSS, JavaScript, QR generation, Gunicorn, Render

**Team Members:**
- **Brandon Cleveland** | Database Engineer
- **Tey Adamah** | Software Engineer
- **Joshua Messe** | HTML Developer
- **Devin Tooley** | UI/UX Designer

## 1. Project overview

The application lets an instructor create a timed, location-restricted class session and display a session-specific QR code. A student scans the QR code, submits an 8-digit student ID and name, and shares browser GPS coordinates. The application checks the QR token, session time window, classroom radius, and duplicate attendance before recording the check-in.

Instructors can monitor the active session, browse and filter attendance history, and export CSV reports. Authorized maintainers have a separate developer login and audit trail for restricted administrative actions.

There are two database environments:

- Local development uses Flask and a local MySQL database configured with `.env`.
- Production uses Render with Gunicorn and a separately configured MySQL database.

The local and hosted databases are independent. A migration or test data change in one environment does not automatically occur in the other.

## 2. System architecture

`Student / Instructor Browser -> Flask Application -> MySQL Database`

- `app.py` is the stable Gunicorn and local-run entry point.
- `attendance_app/__init__.py` creates and configures the Flask application.
- `attendance_app/database.py` creates MySQL connections from environment variables.
- `attendance_app/security.py` contains authentication decorators and shared validation helpers.
- `attendance_app/routes/` contains public, instructor, developer, and health endpoints.
- `attendance_app/rate_limits.py` implements shared database-backed request limits.
- `attendance_app/developer_auth.py` validates individual developer credentials and rotation fingerprints.
- `templates/` contains the server-rendered browser interfaces.
- `database/` contains the fresh schema, migrations, queries, and operational documentation.

## 3. Database implementation

The core schema contains instructors, courses, class sessions, QR sessions, students, and attendance records.

Key relationships and constraints are:

- Courses belong to instructors.
- Class sessions belong to courses.
- QR sessions belong to class sessions and contain active and expiry state.
- Attendance belongs to a class session and a student ID.
- `UNIQUE(student_id, session_id)` prevents a repeated check-in for the same student in one session.
- Attendance stores submitted first and last names as a snapshot instead of relying only on mutable student profile fields.

Later migrations support:

- Instructor password hashes and migrated login fields.
- Classroom latitude, longitude, and radius values.
- Session UTC offsets.
- Submitted attendance-name snapshots.
- Shared database rate limits and developer audit entries.
- Reporting indexes and legacy-account cleanup.

Existing databases must be upgraded one migration at a time. `schema.sql` is for a fresh database and should not be reapplied to an existing installation.

## 4. Implementation history

### Phase 1 — Initial database and application

Work began October 23, 2026 with the initial repository. The database model, schema, reporting queries, and ER diagram were added through November 9. The project then gained a Flask backend and browser templates.

The initial workflow supported:

- Instructor login.
- Course and session setup.
- QR token generation and display.
- Student name and ID submission.
- Time-window, GPS-radius, and duplicate validation.
- Attendance saving and CSV export.

### Phase 2 — Dashboard and cloud configuration

The instructor dashboard and CSV export were implemented with active-session reporting. The application was moved from fixed database configuration toward environment variables and prepared for Gunicorn and Render deployment.

The public database debug endpoint was removed. The deployment entry point remained compatible with `app:app`.

### Phase 3 — Time and student-detail corrections

The application initially compared browser-selected class times with the server clock. Since Render uses UTC, the comparison could reject or accept the wrong time window.

The correction records a session's browser UTC offset and converts the current UTC time to the session's local offset before validating it. New sessions and UTC check-in dates use this value. Tests cover standard windows, overnight windows, and date boundaries.

The previous student flow could associate newly entered details with an already existing student row. The application now validates the submitted name and ID, derives the session from the active QR token, and stores the submitted names directly on that attendance record. A duplicate uses the database unique constraint as a final safeguard.

### Phase 4 — Application modularization

The original application was divided into focused modules while preserving URLs and user workflows:

- App factory and CSRF setup.
- Database connection helper.
- Public student routes.
- Instructor account, session, history, and export routes.
- Developer authentication and actions.
- Database health endpoint.
- Shared security and rate-limit logic.

The tests were updated to mock database calls at the route-module boundary instead of depending on an untracked test configuration file.

### Phase 5 — Version 1.2.0 hardening

Version 1.2.0 adds:

- Private, invitation-code-controlled instructor registration.
- Shared MySQL-backed per-IP rate limiting.
- A 64 KB Flask request-body limit.
- Paginated, date-filterable instructor attendance history.
- Instructor-scoped historical CSV export.
- Individual maintainer developer accounts and a legacy single-admin fallback.
- Developer credential fingerprints that invalidate older sessions after credential rotation.
- A developer audit log for destructive session actions.
- `/health` readiness reporting.
- CSV formula-injection neutralization.
- Safe text rendering and CSRF protection for state-changing forms.
- One-time migrations for existing databases and an operations recovery runbook.

## 5. Problems encountered and resolutions

### Missing instructor password column

**Problem:** An older table did not contain `password_hash`, causing MySQL error 1054 or missing-login-hash behavior.

**Resolution:** The fresh schema includes the password hash. Legacy local databases are upgraded through `database/migrate_local_schema.sql`, and login code rejects accounts without a usable hash.

### Local database differed from Render

**Problem:** Local `qr_attendance` and hosted `defaultdb` contained different schemas and accounts.

**Resolution:** The setup was documented to run migrations explicitly against the intended database. Render environment variables and MySQL schema names must correspond to the same database.

### MySQL “no database selected”

**Problem:** MySQL Workbench was connected but no schema had been selected.

**Resolution:** Migration and setup instructions now require selecting `qr_attendance` locally or `defaultdb` in the original Render setup before running SQL. SQL tools do not infer the target schema.

### Missing classroom coordinates

**Problem:** A deployed session table did not have `classroom_lat` or `classroom_lng` columns even though the application inserted them.

**Resolution:** The columns were added to the deployed schema; fresh installations receive them through `schema.sql`.

### Missing timezone offset

**Problem:** A deployed session table could not accept `utc_offset_minutes` after timezone support was added.

**Resolution:** `database/add_session_timezone_offset.sql` adds the column once to an existing database. New sessions capture and persist the browser offset.

### Submitted student details were ignored

**Problem:** An existing student row could cause a later check-in to display stale sample or earlier information.

**Resolution:** Attendance now stores submitted first and last names directly for every record and validates the submitted 8-digit ID.

### QR could point to localhost or a LAN loopback address

**Problem:** `127.0.0.1` and `localhost` refer to the phone itself. A QR generated from such a URL may not reach the instructor computer.

**Resolution:** LAN testing requires opening the app using the computer's reachable LAN address and generating a fresh QR code from that origin. Wi-Fi isolation and firewall rules can still block peer access.

### Browser GPS failed over LAN HTTP

**Problem:** Mobile browsers generally require HTTPS for geolocation, except secure local contexts such as `localhost` on the same device.

**Resolution:** Phone GPS testing uses the Render HTTPS deployment. LAN HTTP testing may open the form but is not suitable for location approval in most phone browsers.

### Environment imports and stale setup instructions

**Problem:** Tests and older README instructions referred to a missing `config.py` workflow after database settings moved to environment variables.

**Resolution:** The app loads `.env` in `app.py`, and tests avoid a required untracked local config module. The setup documentation now describes only `.env` and database migrations.

### Expired QR tokens

**Resolution:** Both QR scan and attendance submission now check `is_active = TRUE` and `expires_at > NOW()`.

### Developer console protection

**Resolution:** Developer pages and APIs use separate developer authentication, and destructive actions require a configured maintainer credential. Legacy instructor sessions cannot be used to authenticate developer routes.

## 6. Security and validation summary

- Werkzeug hashes instructor and developer passwords.
- Instructor, registration, and developer forms require CSRF validation; public student JSON endpoints are exempt for the explicit scan and check-in endpoints.
- Session cookies are HTTP-only and SameSite Lax. They are secure when running in the Render environment.
- Instructor and developer sessions are separate.
- Dashboard and history data are scoped to the signed-in instructor.
- Cross-instructor session export is rejected.
- Student text is length-limited and attendance names are stored as snapshots.
- CSV values beginning with formula characters are neutralized.
- Request bodies are limited to 64 KB.
- Rate-limit state is stored in the shared MySQL database and fails closed when unavailable.
- `/health` does not expose database connection details.

## 7. Deployment record

The `Procfile` starts Gunicorn. Render supplies the process port and production environment variables. In the original live setup:

- Web host: Render Web Service.
- Application: Flask and Gunicorn.
- Database: separate Aiven MySQL `defaultdb` database.
- Public origin: `https://qr-code-attendance-sys.onrender.com`.
- Render provides HTTPS, which is needed for secure phone geolocation behavior.

The repository code is Version 1.2.0; public availability must be confirmed after deployment and migration. The README distinguishes repository features from features already running on a deployed service.

Before production deployment:

1. Back up the target database.
2. Select the exact target schema.
3. Apply required migrations once.
4. Configure `SECRET_KEY` and `INSTRUCTOR_INVITE_CODE`.
5. Configure individual developer credentials privately.
6. Configure `/health` as the readiness path.
7. Verify database access and required tables.
8. Perform a browser and phone smoke test.

## 8. Verification performed

### Automated testing — November 30, 2026

Command:

`venv\Scripts\python.exe -m pytest -q`

Result: **36 passed, 1 failed**.

The only failure was `test_valid_qr_scan`, an optional real-database integration test. It received MySQL 1045 because the configured local `root` credentials were rejected. The test does not currently skip when the database is unavailable or misconfigured.

The mocked suite verified:

- UTC-offset time windows and overnight sessions.
- Student detail and QR-session persistence.
- Duplicate and invalid-attendance checks.
- Classroom radius validation.
- Instructor authentication and registration.
- CSRF protection.
- Invitation-code enforcement.
- Rate limiting and fail-close behavior.
- Instructor data isolation.
- Paginated and date-filtered history.
- Historical and active CSV exports.
- Formula-injection neutralization.
- Developer authentication, credential rotation, and audit logging.
- Healthy and unavailable database readiness responses.

### Manual testing status

Four manual cases remain pending: active-session CSV download, active-QR session rotation, two-instructor data isolation, and developer audit visibility in the live environment. Other documented manual cases passed in the demonstrated environment.

## 9. Operational notes

- Keep `.env` and all passwords private and out of source control.
- Back up databases before migrations or destructive developer actions.
- Apply migrations only to the intended database.
- Do not rerun additive migrations twice.
- A session that predates timezone support may not have an accurate offset; create a new session after migrating.
- Attendance timestamps and old sessions should not be shifted automatically without a verified database timezone policy.
- GPS is a proximity estimate, not tamper-proof proof of physical presence.
- Student identity is not verified against a school directory.
- Application rate limits complement, but do not replace, hosting-provider or network edge protections.

## 10. Change chronology

- 2026-10-23 — Initial commit.
- 2026-11-09 — Database schema, documentation, queries, and ER assets.
- 2026-11-13 — Initial attendance implementation.
- 2026-11-14 — Backend, frontend, README, database setup, and QR fixes.
- 2026-11-22 — Instructor dashboard, CSV export, and environment-variable deployment setup.
- 2026-11-23 — Live Version 1.0 deployment and timezone, student-name, modularization, security, history, and developer updates.
- 2026-11-23 — Version 1.2.0 full release documentation and migrations.
- 2026-11-30 — Testing documentation corrected and build log refreshed to include end-to-end project work.
