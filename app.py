from flask import Flask, render_template, request, jsonify, send_file, Response, session, redirect, url_for
import mysql.connector
from mysql.connector.errors import IntegrityError
from datetime import datetime, timedelta, timezone
import qrcode
from io import BytesIO, StringIO
import csv
import math
import os
import re
import secrets
from functools import wraps
from hmac import compare_digest
from werkzeug.security import check_password_hash, generate_password_hash
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY')
if not app.secret_key:
    if os.getenv('RENDER'):
        raise RuntimeError("SECRET_KEY must be configured for the production service.")
    app.secret_key = secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=bool(os.getenv('RENDER')),
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
)


def csrf_token():
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_urlsafe(32)
    return session['_csrf_token']


@app.context_processor
def inject_csrf_token():
    return {'csrf_token': csrf_token}


@app.before_request
def protect_state_changes():
    if request.method not in {'POST', 'PUT', 'PATCH', 'DELETE'}:
        return
    if request.endpoint in {'scan_qr', 'submit_attendance'}:
        return

    expected = session.get('_csrf_token', '')
    supplied = request.form.get('_csrf_token') or request.headers.get('X-CSRF-Token', '')
    if not expected or not supplied or not compare_digest(expected, supplied):
        return jsonify({"error": "The request could not be verified. Refresh the page and try again."}), 400


def instructor_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if 'instructor_id' not in session:
            if request.path.startswith('/api/'):
                return jsonify({"error": "Unauthorized"}), 401
            return redirect(url_for('instructor_login'))
        return view(*args, **kwargs)
    return wrapped


def developer_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get('developer_authenticated'):
            if request.path.startswith('/api/'):
                return jsonify({"error": "Unauthorized"}), 401
            return redirect(url_for('developer_login'))
        return view(*args, **kwargs)
    return wrapped


def active_session_query(instructor_id=None):
    sql = """
        SELECT qr.session_id
        FROM QRCodeSessions qr
        JOIN ClassSessions cs ON cs.session_id = qr.session_id
        JOIN Courses c ON c.course_id = cs.course_id
        WHERE qr.is_active = TRUE AND qr.expires_at > NOW()
    """
    params = ()
    if instructor_id is not None:
        sql += " AND c.instructor_id = %s"
        params = (instructor_id,)
    sql += " ORDER BY qr.generated_at DESC LIMIT 1"
    return sql, params


def safe_csv_value(value):
    text = '' if value is None else str(value)
    if text.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')):
        return "'" + text
    return text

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
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"success": False, "message": "A QR token is required."}), 400
    qr_token = data.get('qr_token')
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT session_id
            FROM QRCodeSessions
            WHERE qr_token = %s AND is_active = TRUE AND expires_at > NOW()
        """, (qr_token,))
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
    data = request.get_json(silent=True)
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
            WHERE qr.qr_token = %s AND qr.is_active = TRUE AND qr.expires_at > NOW()
        """, (qr_token,))
        session_data = cursor.fetchone()

        if not session_data: return jsonify({"success": False, "message": "Session not found."}), 400

        if not is_within_time_window(
            session_data['start_time'],
            session_data['end_time'],
            session_data['utc_offset_minutes'],
        ):
            return jsonify({"success": False, "message": "You are outside the allowed time window."}), 400

        try:
            if isinstance(student_lat, bool) or isinstance(student_lng, bool):
                raise ValueError
            student_lat = float(student_lat)
            student_lng = float(student_lng)
            if (not math.isfinite(student_lat) or not math.isfinite(student_lng)
                    or not -90 <= student_lat <= 90 or not -180 <= student_lng <= 180):
                raise ValueError
        except (TypeError, ValueError):
            return jsonify({"success": False, "message": "Location access is required."}), 400

        if session_data['classroom_lat'] is not None and session_data['classroom_lng'] is not None:
            distance = calculate_distance(student_lat, student_lng, session_data['classroom_lat'], session_data['classroom_lng'])
            if distance > session_data['location_radius_meters']:
                return jsonify({"success": False, "message": f"You are too far from the classroom ({int(distance)}m away)."}), 400

        session_id = session_data['session_id']
        cursor.execute("SELECT attendance_id FROM Attendance WHERE student_id = %s AND session_id = %s", (student_id, session_id))
        if cursor.fetchone():
            return jsonify({"success": False, "message": "You are already checked in for this session!"}), 400

        cursor.execute("""
            INSERT IGNORE INTO Students (student_id) VALUES (%s)
        """, (student_id,))
        try:
            cursor.execute("""
                INSERT INTO Attendance (
                    student_id, session_id, first_name, last_name, checkin_time,
                    attendance_status, location_verified, qr_verified
                )
                VALUES (
                    %s, %s, %s, %s,
                    DATE_SUB(UTC_TIMESTAMP(), INTERVAL %s MINUTE),
                    'Present', TRUE, TRUE
                )
            """, (
                student_id,
                session_id,
                first_name,
                last_name,
                session_data['utc_offset_minutes'],
            ))
        except IntegrityError as error:
            if error.errno != 1062:
                raise
            conn.rollback()
            return jsonify({"success": False, "message": "You are already checked in for this session!"}), 400
        conn.commit()
        return jsonify({"success": True, "message": "Attendance recorded successfully!"})
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()

