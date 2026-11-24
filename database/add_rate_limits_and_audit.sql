-- Select the intended database (local qr_attendance or hosted database) first.

CREATE TABLE IF NOT EXISTS RequestRateLimits (
    rate_key CHAR(64) PRIMARY KEY,
    window_started_at DATETIME NOT NULL,
    request_count INT UNSIGNED NOT NULL,
    INDEX idx_rate_limit_window (window_started_at)
);

CREATE TABLE IF NOT EXISTS DeveloperAuditLog (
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

CREATE INDEX idx_courses_instructor
    ON Courses (instructor_id);
CREATE INDEX idx_sessions_course_date
    ON ClassSessions (course_id, session_date);
CREATE INDEX idx_attendance_session_checkin
    ON Attendance (session_id, checkin_time);
