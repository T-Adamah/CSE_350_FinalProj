from hmac import compare_digest

from flask import Blueprint, current_app, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from attendance_app import database
from attendance_app.developer_auth import configured_admins, developer_credential_fingerprint
from attendance_app.security import active_session_query, developer_required


developer_bp = Blueprint('developer', __name__)


def _record_action(cursor, action, session_id):
    cursor.execute("""
        INSERT INTO DeveloperAuditLog (actor_email, action, session_id, occurred_at)
        VALUES (%s, %s, %s, UTC_TIMESTAMP())
    """, (session['developer_email'], action, session_id))


@developer_bp.route('/dev/login', methods=['GET', 'POST'])
def developer_login():
    admins = configured_admins()
    if not admins:
        return render_template('dev-login.html', unavailable=True), 503

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        password_hash = next(
            (stored_hash for address, stored_hash in admins.items() if compare_digest(email, address)),
            None,
        )
        try:
            authenticated = (
                bool(password_hash) and len(password) <= 128
                and check_password_hash(password_hash, password)
            )
        except (TypeError, ValueError):
            current_app.logger.error("A configured developer password hash is invalid.")
            authenticated = False
        if authenticated:
            session.clear()
            session.permanent = True
            session['developer_authenticated'] = True
            session['developer_email'] = email
            session['developer_credential_fingerprint'] = developer_credential_fingerprint(
                email,
                password_hash,
            )
            return redirect(url_for('developer.dev_panel'))
        return render_template('dev-login.html', error="Invalid developer credentials."), 401
    return render_template('dev-login.html')


@developer_bp.route('/dev/logout', methods=['POST'])
@developer_required
def developer_logout():
    session.clear()
    return redirect(url_for('developer.developer_login'))


@developer_bp.route('/dev')
@developer_required
def dev_panel():
    return render_template('dev.html', developer_email=session['developer_email'])


@developer_bp.route('/api/dev/audit')
@developer_required
def developer_audit():
    try:
        conn = database.get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT actor_email, action, session_id, occurred_at
            FROM DeveloperAuditLog
            ORDER BY audit_id DESC
            LIMIT 100
        """)
        records = cursor.fetchall()
        for record in records:
            if record['occurred_at']:
                record['occurred_at'] = record['occurred_at'].strftime('%Y-%m-%d %H:%M:%S UTC')
        return jsonify(records)
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()


@developer_bp.route('/api/dev/status')
@developer_required
def developer_status():
    try:
        conn = database.get_db_connection()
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
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()


@developer_bp.route('/api/dev/reset-active-session', methods=['POST'])
@developer_required
def dev_reset_session():
    try:
        conn = database.get_db_connection()
        cursor = conn.cursor(dictionary=True)
        query, params = active_session_query()
        cursor.execute(query, params)
        active = cursor.fetchone()
        if active:
            cursor.execute("DELETE FROM Attendance WHERE session_id = %s", (active['session_id'],))
            _record_action(cursor, 'attendance_reset', active['session_id'])
            conn.commit()
            return jsonify({"success": True, "message": "Attendance records wiped."})
        return jsonify({"success": False, "message": "No active session found."})
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()


@developer_bp.route('/api/dev/end-active-session', methods=['POST'])
@developer_required
def dev_end_active_session():
    try:
        conn = database.get_db_connection()
        cursor = conn.cursor(dictionary=True)
        query, params = active_session_query()
        cursor.execute(query, params)
        active = cursor.fetchone()
        if not active:
            return jsonify({"success": False, "message": "No active session found."}), 404
        cursor.execute(
            "UPDATE QRCodeSessions SET is_active = FALSE WHERE session_id = %s",
            (active['session_id'],),
        )
        _record_action(cursor, 'qr_session_ended', active['session_id'])
        conn.commit()
        return jsonify({"success": True, "message": "The active QR session has ended."})
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()
