import hashlib
import hmac
import time
from datetime import timezone
from threading import Lock

from flask import current_app, jsonify, make_response, request
from mysql.connector import Error as MySQLError

from attendance_app.database import get_db_connection


RATE_LIMITS = {
    'instructor.instructor_login': (5, 15 * 60),
    'instructor.instructor_register': (5, 60 * 60),
    'developer.developer_login': (5, 15 * 60),
    'public.scan_qr': (300, 60),
    'public.submit_attendance': (180, 60),
    'instructor.create_session': (10, 60),
}
_cleanup_lock = Lock()
_last_cleanup = 0.0


def enforce_rate_limit():
    if not current_app.config['RATE_LIMITING_ENABLED']:
        return None

    rule = RATE_LIMITS.get(request.endpoint)
    if not rule:
        return None

    limit, window_seconds = rule
    address = request.remote_addr or 'unknown'
    secret = current_app.secret_key
    secret_bytes = secret.encode('utf-8') if isinstance(secret, str) else secret
    rate_key = hmac.new(
        secret_bytes,
        f'{request.endpoint}:{address}'.encode('utf-8'),
        hashlib.sha256,
    ).hexdigest()

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            INSERT INTO RequestRateLimits (rate_key, window_started_at, request_count)
            VALUES (%s, UTC_TIMESTAMP(), 1)
            ON DUPLICATE KEY UPDATE
                request_count = IF(
                    TIMESTAMPDIFF(SECOND, window_started_at, UTC_TIMESTAMP()) >= %s,
                    1,
                    request_count + 1
                ),
                window_started_at = IF(
                    TIMESTAMPDIFF(SECOND, window_started_at, UTC_TIMESTAMP()) >= %s,
                    UTC_TIMESTAMP(),
                    window_started_at
                )
        """, (rate_key, window_seconds, window_seconds))
        cursor.execute("""
            SELECT request_count, window_started_at
            FROM RequestRateLimits
            WHERE rate_key = %s
        """, (rate_key,))
        state = cursor.fetchone()
        global _last_cleanup
        now = time.monotonic()
        with _cleanup_lock:
            if now - _last_cleanup >= 3600:
                cursor.execute("""
                    DELETE FROM RequestRateLimits
                    WHERE window_started_at < DATE_SUB(UTC_TIMESTAMP(), INTERVAL 1 DAY)
                """)
                _last_cleanup = now
        connection.commit()
        if not state:
            raise RuntimeError("The rate limit record could not be read after updating it.")
    except MySQLError:
        current_app.logger.exception("The request rate-limit store is unavailable.")
        return jsonify({"error": "The service is temporarily unavailable."}), 503
    except RuntimeError:
        current_app.logger.exception("The request rate-limit state could not be verified.")
        return jsonify({"error": "The service is temporarily unavailable."}), 503
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

    if state['request_count'] <= limit:
        return None

    reset_at = int(state['window_started_at'].replace(tzinfo=timezone.utc).timestamp()) + window_seconds
    retry_after = max(1, reset_at - int(time.time()))
    if request.path.startswith('/api/'):
        response = make_response(jsonify({
            "error": "Too many requests. Please wait before trying again."
        }), 429)
    else:
        response = make_response(
            "Too many attempts. Please wait before trying again.",
            429,
        )
    response.headers['Retry-After'] = str(retry_after)
    return response
