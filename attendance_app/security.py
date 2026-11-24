import math
from datetime import datetime, timedelta, timezone
from functools import wraps
from hmac import compare_digest

from flask import jsonify, redirect, request, session, url_for


def instructor_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if 'instructor_id' not in session:
            if request.path.startswith('/api/'):
                return jsonify({"error": "Unauthorized"}), 401
            return redirect(url_for('instructor.instructor_login'))
        return view(*args, **kwargs)
    return wrapped


def developer_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        email = session.get('developer_email')
        session_fingerprint = session.get('developer_credential_fingerprint')
        if session.get('developer_authenticated') and email and session_fingerprint:
            from attendance_app.developer_auth import (
                configured_admins,
                developer_credential_fingerprint,
            )

            password_hash = configured_admins().get(email)
            expected_fingerprint = (
                developer_credential_fingerprint(email, password_hash)
                if password_hash else ''
            )
            if expected_fingerprint and compare_digest(session_fingerprint, expected_fingerprint):
                return view(*args, **kwargs)

        if not session.get('developer_authenticated') or not email or not session_fingerprint:
            if request.path.startswith('/api/'):
                return jsonify({"error": "Unauthorized"}), 401
            return redirect(url_for('developer.developer_login'))
        if request.path.startswith('/api/'):
            return jsonify({"error": "Unauthorized"}), 401
        return redirect(url_for('developer.developer_login'))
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


def calculate_distance(lat1, lon1, lat2, lon2):
    earth_radius_meters = 6371000
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    delta_phi = math.radians(float(lat2) - float(lat1))
    delta_lambda = math.radians(float(lon2) - float(lon1))
    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    return earth_radius_meters * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def is_within_time_window(start_time, end_time, utc_offset_minutes, now_utc=None):
    offset = int(utc_offset_minutes)
    if not -840 <= offset <= 840:
        raise ValueError("Invalid UTC offset.")

    current_utc = now_utc or datetime.now(timezone.utc)
    local_now = (current_utc - timedelta(minutes=offset)).time()
    start = (datetime.min + start_time).time()
    end = (datetime.min + end_time).time()
    if start <= end:
        return start <= local_now <= end
    return local_now >= start or local_now <= end


def session_local_now(utc_offset_minutes, now_utc=None):
    offset = int(utc_offset_minutes)
    if not -840 <= offset <= 840:
        raise ValueError("Invalid UTC offset.")
    current_utc = now_utc or datetime.now(timezone.utc)
    return (current_utc - timedelta(minutes=offset)).replace(tzinfo=None)
