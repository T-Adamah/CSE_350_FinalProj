import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
from werkzeug.security import generate_password_hash
import app as app_module
from attendance_app import rate_limits
from attendance_app.routes import instructor as instructor_routes
from attendance_app.routes import public as public_routes
from attendance_app.routes import health as health_routes
from attendance_app.developer_auth import developer_credential_fingerprint
from attendance_app.security import session_local_now

app = app_module.app

def test_time_window_uses_configured_local_utc_offset():
    start = timedelta(hours=9)
    end = timedelta(hours=10)
    now_utc = datetime(2026, 11, 23, 14, 30, tzinfo=timezone.utc)

    assert app_module.is_within_time_window(start, end, 300, now_utc)

def test_time_window_rejects_time_outside_configured_local_window():
    start = timedelta(hours=9)
    end = timedelta(hours=10)
    now_utc = datetime(2026, 11, 23, 15, 30, tzinfo=timezone.utc)

    assert not app_module.is_within_time_window(start, end, 300, now_utc)

def test_time_window_supports_sessions_crossing_midnight():
    start = timedelta(hours=23)
    end = timedelta(hours=1)
    now_utc = datetime(2026, 11, 24, 5, 30, tzinfo=timezone.utc)

    assert app_module.is_within_time_window(start, end, 300, now_utc)


def test_session_local_datetime_handles_date_boundaries():
    now_utc = datetime(2026, 11, 1, 2, 30, tzinfo=timezone.utc)

    assert session_local_now(300, now_utc) == datetime(2026, 10, 31, 21, 30)

def test_attendance_saves_submitted_details_to_session_and_uses_qr_session(client, monkeypatch):
    cursor = Mock()
    cursor.fetchone.side_effect = [
        {
            'session_id': 42,
            'start_time': timedelta(hours=9),
            'end_time': timedelta(hours=10),
            'utc_offset_minutes': 300,
            'classroom_lat': None,
            'classroom_lng': None,
            'location_radius_meters': 100,
        },
        None,
    ]
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(public_routes.database, 'get_db_connection', lambda: connection)
    monkeypatch.setattr(public_routes, 'is_within_time_window', lambda *args: True)

    response = client.post('/api/submit-attendance', json={
        'student_id': '12345678',
        'first_name': '  Alex ',
        'last_name': ' Rivera  ',
        'session_id': 1,
        'qr_token': 'CURRENT-SESSION',
        'lat': 0,
        'lng': 0,
    })

    assert response.status_code == 200
    assert response.json['success'] is True
    student_insert = cursor.execute.call_args_list[2]
    assert 'INSERT IGNORE INTO Students' in student_insert.args[0]
    assert student_insert.args[1] == ('12345678',)
    attendance_insert = cursor.execute.call_args_list[3]
    assert 'first_name, last_name' in attendance_insert.args[0]
    assert 'UTC_TIMESTAMP()' in attendance_insert.args[0]
    assert 'DATE_SUB' in attendance_insert.args[0]
    assert attendance_insert.args[1] == ('12345678', 42, 'Alex', 'Rivera', 300)
    connection.commit.assert_called_once()

def test_attendance_rejects_invalid_student_details(client):
    response = client.post('/api/submit-attendance', json={
        'student_id': '123',
        'first_name': '',
        'last_name': 'Student',
        'qr_token': 'CURRENT-SESSION',
    })

    assert response.status_code == 400
    assert 'valid 8-digit student ID' in response.json['message']


def test_attendance_enforces_configured_classroom_radius(client, monkeypatch):
    cursor = Mock()
    cursor.fetchone.return_value = {
        'session_id': 42,
        'start_time': timedelta(hours=9),
        'end_time': timedelta(hours=10),
        'utc_offset_minutes': 300,
        'classroom_lat': 42.0,
        'classroom_lng': -71.0,
        'location_radius_meters': 100,
    }
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(public_routes.database, 'get_db_connection', lambda: connection)
    monkeypatch.setattr(public_routes, 'is_within_time_window', lambda *args: True)

    response = client.post('/api/submit-attendance', json={
        'student_id': '12345678',
        'first_name': 'Alex',
        'last_name': 'Rivera',
        'qr_token': 'CURRENT-SESSION',
        'lat': 0.0,
        'lng': 0.0,
    })

    assert response.status_code == 400
    assert 'too far from the classroom' in response.json['message']
    assert cursor.execute.call_count == 1

def post_with_csrf(client, path, data):
    token = 'unit-test-csrf-token'
    with client.session_transaction() as browser_session:
        browser_session['_csrf_token'] = token
    return client.post(path, data={**data, '_csrf_token': token})

