USE qr_attendance;

-- Run once against an existing database whose Instructors table predates login support.
ALTER TABLE Instructors
    ADD COLUMN password_hash VARCHAR(255) NULL;

-- Disable the old seeded account without deleting its referenced course history.
UPDATE QRCodeSessions qr
JOIN ClassSessions cs ON cs.session_id = qr.session_id
JOIN Courses c ON c.course_id = cs.course_id
JOIN Instructors i ON i.instructor_id = c.instructor_id
SET qr.is_active = FALSE
WHERE i.email = 'sample.instructor@university.edu';

UPDATE Instructors
SET email = NULL, password_hash = NULL
WHERE email = 'sample.instructor@university.edu';

-- The application reads these optional coordinates when validating check-ins.
ALTER TABLE ClassSessions
    ADD COLUMN classroom_lat DECIMAL(10, 7) NULL,
    ADD COLUMN classroom_lng DECIMAL(10, 7) NULL;
