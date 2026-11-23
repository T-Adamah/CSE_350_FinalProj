# 📱 QR Code Student Attendance System

**CSE 350 - Introduction to Software Engineering (Semester Project)**
*A web-based attendance concept using class QR codes, session timing, and location checks to record attendance and support instructor reports.*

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
*   **FR8:** Attendance reports (CSV export).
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
├── .env                       # Local database settings (not committed)
├── .gitignore                 # Prevents local files and env from uploading
├── requirements.txt           # Python dependencies
├── README.md                  # Main project documentation (This file)
│
├── database/                  # MySQL Database files
│   ├── schema.sql             # Creates the database and tables
│   ├── sample_data.sql        # Inserts test data (and tests duplicate prevention)
│   ├── migrate_local_schema.sql # Upgrades existing local databases
│   ├── queries.sql            # Tested SQL queries for reporting/instructors
│   └── QR_Attendance_ER_Diagram.pdf
│
└── templates/                 # Frontend HTML files
    ├── index.html             # FR1: The QR Code Scanner page (with camera fallback)
    ├── student-info.html      # FR2: Student Information Form and Submission
    └── dashboard.html         # FR7/FR8: Real-time Instructor Dashboard & CSV Export
   ``` 

## 🚀 Getting Started (Local)
Run the local setup below to create the MySQL tables, seed a demo instructor account, and configure the Flask app's database connection.

### 1. Set up MySQL
Create the database and tables by running `database/schema.sql` in MySQL Workbench, then add local demo data with `database/sample_data.sql`. The instructor login is `sample.instructor@university.edu` / `password123`.

If you already have an older database and want to keep its data, run `database/migrate_local_schema.sql` once. If you dropped or emptied the database, use the fresh setup above.

### 2. Configure database access
Create a `.env` file in the repository root with your local MySQL settings:

```text
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=qr_attendance
SECRET_KEY=use-a-random-local-secret
```

Keep `.env` local; it is ignored by Git.

### 3. Install required packages
Open a terminal in the project folder and run:

```text
pip install -r requirements.txt
```
```text
pip install qrcode[pil]
```

### 4. Run the Application
Start the server by running:

``` text
python app.py
```

Open your browser and navigate to http://127.0.0.1:5000.

### Deploy to Render
Connect the repository to a Render **Web Service**, select the `Dynamic-System` branch, and use the repository's `requirements.txt` and `Procfile` for the build and start commands. Set these environment variables in Render:

```text
DB_HOST=<reachable MySQL host>
DB_PORT=3306
DB_USER=<MySQL user>
DB_PASSWORD=<MySQL password>
DB_NAME=qr_attendance
SECRET_KEY=<random secret>
```

Render must be able to connect to the MySQL host. If that database has an older schema, apply the needed migrations in `database/migrate_local_schema.sql`, the classroom-coordinate SQL from the earlier setup, and `database/add_session_timezone_offset.sql` before testing. Create a new class session after deploying; it stores the instructor browser's local UTC offset so attendance uses the configured local time window even though Render runs in UTC. The Render site uses HTTPS, which allows phone browsers to request GPS permission.

### 🎮 How to Demo the Application

**1. Generate the QR Code:** Go to http://127.0.0.1:5000/generate-qr. This dynamically pulls the active token from the database and renders a QR code. (Display this on your phone or a second monitor).

**2. Scan:** Go to http://127.0.0.1:5000/ and scan the QR code using your webcam. (If you don't have a camera, click the green "Simulate Scan" fallback button).

**3. Submit:** On the student form, click "Fill Sample Student" and hit Submit. You will see a green success message.

**4. Test Duplication (NFR4):** Click Submit again. The system will block it and say "You are already checked in for this session!"

**5. Reset Database:** Click the "Reset Demo" button on the form. This sends a delete request to the database so you can run the demo over and over again.

**6. View Instructor Dashboard:** Go to http://127.0.0.1:5000/dashboard. (Keep this open on a second monitor or split-screen to show real-time updates as students check in!). Click the green "Download CSV Report" button to export the attendance data.
