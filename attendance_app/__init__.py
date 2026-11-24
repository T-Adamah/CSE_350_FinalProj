import os
import secrets
from datetime import timedelta
from hmac import compare_digest

from flask import Flask, jsonify, request, session
from werkzeug.middleware.proxy_fix import ProxyFix


def csrf_token():
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_urlsafe(32)
    return session['_csrf_token']


def create_app():
    app = Flask(
        __name__,
        template_folder=os.path.join(os.path.dirname(__file__), '..', 'templates'),
    )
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
        MAX_CONTENT_LENGTH=64 * 1024,
        RATE_LIMITING_ENABLED=True,
        INSTRUCTOR_INVITE_CODE=os.getenv('INSTRUCTOR_INVITE_CODE', '').strip(),
    )
    if os.getenv('RENDER'):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.context_processor(lambda: {'csrf_token': csrf_token})
    app.before_request(_protect_state_changes)
    from attendance_app.rate_limits import enforce_rate_limit
    app.before_request(enforce_rate_limit)

    from attendance_app.routes.developer import developer_bp
    from attendance_app.routes.instructor import instructor_bp
    from attendance_app.routes.public import public_bp
    from attendance_app.routes.health import health_bp

    app.register_blueprint(health_bp)
    app.register_blueprint(public_bp)
    app.register_blueprint(instructor_bp)
    app.register_blueprint(developer_bp)
    return app


def _protect_state_changes():
    if request.method not in {'POST', 'PUT', 'PATCH', 'DELETE'}:
        return
    if request.endpoint in {'public.scan_qr', 'public.submit_attendance'}:
        return

    expected = session.get('_csrf_token', '')
    supplied = request.form.get('_csrf_token') or request.headers.get('X-CSRF-Token', '')
    if not expected or not supplied or not compare_digest(expected, supplied):
        return jsonify({"error": "The request could not be verified. Refresh the page and try again."}), 400
