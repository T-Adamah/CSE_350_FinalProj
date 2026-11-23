import pytest
from app import app
import mysql.connector
from config import db_config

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

def test_invalid_qr_scan(client):
    """Test that an invalid token is rejected by the API."""
    response = client.post('/api/scan', json={'qr_token': 'FAKE-TOKEN-123'})
    assert response.status_code == 400
    assert b'Invalid or inactive QR Code' in response.data

def test_valid_qr_scan(client):
    """Test that the current ACTIVE token is accepted."""
    # 1. Connect to the DB and find the currently active token
    try:
        conn = mysql.connector.connect(**db_config)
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