# QR Attendance System - Technical Build Log

**Project:** CSE 350 QR Code Student Attendance System  
**Document type:** Implementation and troubleshooting log  
**Coverage:** Current repository implementation and local/Render troubleshooting through November 23, 2026  
**Primary stack:** Python, Flask, MySQL, HTML, CSS, JavaScript, Gunicorn, Render

## 1. Project overview

The project is a web-based class attendance system. Instructors create a class session and display a session-specific QR code. Students scan the code, enter their identifying information, and submit their current location. The application validates the session, configured time range, location radius, and duplicate status before recording attendance. Instructors can monitor attendance and export a CSV report.

The application has two deployment environments:

- **Local development:** Flask runs on the developer's computer and uses its local MySQL database, configured through `.env`.
- **Online demo:** Render runs the Flask application over HTTPS and connects to the separate MySQL database identified by Render's `DB_HOST`, `DB_PORT`, and `DB_NAME` environment variables. The online database used during setup was `defaultdb`; the local database was `qr_attendance`.

The local and Render databases are separate. Schema changes and sample data added locally do not automatically appear online.

## 2. Architecture and request flow

1. An instructor signs in using an email and password. The backend retrieves the instructor record and checks the submitted password against the stored Werkzeug password hash.
2. The instructor configures a class code/name, start and end times, classroom name, allowed radius, and classroom GPS coordinates.
3. The app creates a class session, deactivates the previous active QR session, generates a random token, and creates a QR code URL using the current request host.
4. A student scans the QR code. The home page posts its token to `/api/scan`; a valid active token takes the student to the information form.
5. The student submits name, 8-digit ID, and GPS coordinates. The backend checks the configured time range, calculates GPS distance using the Haversine formula, rejects duplicate attendance, and saves the record.
6. The instructor dashboard polls attendance data every three seconds. The instructor can also download the active session's records as CSV.

## 3. Database implementation

`database/schema.sql` creates the `qr_attendance` database and six related tables:

- **Students:** Student ID, first name, last name, and creation time.
- **Instructors:** Instructor identity, unique email, and required password hash.
- **Courses:** Course information and instructor relationship.
- **ClassSessions:** Date, start/end times, classroom name, allowed radius, classroom coordinates, and `utc_offset_minutes`.
- **QRCodeSessions:** QR token, generation/expiry timestamps, active flag, and class-session relationship.
- **Attendance:** Student/session relationship, check-in time, status, and verification flags.

Foreign keys maintain the relationships. A unique constraint on `(student_id, session_id)` prevents duplicate attendance for a student in one session. The sample instructor seeded by `database/sample_data.sql` is `sample.instructor@university.edu`; its demo password is `password123`.

Existing databases require additive migrations because editing `schema.sql` does not alter tables already created:

- `database/migrate_local_schema.sql` upgrades the older local schema with login and classroom-coordinate fields.
- The classroom-coordinate columns were added separately to the Render database during deployment troubleshooting.
- `database/add_session_timezone_offset.sql` adds the session timezone offset to an existing database. Select the intended database before running it; it does not select a database itself.

## 4. Implementation phases

### Phase 1 - Flask backend

`app.py` provides:

