from flask import Flask, render_template, request, jsonify, send_file, Response
import mysql.connector
from datetime import datetime
import qrcode
from io import BytesIO, StringIO
import csv  # Added for CSV export
from config import db_config

app = Flask(__name__)


def get_db_connection():
    return mysql.connector.connect(**db_config)


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/generate-qr')
def generate_qr():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT qr_token FROM QRCodeSessions WHERE is_active = TRUE LIMIT 1")
        qr_data = cursor.fetchone()

        if not qr_data:
            return "No active QR session found in database.", 404

        token = qr_data['qr_token']
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(token)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")

        buf = BytesIO()
        img.save(buf)
        buf.seek(0)
        return send_file(buf, mimetype='image/png')
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()


@app.route('/api/scan', methods=['POST'])
def scan_qr():
    data = request.json
    qr_token = data.get('qr_token')
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT session_id FROM QRCodeSessions WHERE qr_token = %s AND is_active = TRUE", (qr_token,))
        qr_data = cursor.fetchone()

        if not qr_data:
            return jsonify({"success": False, "message": "Invalid or inactive QR Code"}), 400

        return jsonify({"success": True, "session_id": qr_data['session_id'], "qr_token": qr_token})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()


@app.route('/student-info')
def student_info():
    session_id = request.args.get('session_id')
    qr_token = request.args.get('qr_token')
    return render_template('student-info.html', session_id=session_id, qr_token=qr_token)


@app.route('/api/submit-attendance', methods=['POST'])
def submit_attendance():
    data = request.json
    student_id = data.get('student_id')
    first_name = data.get('first_name')
    last_name = data.get('last_name')
    session_id = data.get('session_id')
    qr_token = data.get('qr_token')

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT cs.start_time, cs.end_time 
            FROM ClassSessions cs 
            JOIN QRCodeSessions qr ON cs.session_id = qr.session_id 
            WHERE qr.qr_token = %s
        """, (qr_token,))
        session = cursor.fetchone()

        if not session:
            return jsonify({"success": False, "message": "Session not found."}), 400

        now = datetime.now().time()
        start = (datetime.min + session['start_time']).time()
        end = (datetime.min + session['end_time']).time()

        if not (start <= now <= end):
            return jsonify({"success": False,
                            "message": f"You are outside the allowed time window ({start.strftime('%I:%M %p')} - {end.strftime('%I:%M %p')})."}), 400

        location_verified = True

        cursor.execute("SELECT student_id FROM Students WHERE student_id = %s", (student_id,))
        if not cursor.fetchone():
            cursor.execute("INSERT INTO Students (student_id, first_name, last_name) VALUES (%s, %s, %s)",
                           (student_id, first_name, last_name))
            conn.commit()

        cursor.execute("SELECT attendance_id FROM Attendance WHERE student_id = %s AND session_id = %s",
                       (student_id, session_id))
        if cursor.fetchone():
            return jsonify({"success": False, "message": "You are already checked in for this session!"}), 400

        cursor.execute("""
            INSERT INTO Attendance (student_id, session_id, checkin_time, attendance_status, location_verified, qr_verified)
            VALUES (%s, %s, NOW(), 'Present', %s, TRUE)
        """, (student_id, session_id, location_verified))
        conn.commit()

        return jsonify({"success": True, "message": "Attendance recorded successfully!"})

    except Exception as e:
        print(f"🚨 SUBMIT ERROR: {e}")
        return jsonify({"success": False, "message": "Database error occurred."}), 500
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()


@app.route('/api/reset-demo', methods=['POST'])
def reset_demo():
    data = request.json
    student_id = data.get('student_id')
    session_id = data.get('session_id')

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM Attendance WHERE student_id = %s AND session_id = %s", (student_id, session_id))
        conn.commit()
        return jsonify({"success": True, "message": "Database record deleted."})
    except Exception as e:
        print(f"RESET ERROR: {e}")
        return jsonify({"success": False, "message": "Database error"}), 500
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()


# NEW ROUTES FOR INSTRUCTOR DASHBOARD (FR7/FR8)


@app.route('/dashboard')
def dashboard():
    # This just loads the empty dashboard page
    return render_template('dashboard.html')


@app.route('/api/dashboard-data')
def get_dashboard_data():
    # This API fetches the live data to display in the table
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        query = """
            SELECT
                s.student_id,
                s.first_name,
                s.last_name,
                a.checkin_time,
                a.attendance_status
            FROM Attendance a
            JOIN Students s ON a.student_id = s.student_id
            WHERE a.session_id = 1
            ORDER BY a.checkin_time DESC
        """
        cursor.execute(query)
        records = cursor.fetchall()

        # Format the timestamp so it looks nice in the table
        for record in records:
            if record['checkin_time']:
                record['checkin_time'] = record['checkin_time'].strftime('%Y-%m-%d %I:%M:%S %p')

        return jsonify(records)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()


@app.route('/api/export-csv')
def export_csv():
    # This handles the FR8 Requirement: Exporting the report
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        query = """
            SELECT s.student_id, s.first_name, s.last_name, a.checkin_time, a.attendance_status
            FROM Attendance a
            JOIN Students s ON a.student_id = s.student_id
            WHERE a.session_id = 1
            ORDER BY a.checkin_time DESC
        """
        cursor.execute(query)
        records = cursor.fetchall()

        # Use StringIO instead of BytesIO because CSV data is text
        output = StringIO()
        writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)
        writer.writerow(['Student ID', 'First Name', 'Last Name', 'Check-in Time', 'Status'])

        for row in records:
            writer.writerow(row)

        output.seek(0)

        # Encode the text to bytes and send it as a download
        return Response(
            output.getvalue().encode('utf-8'),
            mimetype="text/csv",
            headers={"Content-disposition": "attachment; filename=attendance_report.csv"}
        )
    except Exception as e:
        return str(e), 500
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()


if __name__ == '__main__':
    app.run(debug=True, port=5000)