@pytest.fixture
def client():
    # Set up the test client
    app.config['TESTING'] = True
    app.config['RATE_LIMITING_ENABLED'] = False
    app.config['INSTRUCTOR_INVITE_CODE'] = 'test-invite-code'
    with app.test_client() as client:
        yield client

def test_home_page(client):
    """Test that the scanner page loads."""
    response = client.get('/')
    assert response.status_code == 200

def test_login_page(client):
    """Test that the login page loads."""
    response = client.get('/instructor-login')
    assert response.status_code == 200

def test_dashboard_protected(client):
    """Test that unauthenticated users are redirected away from the dashboard."""
    response = client.get('/dashboard')
    assert response.status_code == 302 # 302 is a redirect


def test_attendance_history_page_requires_instructor_authentication(client):
    assert client.get('/attendance-history').status_code == 302
    with client.session_transaction() as browser_session:
        browser_session['instructor_id'] = 53

    response = client.get('/attendance-history')

    assert response.status_code == 200
    assert b'Attendance History' in response.data

def test_login_rejects_instructor_without_password_hash(client, monkeypatch):
    cursor = Mock()
    cursor.fetchone.return_value = {
        'instructor_id': 1,
        'first_name': 'Sample',
    }
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(instructor_routes.database, 'get_db_connection', lambda: connection)

    response = post_with_csrf(client, '/instructor-login', {
        'email': 'legacy@example.edu',
        'password': 'test-login-secret',
    })

    assert response.status_code == 401
    assert b'Invalid email or password.' in response.data

def test_login_accepts_valid_password_hash(client, monkeypatch):
    cursor = Mock()
    cursor.fetchone.return_value = {
        'instructor_id': 1,
        'first_name': 'Sample',
        'password_hash': generate_password_hash('test-login-secret'),
    }
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(instructor_routes.database, 'get_db_connection', lambda: connection)

    response = post_with_csrf(client, '/instructor-login', {
        'email': 'instructor@example.edu',
        'password': 'test-login-secret',
    })

    assert response.status_code == 302
    with client.session_transaction() as browser_session:
        assert browser_session['instructor_id'] == 1

def test_invalid_qr_scan(client, monkeypatch):
    """Test that an invalid token is rejected by the API."""
    cursor = Mock()
    cursor.fetchone.return_value = None
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(public_routes.database, 'get_db_connection', lambda: connection)
    response = client.post('/api/scan', json={'qr_token': 'FAKE-TOKEN-123'})
    assert response.status_code == 400
    assert b'Invalid or inactive QR Code' in response.data
    assert 'expires_at > NOW()' in cursor.execute.call_args.args[0]

def test_registration_rejects_short_password_before_database_access(client, monkeypatch):
    monkeypatch.setattr(
        instructor_routes.database,
        'get_db_connection',
        lambda: pytest.fail("database must not be accessed"),
    )
    response = post_with_csrf(client, '/instructor-register', {
        'first_name': 'Alex',
        'last_name': 'Rivera',
        'email': 'alex@example.edu',
        'invite_code': 'test-invite-code',
        'password': 'short',
    })
    assert response.status_code == 400

def test_registration_hashes_password_and_starts_instructor_session(client, monkeypatch):
    cursor = Mock()
    cursor.lastrowid = 17
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(instructor_routes.database, 'get_db_connection', lambda: connection)

    response = post_with_csrf(client, '/instructor-register', {
        'first_name': 'Alex',
        'last_name': 'Rivera',
        'email': 'Alex@example.edu',
        'invite_code': 'test-invite-code',
        'password': 'a-long-test-password',
    })
    password_hash = cursor.execute.call_args.args[1][3]
    assert response.status_code == 302
    assert app_module.check_password_hash(password_hash, 'a-long-test-password')
    assert cursor.execute.call_args.args[1][:3] == ('Alex', 'Rivera', 'alex@example.edu')
    connection.commit.assert_called_once()
    with client.session_transaction() as browser_session:
        assert browser_session['instructor_id'] == 17

def test_state_changing_instructor_form_requires_csrf(client):
    response = client.post('/instructor-register', data={
        'first_name': 'Alex',
        'last_name': 'Rivera',
        'email': 'alex@example.edu',
        'password': 'a-long-test-password',
    })
    assert response.status_code == 400
    assert 'could not be verified' in response.json['error']