- Environment-based MySQL configuration via `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, and `DB_NAME`, plus Flask `SECRET_KEY`.
- Instructor login/logout and session-protected dashboard, setup, QR display, QR generation, and CSV export.
- Public QR scan and attendance submission endpoints.
- Course/session creation, QR token generation, active-session rotation, and a developer attendance-reset endpoint.
- Haversine distance calculation and attendance/time-window validation.

### Phase 2 - Browser interfaces

The `templates` directory includes:

- `index.html`: Entry page and scanned-token validation flow.
- `instructor-login.html`: Instructor sign-in form.
- `setup.html`: Session configuration, browser GPS capture, local time defaults, and session creation.
- `display-qr.html`: QR display for students to scan.
- `student-info.html`: Student details and GPS-based check-in.
- `dashboard.html`: Attendance table with three-second polling and CSV link.
- `dev.html`: Developer interface for clearing attendance for the active session.

### Phase 3 - Local and Render deployment

- `.env` is ignored by Git and holds local credentials; secrets must be configured separately in Render's environment settings.
- `Procfile` starts Gunicorn bound to Render's assigned `$PORT`.
- The `Dynamic-System` branch is the Render deployment branch.
- Render serves the public application over HTTPS. On a phone, this secure origin is required for browser GPS access.

## 5. Problems encountered and resolutions

### Login failed with `KeyError: password_hash`

**Cause:** The existing `Instructors` table had been created before login support and did not contain `password_hash`; MySQL later reported error 1054 when that column was queried. Resetting the database also meant the expected instructor account might not exist.  
**Resolution:** Added the password-hash column to the fresh schema and an upgrade migration for older local databases. Login now treats a missing hash as invalid credentials instead of raising a KeyError. The sample data inserts a hashed demo password.

### Login worked locally but failed on Render

**Cause:** The local `qr_attendance` database and Render's `defaultdb` are separate. The Render database had no sample instructor/password hash until it was configured.  
**Resolution:** Identified `defaultdb` as the online database, added the login column and demo instructor there, and kept the local `.env` configuration separate. This clarified that SQL must be run against the same database named by Render's `DB_NAME`.

### MySQL reported error 1046: no database selected

**Cause:** MySQL Workbench was connected but had not selected a schema.  
**Resolution:** Selected the intended schema explicitly with `USE defaultdb;` for the Render database. The correct schema must be selected before running migration/query statements.

### Session creation failed with unknown `classroom_lat` (MySQL error 1054)

**Cause:** The deployed code inserted classroom coordinates, but the existing Render `ClassSessions` table predated those columns.  
**Resolution:** Added nullable `classroom_lat` and `classroom_lng` columns to the Render schema.

### Session creation failed with unknown `utc_offset_minutes` (MySQL error 1054)

**Cause:** A later deployment added timezone-aware attendance checks and session creation began saving a UTC offset, but the existing Render table had not been migrated.  
**Resolution:** Added `utc_offset_minutes` to the online database and documented the one-time migration in `database/add_session_timezone_offset.sql`.

### Check-in incorrectly reported "outside the allowed time window"

**Cause:** The instructor selected local start/end times in the browser, but the app compared those times to the server's clock. Render runs in UTC, so local and server time could differ.  
**Resolution:** Session setup now records the browser's UTC offset. The backend converts the current UTC time to that session offset before comparing it with the configured times. Tests cover an in-window time, an out-of-window time, and an overnight window. Create a new session after deploying this change; older sessions retain the database default offset.

### Submitted student details displayed as the sample student

**Cause:** The sample data inserts student ID `12345678` as "Test Student". Attendance submission previously created a `Students` row only when an ID was new; if that ID already existed, the newly entered name was ignored and the dashboard displayed the old sample name. The endpoint also trusted a session ID supplied by the browser instead of deriving it from the scanned QR token.
**Resolution:** Attendance now trims and validates submitted student details, derives the session ID from the active QR token, and upserts the student's entered name before saving a non-duplicate check-in. Added endpoint tests to verify entered details and the QR-associated session are persisted.

### Phone could not open the local QR URL

**Cause:** `127.0.0.1` and `localhost` refer to the device itself, not another computer. A QR code generated from a loopback URL therefore points the phone back at its own device. Binding Flask to `0.0.0.0` permits LAN connections but is not an address to browse to. Firewall and Wi-Fi client isolation can also block access.  
**Resolution:** For LAN testing, both devices must be on a network that permits peer access; open the app using the computer's LAN IP and generate a fresh QR code from that URL. The deployed Render URL avoids this local-network limitation.

### GPS failed on the LAN HTTP URL

**Cause:** Mobile browsers restrict geolocation on insecure HTTP origins. The UI's original message only said to enable GPS, which did not explain this browser security restriction.  
**Resolution:** Use the Render HTTPS URL for phone GPS testing. `localhost` is treated as a secure development origin on the local computer, but a LAN IP over plain HTTP is not.

### Pytest could not import local `config`

**Cause:** The existing test module imported `config.py`, which was not present because database configuration had moved to environment variables.  
**Resolution:** Tests now use the application's connection helper and mock database access for login behavior, avoiding a required untracked local config file. Database integration tests still need an available database.

### Stale setup documentation

**Cause:** Earlier README directions described a `config.py` workflow, while the app had moved to `.env`.  
**Resolution:** Updated setup documentation for environment variables, schema setup, local demo credentials, migrations, and Render deployment.

## 6. Verification performed

- `python -m py_compile app.py test_app.py` completed successfully.
- `pytest -q` completed with **10 passed** in the latest verification.
- Tests cover page responses, protected dashboard behavior, login success/failure, invalid QR tokens, and time-window behavior.
- The local database was checked and migrated to include `utc_offset_minutes`.
- The Render service build log showed a successful build, Gunicorn startup, and HTTP 200 responses for the home and login pages. Subsequent login/session errors were due to database schema/data mismatches, not a failed build.

## 7. Operational notes and current limitations

- Set Render `DB_NAME` to the online schema (during setup, `defaultdb`) and keep local `DB_NAME` pointed at the local database. Never commit or share passwords, full connection strings, or `SECRET_KEY`.
- Run migrations against the intended database only, and only once where the SQL uses `ALTER TABLE ... ADD COLUMN`.
- A new class session is needed to capture the timezone offset after the timezone fix. The current implementation stores a fixed offset for that session rather than a full named timezone.
- The QR scan query checks that a QR token is active. The expiry timestamp is stored, but `/api/scan` currently does not compare `expires_at`.
- The home page validates a QR token passed in its URL; an in-app camera-based QR reader is not currently present in `index.html`. A phone's built-in camera can open the URL encoded in the displayed QR code.
- Student IDs are browser-validated as eight digits; database schema accepts IDs up to 20 characters.
- The `/dev` page and `/api/dev/reset-active-session` are development utilities and are not protected by instructor login in the current code. Do not expose them to an untrusted production audience without adding access control or disabling them.
- Location checks rely on browser-provided coordinates and should be treated as a project/demo verification feature, not tamper-proof proof of physical presence.
