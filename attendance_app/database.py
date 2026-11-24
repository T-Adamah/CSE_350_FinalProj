import os

import mysql.connector


def get_db_connection():
    db_host = os.getenv('DB_HOST', 'localhost')
    use_ssl = 'localhost' not in db_host and '127.0.0.1' not in db_host
    return mysql.connector.connect(
        host=db_host,
        port=int(os.getenv('DB_PORT', '3306')),
        user=os.getenv('DB_USER', 'root'),
        password=os.getenv('DB_PASSWORD', ''),
        database=os.getenv('DB_NAME', 'qr_attendance'),
        ssl_disabled=not use_ssl,
        connection_timeout=5,
    )