def test_registration_requires_invitation_code(client):
    client.application.config['INSTRUCTOR_INVITE_CODE'] = ''
    response = post_with_csrf(client, '/instructor-register', {
        'first_name': 'Alex',
        'last_name': 'Rivera',
        'email': 'alex@example.edu',
        'invite_code': 'wrong',
        'password': 'a-long-test-password',
    })
    assert response.status_code == 403
    assert b'Registration requires a valid invitation code.' in response.data


def test_rate_limit_returns_429_and_retry_after(client, monkeypatch):
    cursor = Mock()
    cursor.fetchone.return_value = {
        'request_count': 6,
        'window_started_at': datetime.now(timezone.utc).replace(tzinfo=None),
    }
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(rate_limits, 'get_db_connection', lambda: connection)
    monkeypatch.setattr(rate_limits.time, 'monotonic', lambda: 10**9)
    client.application.config['RATE_LIMITING_ENABLED'] = True
    token = 'unit-test-csrf-token'
    with client.session_transaction() as browser_session:
        browser_session['_csrf_token'] = token

    response = client.post('/instructor-login', data={
        '_csrf_token': token,
        'email': 'instructor@example.edu',
        'password': 'incorrect-password',
    })

    assert response.status_code == 429
    assert int(response.headers['Retry-After']) > 0
    connection.commit.assert_called_once()


def test_rate_limit_fails_closed_when_database_store_is_unavailable(client, monkeypatch):
    def fail_connection():
        raise rate_limits.MySQLError("database unavailable")

    monkeypatch.setattr(rate_limits, 'get_db_connection', fail_connection)
    client.application.config['RATE_LIMITING_ENABLED'] = True
    token = 'unit-test-csrf-token'
    with client.session_transaction() as browser_session:
        browser_session['_csrf_token'] = token

    response = client.post('/instructor-login', data={
        '_csrf_token': token,
        'email': 'instructor@example.edu',
        'password': 'incorrect-password',
    })

    assert response.status_code == 503

def test_instructor_dashboard_query_is_scoped_to_logged_in_instructor(client, monkeypatch):
    cursor = Mock()
    cursor.fetchone.return_value = {'session_id': 42}
    cursor.fetchall.return_value = []
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(instructor_routes.database, 'get_db_connection', lambda: connection)
    with client.session_transaction() as browser_session:
        browser_session['instructor_id'] = 53

    response = client.get('/api/dashboard-data')
    assert response.status_code == 200
    first_query = cursor.execute.call_args_list[0]
    assert 'c.instructor_id = %s' in first_query.args[0]
    assert first_query.args[1] == (53,)


def test_attendance_history_is_instructor_scoped_and_paginated(client, monkeypatch):
    cursor = Mock()
    cursor.fetchall.return_value = [{
        'student_id': '12345678',
        'first_name': 'Alex',
        'last_name': 'Rivera',
        'checkin_time': datetime(2026, 11, 23, 9, 15),
        'attendance_status': 'Present',
        'session_id': 42,
        'session_date': datetime(2026, 11, 23).date(),
        'course_code': 'CSE350',
        'course_name': 'Software Engineering',
    }]
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(instructor_routes.database, 'get_db_connection', lambda: connection)
    with client.session_transaction() as browser_session:
        browser_session['instructor_id'] = 53

    response = client.get('/api/attendance-history?from_date=2026-11-01&to_date=2026-11-30')

    assert response.status_code == 200
    assert response.json['records'][0]['session_id'] == 42
    assert response.json['records'][0]['session_date'] == '2026-11-23'
    assert response.json['has_more'] is False
    query = cursor.execute.call_args.args[0]
    assert 'c.instructor_id = %s' in query
    assert 'cs.session_date >= %s' in query
    assert 'cs.session_date <= %s' in query
    assert cursor.execute.call_args.args[1][:3] == (53, '2026-11-01', '2026-11-30')


def test_attendance_history_rejects_invalid_date_range_before_database_access(client, monkeypatch):
    monkeypatch.setattr(
        instructor_routes.database,
        'get_db_connection',
        lambda: pytest.fail("database must not be accessed"),
    )
    with client.session_transaction() as browser_session:
        browser_session['instructor_id'] = 53

    response = client.get('/api/attendance-history?from_date=2026-12-01&to_date=2026-11-01')

    assert response.status_code == 400
    assert response.json['error'] == 'Enter a valid date range.'


def test_health_check_reports_database_readiness(client, monkeypatch):
    cursor = Mock()
    cursor.fetchone.side_effect = [(1,), (2,)]
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(health_routes.database, 'get_db_connection', lambda: connection)

    response = client.get('/health')

    assert response.status_code == 200
    assert response.json == {'status': 'ok'}
    assert cursor.execute.call_count == 2
    assert cursor.execute.call_args_list[0].args[0] == 'SELECT 1'
    assert 'information_schema.tables' in cursor.execute.call_args_list[1].args[0]


