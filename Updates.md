# ✨ QR Attendance — Version Updates

Welcome to the release notes! This page highlights what’s new, what’s improved, and what may come in future versions.

Live App Link: https://qr-code-attendance-sys.onrender.com
---

## 🚀 Current Version: 1.2.0 (FULL RELEASE)

**Safer access, clearer attendance history, and better operational visibility.**

### 🌟 What’s included

- **Controlled instructor signup:** Registration now requires a private invitation code configured by the service operator; signup is closed if no code is configured.
- **Request abuse controls:** Shared, database-backed per-IP limits protect instructor/developer login, registration, QR scans, attendance submissions, and session creation.
- **Attendance history:** Instructors can browse paginated historical attendance, filter by session date, and export an instructor-scoped CSV.
- **Developer accountability:** Maintainers can use distinct credentials; destructive actions record the authenticated email, action, and session in an audit log.
- **Readiness endpoint:** `/health` confirms that the application can reach and query its database without exposing connection details.
- **Time consistency:** New session dates as well as check-in times use UTC and the session’s saved local offset, including date boundaries.
- **Safer operations:** Added a one-time migration for existing databases and a backup, restore, monitoring, and recovery runbook.

### 📌 Important notes

- This release requires `database/add_rate_limits_and_audit.sql` on existing databases before deployment.
- Old attendance timestamps are not shifted automatically because the database timezone used to record them is not reliably known. Review the data and timezone before any manual correction.
- Student-entered IDs are still not verified against a school directory, and device-reported GPS remains a proximity check rather than proof of presence.
- Database backups and hosting-provider edge rate limits still need to be configured and verified for the deployed environment. Passing local tests alone does not certify production readiness.

---

## Previous Version: 1.1.0 (Local-Release)

**A clearer, more maintainable foundation for future updates.**

### 🌟 What’s included

- Split the Flask application into focused modules for app setup, database access, shared security/time helpers, and public, instructor, and developer routes.
- Kept the `app:app` deployment entry point and existing page/API URLs so current deployment configuration and user flows continue to work.
- Preserved CSRF protection and updated blueprint endpoint references in the affected forms.
- Updated the automated tests to mock the database at the route-module boundary.

### 📌 Performance note

- This release is a maintainability refactor; no runtime performance improvement is claimed because no performance benchmark was performed.

---

## Earlier Version: 1.0 (Pre-Release)

**A simpler, more reliable way to manage class attendance.**

### 🌟 What’s included

- **QR check-in:** Students scan the class QR code, enter their name and student ID, and submit attendance from their phone.
- **Location and time checks:** Check-ins are validated against the instructor’s configured class time and classroom radius.
- **Instructor accounts:** Create an account and sign in to set up sessions, monitor attendance, and download reports.
- **Attendance reports:** View check-ins on a refreshing dashboard or export them as a CSV file.
- **Separate class records:** Instructors see attendance for their own classes, and submitted names stay with the session where they were entered.
- **Developer console:** Authorized maintainers can inspect and manage the live active session through separately configured credentials.
- **Security hardening:** Instructor passwords are hashed, state-changing forms require CSRF validation, CSV text is protected from spreadsheet formulas, and dashboard content is rendered safely.

### 🛠️ Improvements & fixes

- Fixed login and database compatibility issues that could prevent instructors from signing in or starting sessions.
- Improved QR validation so expired or inactive codes can’t be used to check in.
- Fixed check-ins to use the student details entered for that session instead of stale sample information.
- Improved duplicate check-in handling and validation of submitted details and location.
- Fixed check-in timestamps to use the class session’s local time instead of the database server’s timezone.
- This timestamp correction applies to new check-ins; previously recorded attendance times are left unchanged.
- Improved the phone check-in experience and clarified that GPS requires a supported, secure browser connection.

### 📌 Known limitations in Version 1.0

- Instructor registration is open and does not currently verify email ownership.
- Location checks rely on the device’s reported GPS position and cannot guarantee someone’s physical location.

---

## 🔭 Looking ahead

Future versions may add email verification, more attendance history and reporting options, and additional instructor tools. Planned features may change as the project evolves.

---

*Release notes describe the repository code. Availability on the public website depends on deployment status; the documented live service remains on Version 1.0 until the newer release is deployed.*
