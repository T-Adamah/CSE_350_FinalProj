# QR Code Student Attendance System Database

This folder contains the MySQL database files for the CSE 350 QR Code Student Attendance System.

## Database purpose

The database supports this attendance workflow:

1. A student scans the QR code for the current class session.
2. The system identifies and validates the QR session.
3. The student enters a first name, last name, and student ID.
4. The application checks the allowed time, location criteria, and duplicate status.
5. A successful attendance record is stored for the student and class session.

The first name, last name, and student ID identify the submitted attendance record. They are not treated as verified login credentials.

## Database platform

- MySQL Community Server
- MySQL Workbench

## Files

| File | Purpose |
|---|---|
| `schema.sql` | Creates the `qr_attendance` database, tables, keys, relationships, and constraints. |
| `migrate_local_schema.sql` | Adds login and classroom-coordinate columns to an older local database and disables its seeded demo account. Run once only when upgrading that schema. |
| `disable_demo_instructor.sql` | Disables the old seeded account while preserving its course/session foreign-key history. Select the intended database first; run once. |
| `add_attendance_name_snapshot.sql` | Adds names to attendance rows, backfills existing rows, and makes future reports independent of shared student profile data. Run once on an older schema. |
| `add_session_timezone_offset.sql` | Adds the local UTC offset used to evaluate a class session's configured time window. Run once against an existing Render database. |
| `add_rate_limits_and_audit.sql` | Creates shared request-limit and developer-audit tables and adds reporting indexes. Back up first and run once on an existing database. |
| `OPERATIONS.md` | Backup, restore testing, monitoring, and recovery guidance. |
| `queries.sql` | Contains tested queries for QR lookup, class-session lookup, duplicate checks, attendance views, and instructor reports. |
| `QR_Attendance_ER_Model.mwb` | MySQL Workbench model containing the EER diagram. |
| `QR_Attendance_ER_Diagram.pdf` | Exported ER diagram for documentation and presentations. |

## Core tables

### `Students`
Stores student IDs used for foreign-key integrity. Names are saved with each attendance record so one instructor's check-in cannot rewrite names shown in another instructor's reports.

- `student_id` primary key
- `created_at`

### `Instructors`
Stores instructor information and the password hash used for instructor login.

- `instructor_id` primary key
- `first_name`
- `last_name`
- `email`
- `password_hash` (Werkzeug password hash; never store the raw password)
- `created_at`

### `Courses`
Stores course information and connects each course to an instructor.

- `course_id` primary key
- `course_code`
- `course_name`
- `instructor_id` foreign key
- `semester`
- `created_at`
- `idx_courses_instructor` supports instructor-scoped course/history lookups.

### `ClassSessions`
Stores each individual course meeting.

- `session_id` primary key
- `course_id` foreign key
- `session_date`
- `start_time`
- `end_time`
- `classroom_location`
- `location_radius_meters`
- `classroom_lat`
- `classroom_lng`
- `utc_offset_minutes`
- `created_at`
- `idx_sessions_course_date` supports instructor date-filtered history.

### `QRCodeSessions`
Stores the unique QR token and validity period for a class session. The database stores the token, not the QR image.

- `qr_id` primary key
- `session_id` foreign key
- `qr_token`
- `generated_at`
- `expires_at`
- `is_active`

### `Attendance`
Connects a student to a class session and stores the attendance result.

