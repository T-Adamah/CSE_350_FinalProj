USE qr_attendance;

-- Run once against an existing database whose Instructors table predates login support.
ALTER TABLE Instructors
    ADD COLUMN password_hash VARCHAR(255) NULL;

-- Existing instructor accounts need a password before they can log in.
-- This sets the local demo account password to: password123
UPDATE Instructors
SET password_hash = 'scrypt:32768:8:1$mM4y3kE8P6e6cUVW$f4e6b2343699988b45c0cb1224c17fafe40d0a4c232242de9f99eb992975c457b1f5cee157139023580d941c7a86b629eacf3bc49038e297aa10f17669f61304'
WHERE email = 'sample.instructor@university.edu';

INSERT INTO Instructors (first_name, last_name, email, password_hash)
SELECT 'Sample', 'Instructor', 'sample.instructor@university.edu',
       'scrypt:32768:8:1$mM4y3kE8P6e6cUVW$f4e6b2343699988b45c0cb1224c17fafe40d0a4c232242de9f99eb992975c457b1f5cee157139023580d941c7a86b629eacf3bc49038e297aa10f17669f61304'
WHERE NOT EXISTS (
    SELECT 1 FROM Instructors
    WHERE email = 'sample.instructor@university.edu'
);

-- The application reads these optional coordinates when validating check-ins.
ALTER TABLE ClassSessions
    ADD COLUMN classroom_lat DECIMAL(10, 7) NULL,
    ADD COLUMN classroom_lng DECIMAL(10, 7) NULL;
