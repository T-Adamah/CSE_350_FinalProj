import math

from flask import Blueprint, jsonify, render_template, request
from mysql.connector.errors import IntegrityError

from attendance_app import database
from attendance_app.security import calculate_distance, is_within_time_window


public_bp = Blueprint('public', __name__)


@public_bp.route('/')
def home():
    return render_template('index.html')


@public_bp.route('/api/scan', methods=['POST'])
def scan_qr():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"success": False, "message": "A QR token is required."}), 400

    try:
        conn = database.get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT session_id
            FROM QRCodeSessions
            WHERE qr_token = %s AND is_active = TRUE AND expires_at > NOW()
        """, (data.get('qr_token'),))
        qr_data = cursor.fetchone()
        if not qr_data:
            return jsonify({"success": False, "message": "Invalid or inactive QR Code"}), 400
        return jsonify({
            "success": True,
            "session_id": qr_data['session_id'],
            "qr_token": data.get('qr_token'),
        })
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()


@public_bp.route('/student-info')
def student_info():
    return render_template(
        'student-info.html',
        session_id=request.args.get('session_id'),
        qr_token=request.args.get('qr_token'),
    )


@public_bp.route('/api/submit-attendance', methods=['POST'])
def submit_attendance():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"success": False, "message": "Attendance details are required."}), 400

    student_id, first_name, last_name = (
        data.get('student_id'),
        data.get('first_name'),
        data.get('last_name'),
    )
    if not all(isinstance(value, str) for value in (student_id, first_name, last_name)):
        return jsonify({
            "success": False,
            "message": "Enter a valid 8-digit student ID, first name, and last name.",
        }), 400

    student_id, first_name, last_name = (
        student_id.strip(),
        first_name.strip(),
        last_name.strip(),
    )
    if (len(student_id) != 8 or not student_id.isdigit()
            or not first_name or len(first_name) > 50
            or not last_name or len(last_name) > 50):
        return jsonify({
            "success": False,
            "message": "Enter a valid 8-digit student ID, first name, and last name.",
        }), 400

    try:
        conn = database.get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT qr.session_id, cs.start_time, cs.end_time, cs.utc_offset_minutes,
                   cs.classroom_lat, cs.classroom_lng, cs.location_radius_meters
            FROM ClassSessions cs
            JOIN QRCodeSessions qr ON cs.session_id = qr.session_id
            WHERE qr.qr_token = %s AND qr.is_active = TRUE AND qr.expires_at > NOW()
        """, (data.get('qr_token'),))
        session_data = cursor.fetchone()

        if not session_data:
            return jsonify({"success": False, "message": "Session not found."}), 400
        if not is_within_time_window(
            session_data['start_time'],
            session_data['end_time'],
            session_data['utc_offset_minutes'],
        ):
            return jsonify({
                "success": False,
                "message": "You are outside the allowed time window.",
            }), 400

        try:
            student_lat, student_lng = data.get('lat'), data.get('lng')
            if isinstance(student_lat, bool) or isinstance(student_lng, bool):
                raise ValueError
            student_lat, student_lng = float(student_lat), float(student_lng)
            if (not all(map(math.isfinite, (student_lat, student_lng)))
                    or not -90 <= student_lat <= 90 or not -180 <= student_lng <= 180):
                raise ValueError
        except (TypeError, ValueError):
            return jsonify({"success": False, "message": "Location access is required."}), 400

        if session_data['classroom_lat'] is not None and session_data['classroom_lng'] is not None:
            distance = calculate_distance(
                student_lat,
                student_lng,
                session_data['classroom_lat'],
                session_data['classroom_lng'],
            )
            if distance > session_data['location_radius_meters']:
                return jsonify({
                    "success": False,
                    "message": f"You are too far from the classroom ({int(distance)}m away).",
                }), 400

        session_id = session_data['session_id']
        cursor.execute(
            "SELECT attendance_id FROM Attendance WHERE student_id = %s AND session_id = %s",
            (student_id, session_id),
        )
        if cursor.fetchone():
            return jsonify({
                "success": False,
                "message": "You are already checked in for this session!",
            }), 400

        cursor.execute("INSERT IGNORE INTO Students (student_id) VALUES (%s)", (student_id,))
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
            return jsonify({
                "success": False,
                "message": "You are already checked in for this session!",
            }), 400

        conn.commit()
        return jsonify({"success": True, "message": "Attendance recorded successfully!"})
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()
