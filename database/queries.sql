USE qr_attendance;

-- Query 1: Validate QR code and identify class session

SELECT
    qr.qr_id,
    qr.qr_token,
    qr.session_id,
    qr.generated_at,
    qr.expires_at,
    qr.is_active
FROM QRCodeSessions qr
WHERE qr.qr_token = 'CSE350-20261109-SESSION1';

-- Query 2: Get class information from QR code

SELECT
    c.course_code,
    c.course_name,
    cs.session_id,
    cs.session_date,
    cs.start_time,
    cs.end_time,
    cs.classroom_location,
    cs.location_radius_meters
FROM QRCodeSessions qr
JOIN ClassSessions cs
    ON qr.session_id = cs.session_id
JOIN Courses c
    ON cs.course_id = c.course_id
WHERE qr.qr_token = 'CSE350-20261109-SESSION1';

-- Query 3: Check if student already submitted attendance

SELECT
    attendance_id,
    student_id,
    session_id,
    checkin_time,
    attendance_status
FROM Attendance
WHERE student_id = '12345678'
  AND session_id = 1;
  
  -- Query 4: View attendance for a class session

SELECT
    s.student_id,
    s.first_name,
    s.last_name,
    a.checkin_time,
    a.attendance_status,
    a.location_verified,
    a.qr_verified
FROM Attendance a
JOIN Students s
    ON a.student_id = s.student_id
WHERE a.session_id = 1
ORDER BY s.last_name, s.first_name;

-- Query 5: View attendance by course

SELECT
    c.course_code,
    c.course_name,
    cs.session_date,
    s.student_id,
    s.first_name,
    s.last_name,
    a.checkin_time,
    a.attendance_status
FROM Attendance a
JOIN Students s
    ON a.student_id = s.student_id
JOIN ClassSessions cs
    ON a.session_id = cs.session_id
JOIN Courses c
    ON cs.course_id = c.course_id
WHERE c.course_code = 'CSE 350'
ORDER BY cs.session_date, s.last_name, s.first_name;

-- Query 6: View attendance by class date

SELECT
    c.course_code,
    cs.session_date,
    s.student_id,
    s.first_name,
    s.last_name,
    a.checkin_time,
    a.attendance_status
FROM Attendance a
JOIN Students s
    ON a.student_id = s.student_id
JOIN ClassSessions cs
    ON a.session_id = cs.session_id
JOIN Courses c
    ON cs.course_id = c.course_id
WHERE cs.session_date = '2026-11-09'
ORDER BY c.course_code, s.last_name, s.first_name;

-- Query 7: Instructor attendance report

SELECT
    i.first_name AS instructor_first_name,
    i.last_name AS instructor_last_name,
    c.course_code,
    c.course_name,
    cs.session_date,
    cs.start_time,
    s.student_id,
    s.first_name AS student_first_name,
    s.last_name AS student_last_name,
    a.checkin_time,
    a.attendance_status,
    a.location_verified,
    a.qr_verified
FROM Attendance a
JOIN Students s
    ON a.student_id = s.student_id
JOIN ClassSessions cs
    ON a.session_id = cs.session_id
JOIN Courses c
    ON cs.course_id = c.course_id
JOIN Instructors i
    ON c.instructor_id = i.instructor_id
WHERE i.instructor_id = 1
ORDER BY
    c.course_code,
    cs.session_date,
    s.last_name,
    s.first_name;

-- Query 8: Full QR and class session validation

SELECT
    qr.qr_id,
    qr.qr_token,
    qr.is_active,
    qr.generated_at,
    qr.expires_at,
    cs.session_id,
    cs.session_date,
    cs.start_time,
    cs.end_time,
    cs.classroom_location,
    cs.location_radius_meters,
    c.course_id,
    c.course_code,
    c.course_name
FROM QRCodeSessions qr
JOIN ClassSessions cs
    ON qr.session_id = cs.session_id
JOIN Courses c
    ON cs.course_id = c.course_id
WHERE qr.qr_token = 'CSE350-20261109-SESSION1';