- `attendance_id` primary key
- `student_id` foreign key
- `session_id` foreign key
- `first_name` and `last_name` as submitted for this check-in
- `checkin_time` as the local wall-clock time for the associated class session (calculated from UTC with that session's saved offset)
- `attendance_status`
- `location_verified`
- `qr_verified`
- `created_at`
- `idx_attendance_session_checkin` supports session dashboards and reports.

The unique constraint on `student_id` and `session_id` prevents the same student ID from receiving more than one attendance record for the same class session.

### `RequestRateLimits`
Stores one hashed source-address/endpoint counter per rate-limited key. No raw IP address is stored. Stale counters are removed periodically.

### `DeveloperAuditLog`
Records the authenticated developer email and destructive developer-console actions. Session references become null if their class session is later deleted.

## Relationships

- One instructor can teach many courses.
- One course can have many class sessions.
- One class session can have one or more QR-session records as the design evolves.
- One class session can have many attendance records.
- One student can have attendance records for many class sessions.
- Each attendance record belongs to one student and one class session.

## Local setup

1. Install MySQL Community Server and MySQL Workbench.
2. Open MySQL Workbench and connect to the local MySQL server.
3. For a fresh database, run `schema.sql`. It creates no sample instructor, student, or attendance records.
4. Configure `INSTRUCTOR_INVITE_CODE` in the application's private environment and share it only with approved instructors. Registration is disabled when the code is missing.
5. To keep records while upgrading a pre-login local schema, inspect the existing columns and run `migrate_local_schema.sql` once. Do not run it against a database that already has those columns.
6. To disable the former sample login in an already-upgraded database, select the correct database and run `disable_demo_instructor.sql` once. This nulls the old email and password hash but preserves its referenced history.
7. To upgrade an older attendance table, run `add_attendance_name_snapshot.sql` once after confirming that `Attendance.first_name` and `Attendance.last_name` are absent.
8. Run the queries in `queries.sql` separately to verify the database.

The application reads database connection settings from the repository-root `.env` file:

```text
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=qr_attendance
SECRET_KEY=use-a-random-local-secret
```

Do not commit `.env`. After changing it, restart the Flask application.

On Render, select the configured database (`defaultdb`) before running any migration. Apply only migrations for columns that are actually missing. The timezone and attendance-name migrations are one-time; create a new class session after deploying the timezone update so it records the instructor browser's local UTC offset. Check-in timestamps use UTC as their source and are stored using the session's local offset, independent of the database server timezone. Never copy local schema credentials into the live service.

Before deploying Version 1.2 to an existing database, take a backup and run `add_rate_limits_and_audit.sql` once. It creates `RequestRateLimits` and `DeveloperAuditLog`, and the indexes used by instructor history. Stale rate-limit rows are cleaned up periodically by the app. Existing check-in timestamps are not migrated because their original MySQL server timezone is not reliably recorded; do not shift them without first establishing the old timezone and validating a backup.

## Backend integration guidance

The backend should use parameterized queries or an ORM rather than placing user input directly into SQL strings.

The scan-first application flow should use the database in this order:

1. Receive the scanned `qr_token`.
2. Look up the QR session, class session, and course.
3. Confirm that the QR session is active and within its validity period.
4. Collect the student's first name, last name, and student ID.
5. Check whether an attendance record already exists for the same `student_id` and `session_id`.
6. Apply time and location validation in the application layer.
7. Insert the attendance record if all required checks pass.

Useful backend fields include:

- `qr_token`
- `session_id`
- `student_id`
- `first_name`
- `last_name`
- `checkin_time`
- `attendance_status`
- `location_verified`
- `qr_verified`

## Front-end integration guidance

The student-facing sequence is:

1. QR scanner screen
2. Student information form
3. Validation/status screen
4. Attendance confirmation screen

The student information form should submit:

- First name
- Last name
- Student ID

The instructor-facing pages can display attendance records returned by the report queries in `queries.sql`.

## Privacy design

The current design stores a location-verification result rather than a student's precise GPS history. The application should collect only the minimum location information required during check-in.

## Current status

- Database schema created
- Eight tables created by the fresh schema
- Primary and foreign keys tested
- Fresh database starts without sample accounts or attendance
- Duplicate-attendance protection tested
- QR and class-session lookup tested
- Instructor attendance queries tested
- Instructor ownership and attendance-name snapshots tested
- Request rate limits and developer-action audit tables required by Version 1.2
- ER diagram created and exported
