USE qr_attendance;

INSERT INTO Instructors (
    first_name,
    last_name,
    email
)

VALUES (
    'Sample',
    'Instructor',
    'sample.instructor@university.edu'
);

SELECT * FROM Instructors;

INSERT INTO Courses (
    course_code,
    course_name,
    instructor_id,
    semester
)
VALUES (
    'CSE 350',
    'Introduction to Software Engineering',
    1,
    'Fall 2026'
);

SELECT * FROM Courses;

INSERT INTO ClassSessions (
    course_id,
    session_date,
    start_time,
    end_time,
    classroom_location,
    location_radius_meters
)
VALUES (
    1,
    '2026-11-09',
    '10:00:00',
    '11:15:00',
    'Sample Classroom',
    100
);

SELECT * FROM ClassSessions;

INSERT INTO QRCodeSessions (
    session_id,
    qr_token,
    generated_at,
    expires_at,
    is_active
)
VALUES (
    1,
    'CSE350-20261109-SESSION1',
    '2026-11-09 09:55:00',
    '2026-11-09 10:15:00',
    TRUE
);

SELECT * FROM QRCodeSessions;

INSERT INTO Students (
    student_id,
    first_name,
    last_name
)
VALUES (
    '12345678',
    'Test',
    'Student'
);

SELECT * FROM Students;

INSERT INTO Attendance (
    student_id,
    session_id,
    checkin_time,
    attendance_status,
    location_verified,
    qr_verified
)
VALUES (
    '12345678',
    1,
    '2026-11-09 10:02:00',
    'Present',
    TRUE,
    TRUE
);

SELECT * FROM Attendance;

INSERT INTO Attendance (
    student_id,
    session_id,
    checkin_time,
    attendance_status,
    location_verified,
    qr_verified
)
VALUES (
    '12345678',
    1,
    '2026-11-09 10:05:00',
    'Present',
    TRUE,
    TRUE
);
