# ⚙️ Software Testing Life Cycle (STLC) Documentation

**Project:** QR Code Student Attendance System
**Testing Phase:** Integration & System Testing
**Environment:** Localhost (Flask 3.x, MySQL 8.x, Windows 11)

## 1. Test Plan
The objective of this testing phase is to ensure that the core requirements (FR1-FR8) function correctly, that database integrity (NFR4) is maintained, and that security boundaries (Instructor Auth) cannot be bypassed.

### 2. Manual Test Cases (User Acceptance Testing)

| Test ID | Requirement | Description | Steps to Execute | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **TC-01** | FR1, FR3 | Scan a valid, active QR code | 1. Start new session as instructor.<br>2. Scan QR code as student. | System accepts token and redirects to student form. | Token validated successfully; redirected to form. | **PASS** |
| **TC-02** | FR3 | Scan an invalid QR code | 1. Go to scanner.<br>2. Scan a random QR code (e.g., a website URL). | System rejects code with "Invalid or inactive QR Code". | Blocked with appropriate error message. | **PASS** |
| **TC-03** | NFR4 | Prevent Duplicate Attendance | 1. Check in successfully.<br>2. Submit the form again for the same session. | System blocks with "You are already checked in for this session!" | Database constraint caught the duplicate submission. | **PASS** |
| **TC-04** | FR4 | Reject Check-in Outside Time Window | 1. In MySQL, change session end_time to 1 hour ago.<br>2. Try to check in. | System blocks with "You are outside the allowed time window." | Backend time validation blocked the submission. | **PASS** |
| **TC-05** | FR5 | Reject Check-in Outside Location Radius | 1. Spoof GPS coordinates far away from classroom.<br>2. Submit form. | System blocks with "You are too far from the classroom." | Haversine formula calculated distance and blocked. | **PASS** |
| **TC-06** | FR7 | Secure Instructor Dashboard | 1. Open Incognito window.<br>2. Try to access `/dashboard`. | System redirects to Instructor Login. | Redirected successfully; session protected. | **PASS** |
| **TC-07** | FR8 | CSV Report Export | 1. Log in as instructor.<br>2. Click "Download CSV". | A `.csv` file downloads with correct student data. | File downloaded successfully with accurate data. | **PASS** |

---

## 3. Automated Integration Tests (Pytest)

We wrote a Python script (`test_app.py`) using `pytest` to automatically test backend endpoints. 

### Test Results:
```text
collected 5 items
test_app.py::test_home_page PASSED
test_app.py::test_login_page PASSED
test_app.py::test_dashboard_protected PASSED
test_app.py::test_invalid_qr_scan PASSED
test_app.py::test_valid_qr_scan PASSED
=================== 5 passed ===================
```

## 📝Test Case Descriptions
**test_home_page:** Checks that the scanner page returns a 200 OK status.

**test_login_page:** Then checks that the instructor login page returns a 200 OK status.

**test_dashboard_protected:** Makes sure that unauthenticated users are redirected (302) away from /dashboard.

**test_invalid_qr_scan:** Enforces that sending a fake token to /api/scan returns a 400 Bad Request.

**test_valid_qr_scan:** Asserts that sending a valid, active token returns a 200 OK.

## Notes Bug Resolution (During Testing):
During the automated testing phase, test
_valid_qr_scan
 initially failed. The test was written to look for the hardcoded sample token (CSE350-20261109-SESSION1). However, because we implemented the dynamic "Start New Session" feature, the old token had been deactivated and a new random token was active. We updated the test to dynamically query the database for the currently active qr_token before testing the scan endpoint. This resolved the failure and confirmed that the session rotation logic (deactivating old codes) is working as intended.