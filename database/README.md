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
| `sample_data.sql` | Inserts sample instructor, course, class session, QR session, student, and attendance records. |
| `migrate_local_schema.sql` | Adds login and classroom-coordinate columns to an existing local database. Run once only when upgrading an older schema. |
| `add_session_timezone_offset.sql` | Adds the local UTC offset used to evaluate a class session's configured time window. Run once against an existing Render database. |
| `queries.sql` | Contains tested queries for QR lookup, class-session lookup, duplicate checks, attendance views, and instructor reports. |
| `QR_Attendance_ER_Model.mwb` | MySQL Workbench model containing the EER diagram. |
| `QR_Attendance_ER_Diagram.pdf` | Exported ER diagram for documentation and presentations. |

## Core tables

### `Students`
Stores the student information entered after the QR code is scanned.

- `student_id` primary key
- `first_name`
- `last_name`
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
- `checkin_time`
- `attendance_status`
- `location_verified`
- `qr_verified`
- `created_at`

The unique constraint on `student_id` and `session_id` prevents the same student ID from receiving more than one attendance record for the same class session.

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
3. For a fresh database, run `schema.sql`, then run `sample_data.sql`.
4. The seeded local instructor login is `sample.instructor@university.edu` with password `password123`.
5. To keep existing database records while upgrading an older schema, run `migrate_local_schema.sql` once, then use the same local instructor login above.
6. Run the queries in `queries.sql` separately to verify the database.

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

On Render, select the configured database (for example, `defaultdb`) and run `add_session_timezone_offset.sql` once after adding the classroom GPS columns. Create a new class session after deploying the update so it records the instructor browser's local UTC offset; existing sessions retain the default offset.

Sample-data inserts are dependency ordered: instructor, course, class session, QR session, student, then attendance.

## Important sample-data note

The sample-data work includes a duplicate-attendance test. If the same attendance insert is executed twice, MySQL should return duplicate-entry error `1062`. That error is expected and confirms that the unique student/session constraint is working.

If a clean setup is needed, run the normal attendance insert only once and do not rerun the duplicate-test statement.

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
- Six tables created
- Primary and foreign keys tested
- Sample data inserted
- Duplicate-attendance protection tested
- QR and class-session lookup tested
- Instructor attendance queries tested
- ER diagram created and exported
