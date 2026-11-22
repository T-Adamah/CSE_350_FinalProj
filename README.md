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
├── config_example.py          # Template for database credentials
├── .gitignore                 # Prevents local files and env from uploading
├── requirements.txt           # Python dependencies
├── README.md                  # Main project documentation (This file)
│
├── database/                  # MySQL Database files
│   ├── schema.sql             # Creates the database and tables
│   ├── sample_data.sql        # Inserts test data (and tests duplicate prevention)
│   ├── queries.sql            # Tested SQL queries for reporting/instructors
│   └── QR_Attendance_ER_Diagram.pdf
│
└── templates/                 # Frontend HTML files
    ├── index.html             # FR1: The QR Code Scanner page (with camera fallback)
    ├── student-info.html      # FR2: Student Information Form and Submission
    └── dashboard.html         # FR7/FR8: Real-time Instructor Dashboard & CSV Export
   ``` 

## 🚀 Getting Started & Config Setup
We aren't pushing our actual MySQL passwords to GitHub. Before you run the app, you need to create your own local config file so it connects to your database.

### 1. Create your config file
Duplicate the 
config_example.py
 file in the main folder and rename the copy to exactly config.py.

### 2. Add your password
Open config.py and replace the placeholder with your own local MySQL root password.

``` python
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': 'YOUR_PASSWORD_HERE', # Put your MySQL password here
    'database': 'qr_attendance'
}
```

### 3. Install Required Packages & Libraries Using Terminal
Before running the app, you need to install the required Python libraries. Open your terminal in the project folder and run this command:

```text
pip install -r requirements.txt
```
```text
pip install qrcode[pil]
```

### 4. Run the Application
Make sure you already ran schema.sql and sample_data.sql in Workbench to set up your database. Then, start the server by running:

``` text
python app.py
```

Open your browser and navigate to http://127.0.0.1:5000.

### 🎮 How to Demo the Application

**1. Generate the QR Code:** Go to http://127.0.0.1:5000/generate-qr. This dynamically pulls the active token from the database and renders a QR code. (Display this on your phone or a second monitor).

**2. Scan:** Go to http://127.0.0.1:5000/ and scan the QR code using your webcam. (If you don't have a camera, click the green "Simulate Scan" fallback button).

**3. Submit:** On the student form, click "Fill Sample Student" and hit Submit. You will see a green success message.

**4. Test Duplication (NFR4):** Click Submit again. The system will block it and say "You are already checked in for this session!"

**5. Reset Database:** Click the "Reset Demo" button on the form. This sends a delete request to the database so you can run the demo over and over again.

**6. View Instructor Dashboard:** Go to http://127.0.0.1:5000/dashboard. (Keep this open on a second monitor or split-screen to show real-time updates as students check in!). Click the green "Download CSV Report" button to export the attendance data.

