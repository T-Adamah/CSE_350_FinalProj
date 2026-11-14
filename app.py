from flask import Flask, render_template, request, jsonify, send_file
import mysql.connector
from datetime import datetime
import qrcode
from io import BytesIO
from config import db_config

# Set up the main Flask app so we can run our server
app = Flask(__name__)



# Helper function so we don't have to keep rewriting the connection code
def get_db_connection():
    return mysql.connector.connect(**db_config)


# --- ROUTES ---

# This just loads the scanner page when you go to the homepage
@app.route('/')
def home():
    return render_template('index.html')


# This generates the QR code on the fly based on whatever is active in the database
@app.route('/generate-qr')
def generate_qr():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # Ask the database: "What is the active QR token right now?"
        cursor.execute("SELECT qr_token FROM QRCodeSessions WHERE is_active = TRUE LIMIT 1")
        qr_data = cursor.fetchone()

        if not qr_data:
            return "No active QR session found in database.", 404

        # Take that token and draw a QR code image
        token = qr_data['qr_token']
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(token)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")

        # Save the image in memory and send it straight to the browser
        buf = BytesIO()
        img.save(buf)
        buf.seek(0)
        return send_file(buf, mimetype='image/png')
    finally:
        # Always close the database connection when we're done
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()


# When the frontend scans a code, it sends the text here to see if it's legit
@app.route('/api/scan', methods=['POST'])
def scan_qr():
    data = request.json
    qr_token = data.get('qr_token')

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # Check if this token exists in our database and is actually active
        cursor.execute("SELECT session_id FROM QRCodeSessions WHERE qr_token = %s AND is_active = TRUE", (qr_token,))
        qr_data = cursor.fetchone()

        if not qr_data:
            return jsonify({"success": False, "message": "Invalid or inactive QR Code"}), 400

        # If it's valid, send the session ID back to the frontend so it can redirect
        return jsonify({"success": True, "session_id": qr_data['session_id'], "qr_token": qr_token})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()


# This loads the student form page and passes the session details into the URL
@app.route('/student-info')
def student_info():
    session_id = request.args.get('session_id')
    qr_token = request.args.get('qr_token')
    return render_template('student-info.html', session_id=session_id, qr_token=qr_token)


# This is where the magic happens - saving the actual attendance record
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

        # 1. CHECK THE TIME (FR4)
        # We look up the class start and end times from the database
        cursor.execute("""
            SELECT cs.start_time, cs.end_time 
            FROM ClassSessions cs 
            JOIN QRCodeSessions qr ON cs.session_id = qr.session_id 
            WHERE qr.qr_token = %s
        """, (qr_token,))
        session = cursor.fetchone()

        if not session:
            return jsonify({"success": False, "message": "Session not found."}), 400

        # Compare the current time to the class time window
        now = datetime.now().time()
        start = (datetime.min + session['start_time']).time()
        end = (datetime.min + session['end_time']).time()

        if not (start <= now <= end):
            return jsonify({"success": False,
                            "message": f"You are outside the allowed time window ({start.strftime('%I:%M %p')} - {end.strftime('%I:%M %p')})."}), 400

        # 2. CHECK LOCATION (FR5)
        # For this demo, we are just simulating this as "true" because we don't have GPS setup yet
        location_verified = True

        # 3. ADD THE STUDENT TO THE DATABASE IF THEY DON'T EXIST YET (FR2)
        cursor.execute("SELECT student_id FROM Students WHERE student_id = %s", (student_id,))
        if not cursor.fetchone():
            cursor.execute("INSERT INTO Students (student_id, first_name, last_name) VALUES (%s, %s, %s)",
                           (student_id, first_name, last_name))
            conn.commit()

        # 4. PREVENT DOUBLE CHECK-INS (NFR4)
        # See if this student already has a record for this specific session
        cursor.execute("SELECT attendance_id FROM Attendance WHERE student_id = %s AND session_id = %s",
                       (student_id, session_id))
        if cursor.fetchone():
            return jsonify({"success": False, "message": "You are already checked in for this session!"}), 400

        # 5. SAVE THE ATTENDANCE RECORD (FR6)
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


# This is our special button to delete the test data so we can demo the app again
@app.route('/api/reset-demo', methods=['POST'])
def reset_demo():
    data = request.json
    student_id = data.get('student_id')
    session_id = data.get('session_id')

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        # Just delete the specific student's attendance for this session
        cursor.execute("DELETE FROM Attendance WHERE student_id = %s AND session_id = %s", (student_id, session_id))
        conn.commit()
        return jsonify({"success": True, "message": "Database record deleted."})
    except Exception as e:
        print(f"RESET ERROR: {e}")
        return jsonify({"success": False, "message": "Database error"}), 500
    finally:
        if 'cursor' in locals(): cursor.close()
        if 'conn' in locals() and conn.is_connected(): conn.close()


# Start the server!
if __name__ == '__main__':
    app.run(debug=True, port=5000)