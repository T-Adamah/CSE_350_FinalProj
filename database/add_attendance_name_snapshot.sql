-- Select the intended database first. Run once on databases with the older schema.
ALTER TABLE Attendance
    ADD COLUMN first_name VARCHAR(50) NULL,
    ADD COLUMN last_name VARCHAR(50) NULL;

UPDATE Attendance a
JOIN Students s ON s.student_id = a.student_id
SET a.first_name = s.first_name, a.last_name = s.last_name
WHERE a.first_name IS NULL OR a.last_name IS NULL;

ALTER TABLE Attendance
    MODIFY COLUMN first_name VARCHAR(50) NOT NULL,
    MODIFY COLUMN last_name VARCHAR(50) NOT NULL;

-- Older schemas required these shared profile names; new code stores names per attendance.
ALTER TABLE Students
    MODIFY COLUMN first_name VARCHAR(50) NULL,
    MODIFY COLUMN last_name VARCHAR(50) NULL;
