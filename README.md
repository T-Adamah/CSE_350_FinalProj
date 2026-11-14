# 📱 QR Code Student Attendance System

**CSE 350 - Introduction to Software Engineering (Mid-Semester Demo)**
*A web-based attendance concept using class QR codes, session timing, and location checks to record attendance and support instructor reports.*

## MAKE SURE TO READ DB_SETUP.md & REQ.txt

**Team Members:**
*   **Brandon Cleveland** | Database Engineer
*   **Tey Adamah** | Software Engineer
*   **Joshua Messe** | HTML Developer
*   **Devin Tooley** | UI/UX Designer

---

## 📖 Project Overview

Manual attendance tracking is slow and prone to human error. Our proposed system improves this by providing a fast, secure, and reliable check-in flow. 

The student workflow is designed to be **scan-first, identify-second**:
1. **Scan:** The student opens the web app and scans the session-specific QR code displayed by the instructor.
2. **Enter Info:** The student enters their first name, last name, and student ID.
3. **Validate & Record:** The application validates the QR session, time window, location criteria, and duplicate status before saving the record to the database.
4. **Instructor Access:** Instructors can view and export organized attendance records.

### Core Requirements Implemented
*   **FR1-FR6:** Core scan-first attendance flow (QR Scan, Info Entry, Session/Time Validation, Location Check, and Record Creation).
*   **FR7:** Instructor attendance view (Dashboard integration).
*   **NFR4:** Reliability – Prevent duplicate attendance for the same student/session using database unique constraints.
*   **NFR1 & NFR3:** Usability and Privacy – Simple check-in flow, collecting only the minimum data required.

---

## 🏗️ High-Level Architecture

Our system follows a modern web application architecture:
`Student Device (Camera/HTML)` → `Python Flask Backend (Validation)` → `MySQL Database (Storage)` → `Instructor Dashboard`

*   **Backend:** Python with Flask.
*   **Frontend:** HTML5, CSS3, JavaScript (using `html5-qrcode` for camera access).
*   **Database:** MySQL Community Server.


---

## 📂 Repository Directory Tree

```text
CSE_350_FinalProj/
│
├── app.py                     # Main Flask backend application and routing
├── config_example.py          # Template for database credentials
├── .gitignore                 # Prevents local files and env from uploading
├── requirements.txt           # Python dependencies
├── README.md                  # Main project documentation (This file)
├── DATABASE_SETUP.md          # Step-by-step config setup guide for groupmates
│
├── database/                  # MySQL Database files
│   ├── schema.sql             # Creates the database and tables
│   ├── sample_data.sql        # Inserts test data (and tests duplicate prevention)
│   ├── queries.sql            # Tested SQL queries for reporting/instructors
│   └── QR_Attendance_ER_Diagram.pdf
│
└── templates/                 # Frontend HTML files
    ├── index.html             # FR1: The QR Code Scanner page (with camera fallback)
    └── student-info.html      # FR2: Student Information Form and Submission