def test_health_check_returns_503_when_required_tables_are_missing(client, monkeypatch):
    cursor = Mock()
    cursor.fetchone.side_effect = [(1,), (1,)]
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(health_routes.database, 'get_db_connection', lambda: connection)

    response = client.get('/health')

    assert response.status_code == 503
    assert response.json == {'status': 'unavailable'}


def test_health_check_returns_503_when_database_is_unavailable(client, monkeypatch):
    def fail_connection():
        raise health_routes.database.mysql.connector.Error("database unavailable")

    monkeypatch.setattr(health_routes.database, 'get_db_connection', fail_connection)

    response = client.get('/health')

    assert response.status_code == 503
    assert response.json == {'status': 'unavailable'}


def test_session_date_uses_instructor_local_date(client, monkeypatch):
    cursor = Mock()
    cursor.fetchone.return_value = None
    cursor.lastrowid = 42
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(instructor_routes.database, 'get_db_connection', lambda: connection)
    token = 'unit-test-csrf-token'
    with client.session_transaction() as browser_session:
        browser_session['instructor_id'] = 53
        browser_session['_csrf_token'] = token

    response = client.post('/api/create-session', headers={'X-CSRF-Token': token}, json={
        'course_code': 'CSE350',
        'course_name': 'Software Engineering',
        'start_time': '09:00',
        'end_time': '10:00',
        'location_name': 'Classroom',
        'radius': 100,
        'lat': 42.0,
        'lng': -71.0,
        'utc_offset_minutes': 300,
    })

    assert response.status_code == 200
    session_insert = cursor.execute.call_args_list[3]
    assert 'DATE(DATE_SUB(UTC_TIMESTAMP(), INTERVAL %s MINUTE))' in session_insert.args[0]
    assert session_insert.args[1][1] == 300


def test_history_csv_export_is_scoped_and_contains_historical_records(client, monkeypatch):
    cursor = Mock()
    cursor.fetchone.return_value = {'record_count': 1}
    cursor.fetchall.return_value = [{
        'student_id': '12345678',
        'first_name': 'Alex',
        'last_name': 'Rivera',
        'checkin_time': datetime(2026, 11, 23, 9, 15),
        'attendance_status': 'Present',
        'course_code': 'CSE350',
        'session_date': datetime(2026, 11, 23).date(),
    }]
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(instructor_routes.database, 'get_db_connection', lambda: connection)
    with client.session_transaction() as browser_session:
        browser_session['instructor_id'] = 53

    response = client.get('/api/export-csv?scope=history&from_date=2026-11-01')

    assert response.status_code == 200
    assert b'Session Date' in response.data
    assert b'CSE350' in response.data
    assert 'c.instructor_id = %s' in cursor.execute.call_args_list[0].args[0]
    assert cursor.execute.call_args_list[0].args[1] == (53, '2026-11-01')


def test_csv_export_rejects_another_instructors_session(client, monkeypatch):
    cursor = Mock()
    cursor.fetchone.return_value = None
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(instructor_routes.database, 'get_db_connection', lambda: connection)
    with client.session_transaction() as browser_session:
        browser_session['instructor_id'] = 53

    response = client.get('/api/export-csv?session_id=99')

    assert response.status_code == 404
    assert 'c.instructor_id = %s' in cursor.execute.call_args.args[0]
    assert cursor.execute.call_args.args[1] == (99, 53)


def test_developer_reset_records_authenticated_actor(client, monkeypatch):
    password_hash = generate_password_hash('developer-test-password')
    monkeypatch.setenv('DEV_ADMIN_EMAIL', 'admin@example.edu')
    monkeypatch.setenv('DEV_ADMIN_PASSWORD_HASH', password_hash)
    cursor = Mock()
    cursor.fetchone.return_value = {'session_id': 42}
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(
        'attendance_app.routes.developer.database.get_db_connection',
        lambda: connection,
    )
    token = 'unit-test-csrf-token'
    with client.application.app_context():
        fingerprint = developer_credential_fingerprint('admin@example.edu', password_hash)
    with client.session_transaction() as browser_session:
        browser_session['_csrf_token'] = token
        browser_session['developer_authenticated'] = True
        browser_session['developer_email'] = 'admin@example.edu'
        browser_session['developer_credential_fingerprint'] = fingerprint

    response = client.post('/api/dev/reset-active-session', headers={'X-CSRF-Token': token})

    assert response.status_code == 200
    audit_call = cursor.execute.call_args_list[-1]
    assert 'INSERT INTO DeveloperAuditLog' in audit_call.args[0]
    assert audit_call.args[1] == ('admin@example.edu', 'attendance_reset', 42)
    connection.commit.assert_called_once()

