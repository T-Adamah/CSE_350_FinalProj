-- Select the Render database first, then run once after the classroom GPS columns exist.
ALTER TABLE ClassSessions
    ADD COLUMN utc_offset_minutes SMALLINT NOT NULL DEFAULT 0;
