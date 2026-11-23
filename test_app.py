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

def test_attendance_uses_submitted_student_details_and_qr_session(client, monkeypatch):
    cursor = Mock()
    cursor.fetchone.side_effect = [
        {
            'session_id': 42,
            'start_time': timedelta(hours=9),
            'end_time': timedelta(hours=10),
            'utc_offset_minutes': 0,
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
    student_upsert = cursor.execute.call_args_list[2]
    assert 'ON DUPLICATE KEY UPDATE' in student_upsert.args[0]
    assert student_upsert.args[1] == ('12345678', 'Alex', 'Rivera')
    attendance_insert = cursor.execute.call_args_list[3]
    assert attendance_insert.args[1] == ('12345678', 42)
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

    response = client.post('/instructor-login', data={
        'email': 'sample.instructor@university.edu',
        'password': 'password123',
    })

    assert response.status_code == 200
    assert b'Invalid email or password.' in response.data

def test_login_accepts_valid_password_hash(client, monkeypatch):
    cursor = Mock()
    cursor.fetchone.return_value = {
        'instructor_id': 1,
        'first_name': 'Sample',
        'password_hash': generate_password_hash('password123'),
    }
    connection = Mock()
    connection.cursor.return_value = cursor
    monkeypatch.setattr(app_module, 'get_db_connection', lambda: connection)

    response = client.post('/instructor-login', data={
        'email': 'sample.instructor@university.edu',
        'password': 'password123',
    })

    assert response.status_code == 302
    with client.session_transaction() as browser_session:
        assert browser_session['instructor_id'] == 1

def test_invalid_qr_scan(client):
    """Test that an invalid token is rejected by the API."""
    response = client.post('/api/scan', json={'qr_token': 'FAKE-TOKEN-123'})
    assert response.status_code == 400
    assert b'Invalid or inactive QR Code' in response.data

def test_valid_qr_scan(client):
    """Test that the current ACTIVE token is accepted."""
    # 1. Connect to the DB and find the currently active token
    try:
        conn = app_module.get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT qr_token FROM QRCodeSessions WHERE is_active = TRUE LIMIT 1")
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