# --- SECURE ROUTES (Instructor) ---
@app.route('/instructor-login', methods=['GET', 'POST'])
def instructor_login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        if len(email) > 100 or len(password) > 128:
            return render_template('instructor-login.html', error="Invalid email or password."), 401
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM Instructors WHERE email = %s", (email,))
            instructor = cursor.fetchone()
            password_hash = instructor.get('password_hash') if instructor else None
            if password_hash and check_password_hash(password_hash, password):
                session.clear()
                session.permanent = True
                session['instructor_id'] = instructor['instructor_id']
                session['instructor_name'] = instructor['first_name']
                return redirect(url_for('dashboard'))
            return render_template('instructor-login.html', error="Invalid email or password."), 401
        finally:
            if 'cursor' in locals(): cursor.close()
            if 'conn' in locals() and conn.is_connected(): conn.close()
    return render_template('instructor-login.html')

@app.route('/instructor-register', methods=['POST'])
def instructor_register():
    first_name = request.form.get('first_name', '').strip()
    last_name = request.form.get('last_name', '').strip()
    email = request.form.get('email', '').strip().lower()
    password = request.form.get('password', '')

    if (not first_name or len(first_name) > 50
            or not last_name or len(last_name) > 50
            or len(email) > 100 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email)
            or not 12 <= len(password) <= 128):
        return render_template(
            'instructor-login.html',
            error="Enter your name, a valid email address, and a password with at least 12 characters.",
        ), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO Instructors (first_name, last_name, email, password_hash)
            VALUES (%s, %s, %s, %s)
        """, (first_name, last_name, email, generate_password_hash(password)))
        conn.commit()
        instructor_id = cursor.lastrowid
    except IntegrityError as error:
        if conn and conn.is_connected():
            conn.rollback()
        if error.errno == 1062:
            return render_template(
                'instructor-login.html',
                error="An account with that email already exists. Please log in instead.",
            ), 409
        app.logger.exception("Instructor account creation failed due to a database constraint.")
        return render_template(
            'instructor-login.html',
            error="We could not create your account right now. Please try again later.",
        ), 500
    except Exception:
        if conn and conn.is_connected():
            conn.rollback()
        app.logger.exception("Instructor account creation failed.")
        return render_template(
            'instructor-login.html',
            error="We could not create your account right now. Please try again later.",
        ), 500
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()

    session.clear()
    session.permanent = True
    session['instructor_id'] = instructor_id
    session['instructor_name'] = first_name
    return redirect(url_for('dashboard'))

@app.route('/instructor-logout', methods=['POST'])
def instructor_logout():
    session.clear()
    return redirect(url_for('instructor_login'))

@app.route('/generate-qr')
@instructor_required
def generate_qr():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT qr.qr_token
            FROM QRCodeSessions qr
            JOIN ClassSessions cs ON cs.session_id = qr.session_id
            JOIN Courses c ON c.course_id = cs.course_id
            WHERE qr.is_active = TRUE AND qr.expires_at > NOW()
              AND c.instructor_id = %s
            ORDER BY qr.generated_at DESC LIMIT 1
        """, (session['instructor_id'],))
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
@instructor_required
def dashboard():
    return render_template('dashboard.html', instructor_name=session.get('instructor_name'))

