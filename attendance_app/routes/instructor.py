import csv
import math
import re
import secrets
from datetime import datetime
from io import BytesIO, StringIO
from hmac import compare_digest

import qrcode
from flask import (
    Blueprint,
    Response,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from mysql.connector.errors import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from attendance_app import database
from attendance_app.security import (
    active_session_query,
    instructor_required,
    safe_csv_value,
    session_local_now,
)


instructor_bp = Blueprint('instructor', __name__)


@instructor_bp.route('/instructor-login', methods=['GET', 'POST'])
def instructor_login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        if len(email) > 100 or len(password) > 128:
            return render_template(
                'instructor-login.html',
                error="Invalid email or password.",
                registration_enabled=bool(current_app.config.get('INSTRUCTOR_INVITE_CODE')),
            ), 401
        try:
            conn = database.get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM Instructors WHERE email = %s", (email,))
            instructor = cursor.fetchone()
            password_hash = instructor.get('password_hash') if instructor else None
            if password_hash and check_password_hash(password_hash, password):
                session.clear()
                session.permanent = True
                session['instructor_id'] = instructor['instructor_id']
                session['instructor_name'] = instructor['first_name']
                return redirect(url_for('instructor.dashboard'))
            return render_template(
                'instructor-login.html',
                error="Invalid email or password.",
                registration_enabled=bool(current_app.config.get('INSTRUCTOR_INVITE_CODE')),
            ), 401
        finally:
            if 'cursor' in locals():
                cursor.close()
            if 'conn' in locals() and conn.is_connected():
                conn.close()
    return render_template(
        'instructor-login.html',
        registration_enabled=bool(current_app.config.get('INSTRUCTOR_INVITE_CODE')),
    )


@instructor_bp.route('/instructor-register', methods=['POST'])
def instructor_register():
    configured_invite = current_app.config.get('INSTRUCTOR_INVITE_CODE', '')
    supplied_invite = request.form.get('invite_code', '')
    if (not configured_invite or len(supplied_invite) > 256
            or not compare_digest(supplied_invite, configured_invite)):
        return render_template(
            'instructor-login.html',
            error="Registration requires a valid invitation code.",
            registration_enabled=bool(configured_invite),
        ), 403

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
            registration_enabled=True,
        ), 400

    conn = None
    cursor = None
    try:
        conn = database.get_db_connection()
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
                registration_enabled=True,
            ), 409
        current_app.logger.exception("Instructor account creation failed due to a database constraint.")
        return render_template(
            'instructor-login.html',
            error="We could not create your account right now. Please try again later.",
            registration_enabled=True,
        ), 500
    except Exception:
        if conn and conn.is_connected():
            conn.rollback()
        current_app.logger.exception("Instructor account creation failed.")
        return render_template(
            'instructor-login.html',
            error="We could not create your account right now. Please try again later.",
            registration_enabled=True,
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
    return redirect(url_for('instructor.dashboard'))


@instructor_bp.route('/instructor-logout', methods=['POST'])
def instructor_logout():
    session.clear()
    return redirect(url_for('instructor.instructor_login'))


@instructor_bp.route('/generate-qr')
@instructor_required
def generate_qr():
    try:
        conn = database.get_db_connection()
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
        if not qr_data:
            return "No active QR session.", 404

        base_url = request.host_url.rstrip('/')
        qr_url = f"{base_url}/?token={qr_data['qr_token']}"
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(qr_url)
        qr.make(fit=True)
        image = qr.make_image(fill_color="black", back_color="white")
        buffer = BytesIO()
        image.save(buffer)
        buffer.seek(0)
        return send_file(buffer, mimetype='image/png')
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()


@instructor_bp.route('/dashboard')
@instructor_required
def dashboard():
    return render_template('dashboard.html', instructor_name=session.get('instructor_name'))


@instructor_bp.route('/attendance-history')
@instructor_required
def attendance_history():
    return render_template('attendance-history.html')


def _validated_date_filter():
    start_date = request.args.get('from_date', '').strip()
    end_date = request.args.get('to_date', '').strip()
    try:
        if start_date:
            datetime.strptime(start_date, '%Y-%m-%d')
        if end_date:
            datetime.strptime(end_date, '%Y-%m-%d')
        if start_date and end_date and start_date > end_date:
            raise ValueError
    except ValueError:
        return None, None, jsonify({"error": "Enter a valid date range."}), 400
    return start_date, end_date, None, None


@instructor_bp.route('/api/attendance-history')
@instructor_required
def get_attendance_history():
    start_date, end_date, error, status = _validated_date_filter()
    if error:
        return error, status
    try:
        page = int(request.args.get('page', '1'))
        if page < 1 or page > 10000:
            raise ValueError
    except ValueError:
        return jsonify({"error": "Page must be a positive number."}), 400

    filters = ["c.instructor_id = %s"]
    params = [session['instructor_id']]
    if start_date:
        filters.append("cs.session_date >= %s")
        params.append(start_date)
    if end_date:
        filters.append("cs.session_date <= %s")
        params.append(end_date)

    limit = 100
    offset = (page - 1) * limit
    try:
        conn = database.get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(f"""
            SELECT a.student_id, a.first_name, a.last_name, a.checkin_time,
                   a.attendance_status, cs.session_id, cs.session_date,
                   c.course_code, c.course_name
            FROM Attendance a
            JOIN ClassSessions cs ON cs.session_id = a.session_id
            JOIN Courses c ON c.course_id = cs.course_id
            WHERE {' AND '.join(filters)}
            ORDER BY cs.session_date DESC, a.checkin_time DESC, a.attendance_id DESC
            LIMIT %s OFFSET %s
        """, (*params, limit + 1, offset))
        records = cursor.fetchall()
        has_more = len(records) > limit
        records = records[:limit]
        for record in records:
            if record['checkin_time']:
                record['checkin_time'] = record['checkin_time'].strftime('%I:%M:%S %p')
            if record['session_date']:
                record['session_date'] = record['session_date'].isoformat()
        return jsonify({"records": records, "page": page, "has_more": has_more})
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()


@instructor_bp.route('/api/dashboard-data')
@instructor_required
def get_dashboard_data():
    try:
        conn = database.get_db_connection()
        cursor = conn.cursor(dictionary=True)
        query, params = active_session_query(session['instructor_id'])
        cursor.execute(query, params)
        active_session = cursor.fetchone()
        if not active_session:
            return jsonify([])

        cursor.execute("""
            SELECT a.student_id, a.first_name, a.last_name, a.checkin_time, a.attendance_status
            FROM Attendance a
            WHERE a.session_id = %s ORDER BY a.checkin_time DESC
        """, (active_session['session_id'],))
        records = cursor.fetchall()
        for record in records:
            if record['checkin_time']:
                record['checkin_time'] = record['checkin_time'].strftime('%I:%M:%S %p')
        return jsonify(records)
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()


@instructor_bp.route('/api/export-csv')
@instructor_required
def export_csv():
    start_date, end_date, error, status = _validated_date_filter()
    if error:
        return error, status
    scope = request.args.get('scope', '')
    session_id = request.args.get('session_id', '')
    if scope not in {'', 'history'} or (scope == 'history' and session_id):
        return jsonify({"error": "Invalid export scope."}), 400

    try:
        conn = database.get_db_connection()
        cursor = conn.cursor(dictionary=True)
        if session_id:
            if not session_id.isdigit() or len(session_id) > 10:
                return jsonify({"error": "Invalid session ID."}), 400
            cursor.execute("""
                SELECT cs.session_id
                FROM ClassSessions cs
                JOIN Courses c ON c.course_id = cs.course_id
                WHERE cs.session_id = %s AND c.instructor_id = %s
            """, (int(session_id), session['instructor_id']))
            selected_session = cursor.fetchone()
            if not selected_session:
                return "Session not found.", 404
            filters = ["a.session_id = %s"]
            params = [selected_session['session_id']]
        elif scope == 'history':
            filters = ["c.instructor_id = %s"]
            params = [session['instructor_id']]
        else:
            query, active_params = active_session_query(session['instructor_id'])
            cursor.execute(query, active_params)
            active_session = cursor.fetchone()
            if not active_session:
                return "No active session.", 404
            filters = ["a.session_id = %s"]
            params = [active_session['session_id']]

        if start_date:
            filters.append("cs.session_date >= %s")
            params.append(start_date)
        if end_date:
            filters.append("cs.session_date <= %s")
            params.append(end_date)

        cursor.execute(f"""
            SELECT COUNT(*) AS record_count
            FROM Attendance a
            JOIN ClassSessions cs ON cs.session_id = a.session_id
            JOIN Courses c ON c.course_id = cs.course_id
            WHERE {' AND '.join(filters)}
        """, tuple(params))
        if cursor.fetchone()['record_count'] > 10000:
            return jsonify({"error": "The export is too large. Filter by date or export one session."}), 413

        cursor.execute("""
            SELECT a.student_id, a.first_name, a.last_name, a.checkin_time,
                   a.attendance_status, c.course_code, cs.session_date
            FROM Attendance a
            JOIN ClassSessions cs ON cs.session_id = a.session_id
            JOIN Courses c ON c.course_id = cs.course_id
            WHERE {}
            ORDER BY cs.session_date DESC, a.checkin_time DESC
        """.format(' AND '.join(filters)), tuple(params))
        records = cursor.fetchall()
        output = StringIO()
        writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)
        writer.writerow([
            'Student ID', 'First Name', 'Last Name', 'Check-in Time',
            'Status', 'Course Code', 'Session Date',
        ])
        for row in records:
            writer.writerow([safe_csv_value(value) for value in row.values()])
        output.seek(0)
        return Response(
            output.getvalue().encode('utf-8'),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=attendance_report.csv"},
        )
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()


@instructor_bp.route('/setup')
@instructor_required
def setup():
    return render_template('setup.html')


@instructor_bp.route('/api/create-session', methods=['POST'])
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
        return jsonify({
            "error": "Enter valid session times, a radius from 1 to 10,000 meters, and a valid GPS location."
        }), 400
    try:
        utc_offset_minutes = int(utc_offset_minutes)
        if not -840 <= utc_offset_minutes <= 840:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "A valid local time zone offset is required."}), 400

    try:
        conn = database.get_db_connection()
        cursor = conn.cursor(dictionary=True)
        session_local_datetime = session_local_now(utc_offset_minutes)
        semester = session_local_datetime.strftime('%B %Y')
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
            VALUES (%s, DATE(DATE_SUB(UTC_TIMESTAMP(), INTERVAL %s MINUTE)), %s, %s, %s, %s, %s, %s, %s)
        """, (
            course_id, utc_offset_minutes, start_time, end_time, location_name.strip(),
            radius, lat, lng, utc_offset_minutes,
        ))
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
        current_app.logger.exception("Class session creation failed.")
        return jsonify({"error": "The class session could not be created."}), 500
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()


@instructor_bp.route('/display-qr')
@instructor_required
def display_qr():
    return render_template('display-qr.html')
