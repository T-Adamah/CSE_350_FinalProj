# ✨ QR Attendance — Version Updates

Welcome to the release notes! This page highlights what’s new, what’s improved, and what may come in future versions.

---

## 🚀 Current Version: 1.0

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

### 📌 Current limitations

- Instructor registration is open and does not currently verify email ownership.
- Location checks rely on the device’s reported GPS position and cannot guarantee someone’s physical location.

---

## 🔭 Looking ahead

Future versions may add email verification, more attendance history and reporting options, and additional instructor tools. Planned features may change as the project evolves.

---

*Release notes describe the project’s current Version 1.0 code. Availability on the public website depends on deployment status.*
