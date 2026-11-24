# ⚙️ Software Testing Life Cycle (STLC) Documentation

**Project:** QR Code Student Attendance System
**Testing Phase:** Integration and System Testing
**Environment:** Flask, MySQL, Windows local development; Render Web Service for online checks

## 1. Test Plan

Verify the end-to-end attendance workflow and the most important failure conditions:

* QR codes accept active tokens and reject invalid tokens.
* Instructor pages require a logged-in instructor.
* Instructor registration validates input, hashes passwords, and does not expose a default account.
* Instructor registration requires the configured invitation code and remains closed when no code is configured.
* Login, registration, QR, attendance, and session-creation endpoints enforce shared per-IP request limits.
* Courses, active sessions, attendance reports, and CSV exports are scoped to the signed-in instructor.
* Attendance history supports date filtering and pagination; history/session exports cannot cross instructor ownership.
* Check-ins use the entered student details and the session tied to the QR token.
* Names are snapshotted per attendance row; a later check-in does not rewrite an older report.
* Session time checks honor the instructor's saved local UTC offset, including sessions crossing midnight.
* New session dates and check-in timestamps are based on UTC and saved using the session's configured local offset, including local date boundaries.
* Check-ins enforce QR expiry, required student fields, classroom radius, and duplicate protection.
* Dashboard and CSV reporting support active-session and historical attendance.
* Developer actions record the authenticated administrator identity in an audit log.
* `/health` confirms database readiness without returning credentials or diagnostics.

Most tests use mocked database connections. `test_valid_qr_scan` connects to the configured MySQL database and requires an active, unexpired QR session; it is skipped if the database is unavailable or no active session exists.

## 2. Manual Test Cases (User Acceptance Testing)

Run these checks against the environment being demonstrated. For online testing, use the HTTPS Render URL and its configured MySQL database.

| Test ID | Requirement | Description | Steps to Execute | Expected Result |
| :--- | :--- | :--- | :--- | :--- |
| **TC-01** | FR1, FR3 | Scan the current active QR code | Log in, create a new session, display the QR, and scan it with a phone camera. | The QR URL opens the site, validates the active token, and opens the student form. |
| **TC-02** | FR3 | Reject an invalid QR token | Open the home page with a made-up `?token=` value. | The page reports that the QR code is invalid or inactive. |
| **TC-03** | FR2, FR6 | Record the entered student information | Submit a valid 8-digit ID, first and last name, and a permitted location during the session time. | Attendance is recorded and the dashboard displays the submitted ID and name. |
| **TC-04** | FR2 | Preserve submitted names per session | Use an ID already present in `Students`, enter a different name, and complete a new check-in. | The submitted name appears for this attendance record without changing names shown for earlier sessions. |
| **TC-05** | NFR4 | Prevent duplicate check-in | Submit the same student ID a second time for the same active session. | The app rejects the second submission with an already-checked-in message; only one attendance row exists. |
| **TC-06** | FR4 | Enforce configured session times | Create a session with a time window that includes the current local time and check in; then try a separate session when outside its window. | The in-window check-in is accepted; the out-of-window check-in is rejected. |
| **TC-06a** | Time-zone handling | Match check-in time to session local time | Create a session in a timezone different from the database server and submit a check-in. | Dashboard/CSV check-in time matches the instructor's session-local clock, not the database server clock. |
| **TC-07** | FR5 | Enforce the classroom radius | With GPS enabled, try a check-in near the captured classroom location and another outside the configured radius. | The nearby check-in passes location validation; the distant one is rejected. |
| **TC-08** | FR5 | Browser GPS permissions | On the Render HTTPS site, allow location access and submit the form. | Browser location is provided. A plain-HTTP LAN URL may be blocked by the browser even when device GPS is on. |
| **TC-09** | FR7 | Protect the instructor dashboard | Open `/dashboard` in a signed-out browser session. | The app redirects to instructor login. |
| **TC-10** | FR7 | Refresh attendance on the dashboard | Keep the instructor dashboard open and submit a valid student check-in in another browser. | The new attendance row appears after the dashboard's automatic refresh. |
| **TC-11** | FR8 | Export attendance report | Log in, create/check in to a session, and select **Download CSV Report**. | A CSV downloads with student ID, name, check-in time, and status for the active session. |
| **TC-11a** | Reporting | Review historical records | Open **Attendance History**, filter by date, page through results, and export the matching records. | Only the signed-in instructor's rows are displayed/exported; date filters and paging work. |
| **TC-12** | Session management | Rotate the active QR session | Create a second session after the first one. Try to scan both QR tokens. | The new token is active; the previous token is inactive. |
| **TC-13** | Account management | Invite-only registration | Try registration without a valid code, then use an authorized invitation code. | Missing/incorrect codes are rejected; a valid code permits account creation; passwords are stored as hashes. |
| **TC-14** | Data isolation | Use two instructor accounts | Create sessions and attendance under two different accounts; view each dashboard/export. | Each instructor sees only attendance from their own sessions. |
| **TC-15** | Developer utility | Protect developer console | Open `/dev` signed out, then sign in at `/dev/login` using the separately configured admin credentials. | Normal users cannot view developer APIs; the authenticated administrator can view status and perform the selected action. |
| **TC-16** | Abuse protection | Exercise rate limits | In a non-production test environment, exceed the login or scan limit from one source IP. | The service returns HTTP 429 with `Retry-After`, then permits requests after the window resets. |
| **TC-17** | Auditability | Record developer action | As a developer administrator, end a test QR session and inspect Recent Developer Actions. | The correct administrator email, action, and session are recorded. |
| **TC-18** | Operations | Verify service readiness | Configure the host health check to call `/health`; temporarily test with the DB unavailable only in a safe test environment. | The endpoint returns 200 when a database query succeeds and 503 when it cannot connect. |

