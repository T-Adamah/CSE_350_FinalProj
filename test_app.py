import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
from werkzeug.security import generate_password_hash
import app as app_module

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
    monkeypatch.setattr(app_module, 'get_db_connection', lambda: connection)
    monkeypatch.setattr(app_module, 'is_within_time_window', lambda *args: True)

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

def post_with_csrf(client, path, data):
    token = 'unit-test-csrf-token'
    with client.session_transaction() as browser_session:
        browser_session['_csrf_token'] = token
    return client.post(path, data={**data, '_csrf_token': token})

@pytest.fixture
def client():
    # Set up the test client
    app.config['TESTING'] = True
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

def test_login_rejects_instructor_without_password_hash(client, monkeypatch):
    cursor = Mock()
    cursor.fetchone.return_value = {
        'instructor_id': 1,
        'first_name': 'Sample',
    }
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(app_module, 'get_db_connection', lambda: connection)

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
    monkeypatch.setattr(app_module, 'get_db_connection', lambda: connection)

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
    monkeypatch.setattr(app_module, 'get_db_connection', lambda: connection)
    response = client.post('/api/scan', json={'qr_token': 'FAKE-TOKEN-123'})
    assert response.status_code == 400
    assert b'Invalid or inactive QR Code' in response.data
    assert 'expires_at > NOW()' in cursor.execute.call_args.args[0]

def test_registration_rejects_short_password_before_database_access(client, monkeypatch):
    monkeypatch.setattr(app_module, 'get_db_connection', lambda: pytest.fail("database must not be accessed"))
    response = post_with_csrf(client, '/instructor-register', {
        'first_name': 'Alex',
        'last_name': 'Rivera',
        'email': 'alex@example.edu',
        'password': 'short',
    })
    assert response.status_code == 400

def test_registration_hashes_password_and_starts_instructor_session(client, monkeypatch):
    cursor = Mock()
    cursor.lastrowid = 17
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(app_module, 'get_db_connection', lambda: connection)

    response = post_with_csrf(client, '/instructor-register', {
        'first_name': 'Alex',
        'last_name': 'Rivera',
        'email': 'Alex@example.edu',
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

def test_instructor_dashboard_query_is_scoped_to_logged_in_instructor(client, monkeypatch):
    cursor = Mock()
    cursor.fetchone.return_value = {'session_id': 42}
    cursor.fetchall.return_value = []
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(app_module, 'get_db_connection', lambda: connection)
    with client.session_transaction() as browser_session:
        browser_session['instructor_id'] = 53

    response = client.get('/api/dashboard-data')
    assert response.status_code == 200
    first_query = cursor.execute.call_args_list[0]
    assert 'c.instructor_id = %s' in first_query.args[0]
    assert first_query.args[1] == (53,)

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