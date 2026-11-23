-- Select the intended database (local qr_attendance or Render defaultdb) first.
-- Keep the instructor row so its existing courses and sessions remain intact.
ALTER TABLE Instructors
    MODIFY COLUMN password_hash VARCHAR(255) NULL;

UPDATE QRCodeSessions qr
JOIN ClassSessions cs ON cs.session_id = qr.session_id
JOIN Courses c ON c.course_id = cs.course_id
JOIN Instructors i ON i.instructor_id = c.instructor_id
SET qr.is_active = FALSE
WHERE i.email = 'sample.instructor@university.edu';

UPDATE Instructors
SET email = NULL, password_hash = NULL
WHERE email = 'sample.instructor@university.edu';
