from flask import Flask, render_template, request, jsonify, send_file, Response, session, redirect, url_for
import mysql.connector
from datetime import datetime, timedelta, timezone
import qrcode
from io import BytesIO, StringIO
import csv
import math
import uuid
import os
from werkzeug.security import check_password_hash
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'fallback_secret_key')

def get_db_connection():
    db_port = os.getenv('DB_PORT', '3306')
    db_host = os.getenv('DB_HOST', 'localhost')
    use_ssl = False if 'localhost' in db_host or '127.0.0.1' in db_host else True

    return mysql.connector.connect(
        host=db_host,
        port=int(db_port),
        user=os.getenv('DB_USER', 'root'),
        password=os.getenv('DB_PASSWORD', ''),
        database=os.getenv('DB_NAME', 'qr_attendance'),
        ssl_disabled=not use_ssl
    )

# --- HAVERSINE FORMULA FOR GPS DISTANCE ---
def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371000
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    delta_phi = math.radians(float(lat2) - float(lat1))
    delta_lambda = math.radians(float(lon2) - float(lon1))
    a = math.sin(delta_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def is_within_time_window(start_time, end_time, utc_offset_minutes, now_utc=None):
    offset = int(utc_offset_minutes)
    if not -840 <= offset <= 840:
        raise ValueError("Invalid UTC offset.")

    current_utc = now_utc or datetime.now(timezone.utc)
    local_now = (current_utc + timedelta(minutes=-offset)).time()
    start = (datetime.min + start_time).time()
    end = (datetime.min + end_time).time()

    if start <= end:
        return start <= local_now <= end
    return local_now >= start or local_now <= end

# --- PUBLIC ROUTES (Students) ---
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/api/scan', methods=['POST'])
def scan_qr():
    data = request.json
    qr_token = data.get('qr_token')
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT session_id FROM QRCodeSessions WHERE qr_token = %s AND is_active = TRUE", (qr_token,))
        qr_data = cursor.fetchone()
        if not qr_data:
            return jsonify({"success": False, "message": "Invalid or inactive QR Code"}), 400
        return jsonify({"success": True, "session_id": qr_data['session_id'], "qr_token": qr_token})
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()

@app.route('/student-info')
def student_info():
    return render_template('student-info.html', session_id=request.args.get('session_id'), qr_token=request.args.get('qr_token'))

@app.route('/api/submit-attendance', methods=['POST'])
def submit_attendance():
    data = request.json
    if not isinstance(data, dict):
        return jsonify({"success": False, "message": "Attendance details are required."}), 400

    student_id = data.get('student_id')
    first_name = data.get('first_name')
    last_name = data.get('last_name')
    if not all(isinstance(value, str) for value in (student_id, first_name, last_name)):
        return jsonify({"success": False, "message": "Enter a valid 8-digit student ID, first name, and last name."}), 400

    student_id = student_id.strip()
    first_name = first_name.strip()
    last_name = last_name.strip()
    qr_token = data.get('qr_token')
    student_lat = data.get('lat')
    student_lng = data.get('lng')

    if (len(student_id) != 8 or not student_id.isdigit()
            or not first_name or len(first_name) > 50
            or not last_name or len(last_name) > 50):
        return jsonify({"success": False, "message": "Enter a valid 8-digit student ID, first name, and last name."}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT qr.session_id, cs.start_time, cs.end_time, cs.utc_offset_minutes,
                   cs.classroom_lat, cs.classroom_lng, cs.location_radius_meters
            FROM ClassSessions cs
            JOIN QRCodeSessions qr ON cs.session_id = qr.session_id
            WHERE qr.qr_token = %s AND qr.is_active = TRUE
        """, (qr_token,))
        session_data = cursor.fetchone()

        if not session_data: return jsonify({"success": False, "message": "Session not found."}), 400

        if not is_within_time_window(
            session_data['start_time'],
            session_data['end_time'],
            session_data['utc_offset_minutes'],
        ):
            return jsonify({"success": False, "message": "You are outside the allowed time window."}), 400

        if student_lat is None or student_lng is None:
            return jsonify({"success": False, "message": "Location access is required."}), 400

        if session_data['classroom_lat'] and session_data['classroom_lng']:
            distance = calculate_distance(student_lat, student_lng, session_data['classroom_lat'], session_data['classroom_lng'])
            if distance > session_data['location_radius_meters']:
                return jsonify({"success": False, "message": f"You are too far from the classroom ({int(distance)}m away)."}), 400

        session_id = session_data['session_id']
        cursor.execute("SELECT attendance_id FROM Attendance WHERE student_id = %s AND session_id = %s", (student_id, session_id))
        if cursor.fetchone():
            return jsonify({"success": False, "message": "You are already checked in for this session!"}), 400

        cursor.execute("""
            INSERT INTO Students (student_id, first_name, last_name)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE
                first_name = VALUES(first_name),
                last_name = VALUES(last_name)
        """, (student_id, first_name, last_name))
        cursor.execute("INSERT INTO Attendance (student_id, session_id, checkin_time, attendance_status, location_verified, qr_verified) VALUES (%s, %s, NOW(), 'Present', TRUE, TRUE)", (student_id, session_id))
        conn.commit()
        return jsonify({"success": True, "message": "Attendance recorded successfully!"})
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()

# --- SECURE ROUTES (Instructor) ---
@app.route('/instructor-login', methods=['GET', 'POST'])
def instructor_login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM Instructors WHERE email = %s", (email,))
            instructor = cursor.fetchone()
            password_hash = instructor.get('password_hash') if instructor else None
            if password_hash and check_password_hash(password_hash, password):
                session['instructor_id'] = instructor['instructor_id']
                session['instructor_name'] = instructor['first_name']
                return redirect(url_for('dashboard'))
            return render_template('instructor-login.html', error="Invalid email or password.")
        finally:
            if 'cursor' in locals(): cursor.close()
            if 'conn' in locals() and conn.is_connected(): conn.close()
    return render_template('instructor-login.html')

@app.route('/instructor-logout')
def instructor_logout():
    session.clear()
    return render_template('index.html')

@app.route('/generate-qr')
def generate_qr():
    if 'instructor_id' not in session: return redirect(url_for('instructor_login'))
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT qr_token FROM QRCodeSessions WHERE is_active = TRUE LIMIT 1")
        qr_data = cursor.fetchone()
        if not qr_data: return "No active QR session.", 404

        base_url = request.host_url.rstrip('/')
        qr_url = f"{base_url}/?token={qr_data['qr_token']}"

        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(qr_url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buf = BytesIO()
        img.save(buf)
        buf.seek(0)
        return send_file(buf, mimetype='image/png')
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()

@app.route('/dashboard')
def dashboard():
    if 'instructor_id' not in session: return redirect(url_for('instructor_login'))
    return render_template('dashboard.html', instructor_name=session.get('instructor_name'))

@app.route('/api/dashboard-data')
def get_dashboard_data():
    if 'instructor_id' not in session: return jsonify({"error": "Unauthorized"}), 401
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT session_id FROM QRCodeSessions WHERE is_active = TRUE LIMIT 1")
        active_session = cursor.fetchone()
        if not active_session: return jsonify([])

        cursor.execute("""
            SELECT s.student_id, s.first_name, s.last_name, a.checkin_time, a.attendance_status
            FROM Attendance a JOIN Students s ON a.student_id = s.student_id
            WHERE a.session_id = %s ORDER BY a.checkin_time DESC
        """, (active_session['session_id'],))
        records = cursor.fetchall()
        for r in records:
            if r['checkin_time']: r['checkin_time'] = r['checkin_time'].strftime('%I:%M:%S %p')
        return jsonify(records)
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()

@app.route('/api/export-csv')
def export_csv():
    if 'instructor_id' not in session: return redirect(url_for('instructor_login'))
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT session_id FROM QRCodeSessions WHERE is_active = TRUE LIMIT 1")
        active_session = cursor.fetchone()
        if not active_session: return "No active session.", 404

        cursor.execute("""
            SELECT s.student_id, s.first_name, s.last_name, a.checkin_time, a.attendance_status
            FROM Attendance a JOIN Students s ON a.student_id = s.student_id
            WHERE a.session_id = %s ORDER BY a.checkin_time DESC
        """, (active_session['session_id'],))
        records = cursor.fetchall()

        output = StringIO()
        writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)
        writer.writerow(['Student ID', 'First Name', 'Last Name', 'Check-in Time', 'Status'])
        for row in records: writer.writerow(row)
        output.seek(0)
        return Response(output.getvalue().encode('utf-8'), mimetype="text/csv", headers={"Content-disposition": "attachment; filename=attendance_report.csv"})
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()

@app.route('/setup')
def setup():
    if 'instructor_id' not in session: return redirect(url_for('instructor_login'))
    return render_template('setup.html')

@app.route('/api/create-session', methods=['POST'])
def create_session():
    if 'instructor_id' not in session:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.json
    course_code = data.get('course_code')
    course_name = data.get('course_name')
    start_time = data.get('start_time')
    end_time = data.get('end_time')
    location_name = data.get('location_name')
    radius = data.get('radius')
    lat = data.get('lat')
    lng = data.get('lng')
    utc_offset_minutes = data.get('utc_offset_minutes')
    try:
        utc_offset_minutes = int(utc_offset_minutes)
        if not -840 <= utc_offset_minutes <= 840:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "A valid local time zone offset is required."}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # Update the Course info
        cursor.execute("UPDATE Courses SET course_code = %s, course_name = %s WHERE course_id = 1", (course_code, course_name))

        # Deactivate old sessions
        cursor.execute("UPDATE QRCodeSessions SET is_active = FALSE WHERE is_active = TRUE")

        # Create the new Class Session
        cursor.execute("""
            INSERT INTO ClassSessions (
                course_id, session_date, start_time, end_time, classroom_location,
                location_radius_meters, classroom_lat, classroom_lng, utc_offset_minutes
            )
            VALUES (1, CURDATE(), %s, %s, %s, %s, %s, %s, %s)
        """, (start_time, end_time, location_name, radius, lat, lng, utc_offset_minutes))
        new_session_id = cursor.lastrowid

        # Generate the QR Token
        new_token = f"CSE350-{uuid.uuid4().hex[:8].upper()}"

        cursor.execute("""
            INSERT INTO QRCodeSessions (session_id, qr_token, generated_at, expires_at, is_active)
            VALUES (%s, %s, NOW(), ADDTIME(NOW(), '02:00:00'), TRUE)
        """, (new_session_id, new_token))

        conn.commit()
        return jsonify({"success": True, "session_id": new_session_id, "token": new_token})

    except Exception as e:
        print(f"START SESSION ERROR: {e}")
        return jsonify({"error": str(e)}), 500
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()

@app.route('/display-qr')
def display_qr():
    if 'instructor_id' not in session: return redirect(url_for('instructor_login'))
    return render_template('display-qr.html')

# --- DEVELOPER ROUTES (Only for you) ---
@app.route('/dev')
def dev_panel():
    return render_template('dev.html')

@app.route('/api/dev/reset-active-session', methods=['POST'])
def dev_reset_session():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT session_id FROM QRCodeSessions WHERE is_active = TRUE LIMIT 1")
        active = cursor.fetchone()
        if active:
            cursor.execute("DELETE FROM Attendance WHERE session_id = %s", (active['session_id'],))
            conn.commit()
            return jsonify({"success": True, "message": "Attendance records wiped."})
        return jsonify({"success": False, "message": "No active session found."})
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)