def test_developer_console_and_api_require_separate_authentication(client):
    assert client.get('/dev').status_code == 302
    with client.session_transaction() as browser_session:
        browser_session['_csrf_token'] = 'unit-test-csrf-token'
    response = client.post('/api/dev/reset-active-session', headers={
        'X-CSRF-Token': 'unit-test-csrf-token',
    })
    assert response.status_code == 401

def test_developer_login_disabled_without_configured_credentials(client, monkeypatch):
    monkeypatch.delenv('DEV_ADMIN_EMAIL', raising=False)
    monkeypatch.delenv('DEV_ADMIN_PASSWORD_HASH', raising=False)
    monkeypatch.delenv('DEV_ADMIN_ACCOUNTS', raising=False)
    response = client.get('/dev/login')
    assert response.status_code == 503
    assert b'Developer access is disabled' in response.data

def test_configured_developer_can_sign_in_to_separate_console(client, monkeypatch):
    monkeypatch.setenv('DEV_ADMIN_EMAIL', 'admin@example.edu')
    monkeypatch.setenv('DEV_ADMIN_PASSWORD_HASH', generate_password_hash('developer-test-password'))
    token = 'unit-test-csrf-token'
    with client.session_transaction() as browser_session:
        browser_session['_csrf_token'] = token

    response = client.post('/dev/login', data={
        '_csrf_token': token,
        'email': 'ADMIN@example.edu',
        'password': 'developer-test-password',
    })
    assert response.status_code == 302
    assert client.get('/dev').status_code == 200
    with client.session_transaction() as browser_session:
        assert browser_session['developer_authenticated'] is True
        assert browser_session['developer_email'] == 'admin@example.edu'


def test_developer_login_supports_individual_admin_accounts(client, monkeypatch):
    import json

    monkeypatch.setenv('DEV_ADMIN_ACCOUNTS', json.dumps({
        'admin@example.edu': generate_password_hash('developer-test-password'),
        'second-admin@example.edu': generate_password_hash('another-test-password'),
    }))
    monkeypatch.delenv('DEV_ADMIN_EMAIL', raising=False)
    monkeypatch.delenv('DEV_ADMIN_PASSWORD_HASH', raising=False)
    token = 'unit-test-csrf-token'
    with client.session_transaction() as browser_session:
        browser_session['_csrf_token'] = token

    response = client.post('/dev/login', data={
        '_csrf_token': token,
        'email': 'ADMIN@example.edu',
        'password': 'developer-test-password',
    })

    assert response.status_code == 302
    with client.session_transaction() as browser_session:
        assert browser_session['developer_email'] == 'admin@example.edu'


def test_developer_credential_rotation_invalidates_existing_session(client, monkeypatch):
    original_hash = generate_password_hash('old-developer-password')
    monkeypatch.setenv('DEV_ADMIN_EMAIL', 'admin@example.edu')
    monkeypatch.setenv('DEV_ADMIN_PASSWORD_HASH', original_hash)
    with client.application.app_context():
        fingerprint = developer_credential_fingerprint('admin@example.edu', original_hash)
    with client.session_transaction() as browser_session:
        browser_session['developer_authenticated'] = True
        browser_session['developer_email'] = 'admin@example.edu'
        browser_session['developer_credential_fingerprint'] = fingerprint
    monkeypatch.setenv('DEV_ADMIN_PASSWORD_HASH', generate_password_hash('new-developer-password'))

    response = client.get('/dev')

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/dev/login')

def test_csv_formula_values_are_neutralized():
    assert app_module.safe_csv_value('=1+1') == "'=1+1"
    assert app_module.safe_csv_value('Alex Rivera') == 'Alex Rivera'

def test_valid_qr_scan(client):
    """Test that a current, unexpired token is accepted."""
    # 1. Connect to the DB and find the currently active token
    try:
        conn = app_module.get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT qr_token FROM QRCodeSessions WHERE is_active = TRUE AND expires_at > NOW() LIMIT 1")
        result = cursor.fetchone()
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()

    # If there is no active session, skip this test
    if not result:
        pytest.skip("No active QR session found in database. Start a session first.")

    active_token = result[0]

    # 2. Test the scan endpoint with the real active token
    response = client.post('/api/scan', json={'qr_token': active_token})
    assert response.status_code == 200