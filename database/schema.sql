CREATE DATABASE IF NOT EXISTS qr_attendance;

USE qr_attendance;

CREATE TABLE Students (
    student_id VARCHAR(20) PRIMARY KEY,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE Instructors (
    instructor_id INT AUTO_INCREMENT PRIMARY KEY,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(100) UNIQUE,
    password_hash VARCHAR(255) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE Courses (
    course_id INT AUTO_INCREMENT PRIMARY KEY,
    course_code VARCHAR(20) NOT NULL,
    course_name VARCHAR(100) NOT NULL,
    instructor_id INT NOT NULL,
    semester VARCHAR(20),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_courses_instructor (instructor_id),
    CONSTRAINT fk_courses_instructor
        FOREIGN KEY (instructor_id)
        REFERENCES Instructors(instructor_id)
);

CREATE TABLE ClassSessions (
    session_id INT AUTO_INCREMENT PRIMARY KEY,
    course_id INT NOT NULL,
    session_date DATE NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    classroom_location VARCHAR(100) NOT NULL,
    location_radius_meters INT,
    classroom_lat DECIMAL(10, 7),
    classroom_lng DECIMAL(10, 7),
    utc_offset_minutes SMALLINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_sessions_course_date (course_id, session_date),
    CONSTRAINT fk_sessions_course
        FOREIGN KEY (course_id)
        REFERENCES Courses(course_id)
);

CREATE TABLE QRCodeSessions (
    qr_id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL,
    qr_token VARCHAR(255) NOT NULL UNIQUE,
    generated_at DATETIME NOT NULL,
    expires_at DATETIME NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,

    CONSTRAINT fk_qr_session
        FOREIGN KEY (session_id)
        REFERENCES ClassSessions(session_id)
);

CREATE TABLE Attendance (
    attendance_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id VARCHAR(20) NOT NULL,
    session_id INT NOT NULL,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    checkin_time DATETIME NOT NULL,
    attendance_status VARCHAR(20) NOT NULL,
    location_verified BOOLEAN NOT NULL,
    qr_verified BOOLEAN NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_attendance_student
        FOREIGN KEY (student_id)
        REFERENCES Students(student_id),

    CONSTRAINT fk_attendance_session
        FOREIGN KEY (session_id)
        REFERENCES ClassSessions(session_id),

    INDEX idx_attendance_session_checkin (session_id, checkin_time),
    CONSTRAINT uq_student_session
        UNIQUE (student_id, session_id)
);

CREATE TABLE RequestRateLimits (
        rate_key CHAR(64) PRIMARY KEY,
        window_started_at DATETIME NOT NULL,
        request_count INT UNSIGNED NOT NULL,
        INDEX idx_rate_limit_window (window_started_at)
);

CREATE TABLE DeveloperAuditLog (
        audit_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        actor_email VARCHAR(100) NOT NULL,
        action VARCHAR(50) NOT NULL,
        session_id INT NULL,
        occurred_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_developer_audit_occurred_at (occurred_at),
        CONSTRAINT fk_developer_audit_session
            FOREIGN KEY (session_id)
            REFERENCES ClassSessions(session_id)
            ON DELETE SET NULL
);
