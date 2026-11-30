# Test Plan and Test Results

**Project:** QR Code Student Attendance System  
**Test phase:** Integration and system testing  
**Tested:** November 30, 2026  
**Environment:** Local Flask application and local MySQL configuration

## Overall Status

| Test type | Total cases | Passed | Failed | Pending |
| :--- | ---: | ---: | ---: | ---: |
| Manual user testing | 18 | 14 | 0 | 4 |
| Automated testing | 37 | 36 | 1 | 0 |
| **Overall** | **55** | **50** | **1** | **4** |

The automated suite is currently **Fail** because `test_valid_qr_scan` cannot connect to the configured local MySQL database. Manual tests TC-11, TC-12, TC-14, and TC-17 are pending.

## 1. Test Scope

Testing covers:

- QR-code validation and attendance check-in
- Student ID and name validation
- Session timing and UTC/local-time handling
- Classroom-radius enforcement and duplicate check-in prevention
- Instructor login and registration
- Instructor dashboard and attendance-history access
- Date filtering, pagination, and CSV export
- Instructor data isolation
- Rate limiting and CSRF protection
- Developer authentication and audit logging
- Database health checks

Tests use mocked database connections unless a test specifically requires the configured database. Hosted Render behavior and browser/GPS behavior require separate manual testing.

## 2. Manual Test Cases

Run these cases in the environment being demonstrated. The Status column must be updated with the result of each test.

| Test ID | Requirement | Test case | Steps | Expected result | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| TC-01 | FR1, FR3 | Scan an active QR code | Log in, create a session, display its QR code, and scan it with a phone. | The QR opens the student form and validates the active token. | Pass |
| TC-02 | FR3 | Reject an invalid QR token | Open the site with a made-up `?token=` value. | The app reports that the QR code is invalid or inactive. | Pass |
| TC-03 | FR2, FR6 | Record submitted student information | Submit a valid 8-digit ID, first and last name, and an allowed location during the session window. | The attendance row is created and appears on the dashboard. | Pass |
| TC-04 | FR2 | Preserve submitted names per attendance row | Check in with an existing student ID but enter a different name. | The submitted name appears for the new record and does not change older records. | Pass |
| TC-05 | NFR4 | Reject duplicate check-in | Submit the same student ID twice for the same session. | The second submission is rejected and only one attendance row exists. | Pass |
| TC-06 | FR4 | Enforce session times | Check in inside a session window, then check in outside another session window. | The in-window check-in passes; the out-of-window check-in fails. | Pass |
| TC-06A | Time zones | Match check-in time to the instructor's local time | Create a session in a non-UTC timezone and submit a check-in. | Dashboard and CSV times match the saved local offset. | Pass |
| TC-07 | FR5 | Enforce classroom radius | Submit from near the classroom location and then from outside the configured radius. | The nearby check-in passes and the distant check-in fails. | Pass |
| TC-08 | FR5 | Grant browser location permission | On the deployed HTTPS site, allow location access and submit the attendance form. | The browser provides coordinates and the location is accepted if in range. | Pass |
| TC-09 | FR7 | Protect the dashboard | Open `/dashboard` while signed out. | The app redirects to instructor login. | Pass |
| TC-10 | FR7 | Refresh dashboard attendance | Leave the dashboard open and submit a valid check-in in another browser. | The attendance row appears after dashboard refresh. | Pass |
| TC-11 | FR8 | Export an active-session CSV | Create a session, submit attendance, and download the active-session CSV. | The CSV contains student ID, name, check-in time, and status. | Pending |
| TC-11A | Reporting | Filter and export attendance history | Open Attendance History, filter by date, page through records, and export results. | Only the signed-in instructor's matching records are displayed and exported. | Pass |
| TC-12 | Session management | Rotate active QR session | Create a second session, then test the first and second QR tokens. | The new token is active and the previous token is inactive. | Pending |
| TC-13 | Account management | Enforce invite-only registration | Register without a code, with an incorrect code, and with the configured code. | Missing or incorrect codes are rejected; the valid code allows account creation. | Pass |
| TC-14 | Data isolation | View two instructor accounts | Create sessions and attendance under two accounts and view each dashboard/export. | Each instructor sees only their own records. | Pending |
| TC-15 | Developer utility | Protect the developer console | Open `/dev` signed out, then sign in through `/dev/login`. | Normal users cannot access developer APIs; configured admins can. | Pass |
| TC-16 | Abuse protection | Exercise rate limits | Exceed the configured login or scan limit from one IP. | The service returns HTTP 429 with `Retry-After`, then allows requests after reset. | Pass |
| TC-17 | Auditability | Record a developer action | As an administrator, reset the active session and inspect Recent Developer Actions. | The action, session, and administrator identity are recorded. | Pending |
| TC-18 | Operations | Verify service readiness | Call `/health` with the database available and unavailable. | It returns 200 when ready and 503 when the database or required tables are unavailable. | Pass |

## 3. Automated Test Cases

Command executed:

```powershell
venv\Scripts\python.exe -m pytest -q
```