**Manual results:** Record the date, environment (local or Render), tester, and pass/fail for each case when performed. Do not mark an online result based only on a local run.

## 3. Automated Tests (Pytest)

Run from the repository root:

```powershell
venv\Scripts\python.exe -m pytest -q
```

The automated suite currently reports **36 passed, 1 skipped** in the local environment. The skipped active-QR test requires a configured database with an active, unexpired token. The other tests use mocks and do not prove hosted-database or hosting-provider configuration.

The suite covers:

| Test coverage | What it verifies |
| :--- | :--- |
| Time-window conversion | A configured local UTC offset is applied correctly. |
| Local check-in timestamp | Check-in insert uses UTC as its clock source and applies the saved session offset. |
| Outside-window rejection | A time outside the configured range is rejected. |
| Overnight session | A time range spanning midnight is handled correctly. |
| Dynamic attendance values | Submitted, trimmed name is stored on the attendance row, and session ID comes from the QR token rather than the browser-supplied ID. |
| Registration and password hashing | Invalid registration is rejected; valid registration stores a Werkzeug hash and establishes the account session. |
| Invitation-code gate | Registration rejects missing/incorrect codes and accepts valid configured codes. |
| Per-IP throttling | Limits return 429 with `Retry-After`; the service returns 503 rather than silently bypassing limits when the shared database store is down. |
| Instructor isolation | Dashboard session lookup filters by the authenticated instructor's ownership. |
| Historical reporting | Date filters, page size, CSV contents, and instructor ownership are checked. |
| Developer audit | Destructive actions are logged with the authenticated maintainer email. |
| Readiness and local dates | Database health responses and session-local date boundary calculations are checked. |
| CSRF and developer authentication | Missing CSRF tokens are rejected and developer status/reset endpoints require a separately authenticated admin. |
| Invalid student details | Missing/incorrect student information is rejected before database access. |
| Login without a password hash | An old/invalid instructor row is rejected without raising `KeyError`. |
| Login with a valid password hash | A correct password creates an instructor session. |
| Home and login pages | Public pages return HTTP 200. |
| Protected dashboard | A signed-out request is redirected. |
| Invalid QR scan | A fake token returns HTTP 400. |
| Active QR scan | A token from the configured database is accepted; test skips when MySQL is unavailable or no active token exists. |

## 4. Database and Environment Test Notes

* The app reads connection settings from `.env` locally and Render's **Environment** settings online. Keep the two environments' database credentials separate.
* Local setup normally uses `DB_NAME=qr_attendance`; the Render database configured during deployment used `DB_NAME=defaultdb`. Use the actual database selected by each environment.
* A fresh database uses `database/schema.sql` and has no seeded accounts or attendance records. Create an instructor account through the app.
* Existing databases require one-time schema migrations. Back up first, confirm the target schema, and run `add_rate_limits_and_audit.sql` once before deployment. Review index names before migration; do not rerun it blindly.
* Create a new session after deploying to test that both its date and time window use the instructor's saved local UTC offset.
* QR scanning and attendance submission both require the QR token to be active and unexpired.
* Old attendance timestamps are not shifted automatically because the database timezone at the time they were written is unknown. Establish the old timezone and validate a backup before planning any historical conversion.

## 5. Previously Encountered Issues and Fixes

| Issue | Cause | Resolution |
| :--- | :--- | :--- |
| `KeyError: password_hash` / MySQL 1054 | Older instructor schema lacked login hash column. | Added password-hash schema/migration support and safe login rejection when a hash is absent. |
| Login failed online but worked locally | Render database is separate from local `qr_attendance` and did not initially contain the instructor row/hash. | Configured the online DB and instructor separately; keep `DB_NAME` aligned with that database. |
| MySQL error 1046, no database selected | Workbench connection had no active schema selected. | Select the correct schema (for example `USE defaultdb;`) before queries or migration. |
| Unknown `classroom_lat` or `utc_offset_minutes` | Existing database table had not been upgraded to match deployed code. | Added the missing classroom-coordinate and timezone-offset columns to the Render database. |
| Time-window rejection despite configured local time | Render runs in UTC while the instructor sets times in their local browser timezone. | Save the browser UTC offset per new session and convert server UTC when validating. |
| Dashboard showed sample name for an entered student ID | Dashboard read a shared student profile instead of the current submission. | Save the validated name snapshot on the attendance row and render that record's values. |
| Phone GPS unavailable on local LAN URL | Browser geolocation requires a secure origin; LAN IP used plain HTTP. | Use Render's HTTPS URL for phone GPS tests; localhost may work on the development computer. |
| Tests failed importing `config.py` | Tests depended on a local-only config that had been replaced by environment settings. | Use the application's environment-based connection helper and mocks for isolated tests. |

## 6. Security and Demo Limitations

* Instructor passwords are stored as password hashes; never store or share plaintext DB credentials or Flask secrets in Git.
* Developer tools accept individual credentials through `DEV_ADMIN_ACCOUNTS`; the legacy single-account environment variables remain supported. Destructive actions are logged.
* Instructor registration requires an invitation code, but the code is shared and does not verify email ownership. Share it privately and rotate it if exposed.
* Browser-provided GPS coordinates are useful for a classroom demo but are not tamper-proof proof of physical presence.
* A student's name is associated with a student ID, but the application does not verify that a person owns that ID.
* Application rate limits supplement, but do not replace, hosting-provider WAF/DDoS controls. Configure edge protections and the `/health` host check for each deployment.
* Follow [database/OPERATIONS.md](database/OPERATIONS.md) to enable provider backups, perform a restore test, and verify monitoring. These provider-level activities cannot be confirmed by local automated tests.
