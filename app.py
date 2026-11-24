import os

from dotenv import load_dotenv

load_dotenv()

from attendance_app import create_app
from attendance_app.database import get_db_connection
from attendance_app.security import (
    active_session_query,
    calculate_distance,
    developer_required,
    instructor_required,
    is_within_time_window,
    safe_csv_value,
)
from werkzeug.security import check_password_hash, generate_password_hash


app = create_app()


if __name__ == '__main__':
    app.run(
        debug=os.getenv('FLASK_DEBUG', '').lower() in {'1', 'true', 'yes'},
        host='0.0.0.0',
        port=int(os.getenv('PORT', '5000')),
    )