| Test ID | Automated test | Coverage | Status |
| :--- | :--- | :--- | :--- |
| AT-01 | `test_time_window_uses_configured_local_utc_offset` | Session time window uses the saved UTC offset | Pass |
| AT-02 | `test_time_window_rejects_time_outside_configured_local_window` | Out-of-window attendance is rejected | Pass |
| AT-03 | `test_time_window_supports_sessions_crossing_midnight` | Overnight session windows | Pass |
| AT-04 | `test_session_local_datetime_handles_date_boundaries` | Local date boundary conversion | Pass |
| AT-05 | `test_attendance_saves_submitted_details_to_session_and_uses_qr_session` | Submitted details and QR session are stored | Pass |
| AT-06 | `test_attendance_rejects_invalid_student_details` | Invalid student ID/name is rejected | Pass |
| AT-07 | `test_attendance_enforces_configured_classroom_radius` | Classroom distance validation | Pass |
| AT-08 | `test_home_page` | Public home page loads | Pass |
| AT-09 | `test_login_page` | Instructor login page loads | Pass |
| AT-10 | `test_dashboard_protected` | Signed-out dashboard access is redirected | Pass |
| AT-11 | `test_attendance_history_page_requires_instructor_authentication` | History page authentication | Pass |
| AT-12 | `test_login_rejects_instructor_without_password_hash` | Legacy/missing password hash login rejection | Pass |
| AT-13 | `test_login_accepts_valid_password_hash` | Valid password login | Pass |
| AT-14 | `test_invalid_qr_scan` | Invalid QR tokens are rejected | Pass |
| AT-15 | `test_registration_rejects_short_password_before_database_access` | Password length validation | Pass |
| AT-16 | `test_registration_hashes_password_and_starts_instructor_session` | Password hashing and registration session | Pass |
| AT-17 | `test_state_changing_instructor_form_requires_csrf` | CSRF protection | Pass |
| AT-18 | `test_registration_requires_invitation_code` | Invite-code registration gate | Pass |
| AT-19 | `test_rate_limit_returns_429_and_retry_after` | 429 response and retry header | Pass |
| AT-20 | `test_rate_limit_fails_closed_when_database_store_is_unavailable` | Rate-limit database failure handling | Pass |
| AT-21 | `test_instructor_dashboard_query_is_scoped_to_logged_in_instructor` | Dashboard instructor ownership | Pass |
| AT-22 | `test_attendance_history_is_instructor_scoped_and_paginated` | History scope, filtering, and pagination | Pass |
| AT-23 | `test_attendance_history_rejects_invalid_date_range_before_database_access` | Invalid history date range | Pass |
| AT-24 | `test_health_check_reports_database_readiness` | Healthy database response | Pass |
| AT-25 | `test_health_check_returns_503_when_required_tables_are_missing` | Missing-table health failure | Pass |
| AT-26 | `test_health_check_returns_503_when_database_is_unavailable` | Database unavailable health failure | Pass |
| AT-27 | `test_session_date_uses_instructor_local_date` | Session date uses local UTC offset | Pass |
| AT-28 | `test_history_csv_export_is_scoped_and_contains_historical_records` | Scoped historical CSV export | Pass |
| AT-29 | `test_csv_export_rejects_another_instructors_session` | Cross-instructor CSV export prevention | Pass |
| AT-30 | `test_developer_reset_records_authenticated_actor` | Developer action audit logging | Pass |
| AT-31 | `test_developer_console_and_api_require_separate_authentication` | Separate developer authentication | Pass |
| AT-32 | `test_developer_login_disabled_without_configured_credentials` | Disabled developer login | Pass |
| AT-33 | `test_configured_developer_can_sign_in_to_separate_console` | Configured developer login | Pass |
| AT-34 | `test_developer_login_supports_individual_admin_accounts` | Individual developer accounts | Pass |
| AT-35 | `test_developer_credential_rotation_invalidates_existing_session` | Credential rotation invalidation | Pass |
| AT-36 | `test_csv_formula_values_are_neutralized` | CSV formula-injection protection | Pass |
| AT-37 | `test_valid_qr_scan` | Active database QR token is accepted | Fail |

**Failure details for AT-37:** the test attempts to connect to the configured local MySQL database and receives `Access denied for user 'root'@'localhost'` (MySQL 1045). It should be reclassified or skipped only when the database is intentionally unavailable after the local database credentials are fixed.

## 4. Test Environment and Data

- Local tests use the repository virtual environment in `venv`.
- Most database-dependent tests replace database calls with mocks.
- The active-QR test uses the real MySQL connection and requires a valid database configuration and an active, unexpired QR session.
- `.env` should contain the database settings for the target environment.
- Render database settings must be verified separately; local test success does not certify the hosted deployment.
- The `test_valid_qr_scan` test requires a running database and a QR session; it does not currently handle an unavailable database as a skipped test.

## 5. Known Test Limitations

- Manual browser, phone-camera, GPS, HTTPS, and live-deployment behavior has not been executed as part of the local automated run.
- Automated tests validate database queries and application behavior with mocks rather than end-to-end real database transactions.
- No active local QR session was available under a valid database connection during the automated run.
- Local and hosted databases may contain different schemas and accounts and must be tested independently.
