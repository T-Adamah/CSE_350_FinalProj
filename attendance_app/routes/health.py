from flask import Blueprint, current_app, jsonify

from attendance_app import database


health_bp = Blueprint('health', __name__)


@health_bp.route('/health')
def health_check():
    connection = None
    cursor = None
    try:
        connection = database.get_db_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()
        cursor.execute("""
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_schema = DATABASE()
              AND table_name IN ('RequestRateLimits', 'DeveloperAuditLog')
        """)
        if cursor.fetchone()[0] != 2:
            return jsonify({"status": "unavailable"}), 503
        return jsonify({"status": "ok"})
    except Exception:
        current_app.logger.exception("Application readiness check failed.")
        return jsonify({"status": "unavailable"}), 503
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()