@app.route('/api/dashboard-data')
@instructor_required
def get_dashboard_data():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        query, params = active_session_query(session['instructor_id'])
        cursor.execute(query, params)
        active_session = cursor.fetchone()
        if not active_session: return jsonify([])

        cursor.execute("""
            SELECT a.student_id, a.first_name, a.last_name, a.checkin_time, a.attendance_status
            FROM Attendance a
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
@instructor_required
def export_csv():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        query, params = active_session_query(session['instructor_id'])
        cursor.execute(query, params)
        active_session = cursor.fetchone()
        if not active_session: return "No active session.", 404

        cursor.execute("""
            SELECT a.student_id, a.first_name, a.last_name, a.checkin_time, a.attendance_status
            FROM Attendance a
            WHERE a.session_id = %s ORDER BY a.checkin_time DESC
        """, (active_session['session_id'],))
        records = cursor.fetchall()

        output = StringIO()
        writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)
        writer.writerow(['Student ID', 'First Name', 'Last Name', 'Check-in Time', 'Status'])
        for row in records:
            writer.writerow([safe_csv_value(value) for value in row.values()])
        output.seek(0)
        return Response(output.getvalue().encode('utf-8'), mimetype="text/csv", headers={"Content-disposition": "attachment; filename=attendance_report.csv"})
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()

@app.route('/setup')
@instructor_required
def setup():
    return render_template('setup.html')

@app.route('/api/create-session', methods=['POST'])
@instructor_required
def create_session():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Session details are required."}), 400
    course_code = data.get('course_code')
    course_name = data.get('course_name')
    start_time = data.get('start_time')
    end_time = data.get('end_time')
    location_name = data.get('location_name')
    radius = data.get('radius')
    lat = data.get('lat')
    lng = data.get('lng')
    utc_offset_minutes = data.get('utc_offset_minutes')
    if (not isinstance(course_code, str) or not course_code.strip() or len(course_code.strip()) > 20
            or not isinstance(course_name, str) or not course_name.strip() or len(course_name.strip()) > 100
            or not isinstance(location_name, str) or not location_name.strip() or len(location_name.strip()) > 100):
        return jsonify({"error": "Enter a valid course code, course name, and classroom location."}), 400
    try:
        start_time = datetime.strptime(start_time, '%H:%M').time()
        end_time = datetime.strptime(end_time, '%H:%M').time()
        if isinstance(radius, bool) or not re.fullmatch(r'\d+', str(radius)):
            raise ValueError
        radius = int(radius)
        if isinstance(lat, bool) or isinstance(lng, bool):
            raise ValueError
        lat = float(lat)
        lng = float(lng)
        if (not 1 <= radius <= 10000 or not math.isfinite(lat) or not math.isfinite(lng)
                or not -90 <= lat <= 90 or not -180 <= lng <= 180):
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "Enter valid session times, a radius from 1 to 10,000 meters, and a valid GPS location."}), 400
    try:
        utc_offset_minutes = int(utc_offset_minutes)
        if not -840 <= utc_offset_minutes <= 840:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "A valid local time zone offset is required."}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        semester = datetime.now().strftime('%B %Y')
        cursor.execute("""
            SELECT course_id FROM Courses
            WHERE instructor_id = %s AND course_code = %s
              AND course_name = %s AND semester = %s
            ORDER BY course_id LIMIT 1
        """, (session['instructor_id'], course_code.strip(), course_name.strip(), semester))
        course = cursor.fetchone()
        if course:
            course_id = course['course_id']
        else:
            cursor.execute("""
                INSERT INTO Courses (course_code, course_name, instructor_id, semester)
                VALUES (%s, %s, %s, %s)
            """, (course_code.strip(), course_name.strip(), session['instructor_id'], semester))
            course_id = cursor.lastrowid

        cursor.execute("""
            UPDATE QRCodeSessions qr
            JOIN ClassSessions cs ON cs.session_id = qr.session_id
            JOIN Courses c ON c.course_id = cs.course_id
            SET qr.is_active = FALSE
            WHERE qr.is_active = TRUE AND c.instructor_id = %s
        """, (session['instructor_id'],))

        cursor.execute("""
            INSERT INTO ClassSessions (
                course_id, session_date, start_time, end_time, classroom_location,
                location_radius_meters, classroom_lat, classroom_lng, utc_offset_minutes
            )
            VALUES (%s, CURDATE(), %s, %s, %s, %s, %s, %s, %s)
        """, (course_id, start_time, end_time, location_name.strip(), radius, lat, lng, utc_offset_minutes))
        new_session_id = cursor.lastrowid

        new_token = f"CSE350-{secrets.token_urlsafe(32)}"

        cursor.execute("""
            INSERT INTO QRCodeSessions (session_id, qr_token, generated_at, expires_at, is_active)
            VALUES (%s, %s, NOW(), ADDTIME(NOW(), '02:00:00'), TRUE)
        """, (new_session_id, new_token))

        conn.commit()
        return jsonify({"success": True, "session_id": new_session_id, "token": new_token})

    except Exception:
        if 'conn' in locals() and conn.is_connected():
            conn.rollback()
        app.logger.exception("Class session creation failed.")
        return jsonify({"error": "The class session could not be created."}), 500
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()

@app.route('/display-qr')
@instructor_required
def display_qr():
    return render_template('display-qr.html')

# --- Developer console (separate credentials configured in environment) ---
@app.route('/dev/login', methods=['GET', 'POST'])
def developer_login():
    admin_email = os.getenv('DEV_ADMIN_EMAIL', '').strip().lower()
    admin_password_hash = os.getenv('DEV_ADMIN_PASSWORD_HASH', '')
    if not admin_email or not admin_password_hash:
        return render_template('dev-login.html', unavailable=True), 503

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        if (len(password) <= 128 and compare_digest(email, admin_email)
                and check_password_hash(admin_password_hash, password)):
            session.clear()
            session.permanent = True
            session['developer_authenticated'] = True
            return redirect(url_for('dev_panel'))
        return render_template('dev-login.html', error="Invalid developer credentials."), 401
    return render_template('dev-login.html')

@app.route('/dev/logout', methods=['POST'])
@developer_required
def developer_logout():
    session.clear()
    return redirect(url_for('developer_login'))

@app.route('/dev')
@developer_required
def dev_panel():
    return render_template('dev.html')

@app.route('/api/dev/status')
@developer_required
def developer_status():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        query, params = active_session_query()
        cursor.execute(query, params)
        active = cursor.fetchone()
        if not active:
            return jsonify({"active_session": None, "attendance_count": 0})

        cursor.execute("""
            SELECT cs.session_id, c.course_code, c.course_name, cs.session_date,
                   COUNT(a.attendance_id) AS attendance_count
            FROM ClassSessions cs
            JOIN Courses c ON c.course_id = cs.course_id
            JOIN QRCodeSessions qr ON qr.session_id = cs.session_id
            LEFT JOIN Attendance a ON a.session_id = cs.session_id
            WHERE qr.session_id = %s AND qr.is_active = TRUE AND qr.expires_at > NOW()
            GROUP BY cs.session_id, c.course_code, c.course_name, cs.session_date
        """, (active['session_id'],))
        return jsonify({"active_session": cursor.fetchone()})
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()

@app.route('/api/dev/reset-active-session', methods=['POST'])
@developer_required
def dev_reset_session():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        query, params = active_session_query()
        cursor.execute(query, params)
        active = cursor.fetchone()
        if active:
            cursor.execute("DELETE FROM Attendance WHERE session_id = %s", (active['session_id'],))
            conn.commit()
            return jsonify({"success": True, "message": "Attendance records wiped."})
        return jsonify({"success": False, "message": "No active session found."})
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()

@app.route('/api/dev/end-active-session', methods=['POST'])
@developer_required
def dev_end_active_session():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        query, params = active_session_query()
        cursor.execute(query, params)
        active = cursor.fetchone()
        if not active:
            return jsonify({"success": False, "message": "No active session found."}), 404
        cursor.execute("UPDATE QRCodeSessions SET is_active = FALSE WHERE session_id = %s", (active['session_id'],))
        conn.commit()
        return jsonify({"success": True, "message": "The active QR session has ended."})
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()

if __name__ == '__main__':
    app.run(
        debug=os.getenv('FLASK_DEBUG', '').lower() in {'1', 'true', 'yes'},
        host='0.0.0.0',
        port=int(os.getenv('PORT', '5000')),
    )