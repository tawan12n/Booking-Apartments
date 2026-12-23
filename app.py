from flask import Flask, render_template, request, redirect, url_for, flash , jsonify  , session
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from werkzeug.utils import secure_filename
from datetime import datetime
from functools import wraps
import os
import secrets
import uuid
app = Flask(__name__)


def load_secret_key():
    # ใช้ค่าจาก environment ก่อน ถ้าไม่มีจะสุ่มแล้วเก็บในไฟล์ .secret_key (ห้าม commit ไฟล์นี้)
    key = os.environ.get('SECRET_KEY')
    if key:
        return key
    path = os.path.join(app.root_path, '.secret_key')
    if not os.path.exists(path):
        with open(path, 'w') as f:
            f.write(secrets.token_hex(32))
    with open(path) as f:
        return f.read().strip()


app.config['SECRET_KEY'] = load_secret_key()
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'  # กันเว็บอื่นส่งฟอร์มแทนผู้ใช้ที่ล็อกอินอยู่
login_manager = LoginManager(app)
login_manager.login_view = 'login'

class User(UserMixin):
    pass

@login_manager.user_loader
def load_user(user_id):
    conn = sqlite3.connect('database.db')
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user_data = cur.fetchone()
    conn.close()
    if user_data:
        user = User()
        user.id = user_data[0]
        user.username = user_data[2]
        user.email = user_data[1]
        user.is_admin = user_data[4]
        return user
    return None

TIME_SLOTS = [
    '7:00 AM - 9:00 AM',
    '9:00 AM - 11:00 AM',
    '11:00 AM - 1:00 PM',
    '1:00 PM - 3:00 PM',
    '3:00 PM - 5:00 PM',
    '5:00 PM - 7:00 PM',
]
IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}


def admin_required(view):
    # ต้องล็อกอิน และต้องเป็น admin
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user.is_admin:
            return redirect(url_for('home'))
        return view(*args, **kwargs)
    return wrapper


def parse_date(value):
    # รับทั้งแบบปฏิทินหน้าเว็บ (25 December, 2026) และ 2026-12-25 แล้วคืนเป็น 2026-12-25
    for fmt in ('%Y-%m-%d', '%d %B, %Y'):
        try:
            return datetime.strptime((value or '').strip(), fmt).strftime('%Y-%m-%d')
        except ValueError:
            pass
    return None


def slot_taken(cur, room_id, booking_date, booking_time, exclude_id=None):
    # มีการจองอื่นในห้อง วันที่ และเวลาเดียวกันแล้วหรือไม่
    cur.execute('''SELECT 1 FROM bookings
                   WHERE room_id = ? AND booking_date = ? AND booking_time = ? AND id IS NOT ?''',
                (room_id, booking_date, booking_time, exclude_id))
    return cur.fetchone() is not None


def release_room(cur, room_id):
    # คืนสถานะห้องเป็นว่าง ถ้าไม่มีการจองอื่นที่ยืนยันแล้วค้างอยู่
    cur.execute('''UPDATE room SET status = 'Available' WHERE id = ?
                   AND NOT EXISTS (SELECT 1 FROM bookings WHERE room_id = ? AND status = 'booked')''',
                (room_id, room_id))


def remove_booking(cur, booking_id):
    cur.execute('SELECT room_id, status FROM bookings WHERE id = ?', (booking_id,))
    booking = cur.fetchone()
    cur.execute('DELETE FROM bookings WHERE id = ?', (booking_id,))
    if booking and booking[1] == 'booked':
        release_room(cur, booking[0])


def save_room_image(image):
    # ตั้งชื่อไฟล์ใหม่เสมอ กันการเขียนออกนอกโฟลเดอร์และกันทับไฟล์เดิม
    ext = os.path.splitext(image.filename)[1].lower()
    if ext not in IMAGE_EXTENSIONS:
        raise ValueError('รองรับเฉพาะไฟล์รูป png, jpg, jpeg, gif, webp')
    stem = os.path.splitext(secure_filename(image.filename))[0][:50] or 'room'
    filename = f'{stem}-{uuid.uuid4().hex[:8]}{ext}'
    image.save(os.path.join(app.static_folder, 'images', filename))
    return f'static/images/{filename}'


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('register.html')

    username = request.form.get('username')
    password = request.form.get('password')

    # Connect to database
    conn = sqlite3.connect('database.db')
    cur = conn.cursor()

    # Fetch user data
    cur.execute("SELECT * FROM users WHERE username = ?", (username,))
    user_data = cur.fetchone()
    conn.close()

    if user_data and check_password_hash(user_data[3], password or ''):
        user = User()
        user.id = user_data[0]
        user.username = user_data[2]
        user.is_admin = user_data[4]

        session['user_id'] = user.id

        login_user(user)
        flash('Login successful!', 'success')

        # ตรวจสอบบทบาทผู้ใช้และ redirect
        if not user.is_admin:
            return redirect(url_for('user_dashboard'))  

        else:
            return redirect(url_for('admin_dashboard'))

    flash('Invalid username or password', 'danger')
    return redirect(url_for('register'))


@app.route('/user_dashboard')
def user_dashboard():
    return render_template('user_dashboard.html')



def get_rooms_from_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    cursor.execute("""
        SELECT room.*, 
               COUNT(bookings.id) AS booked_count 
        FROM room   
        LEFT JOIN bookings ON room.id = bookings.room_id AND bookings.status = 'booked' 
        GROUP BY room.id
    """)
    
    rooms = cursor.fetchall()

    # Adjust this line to correctly access booked_count
    # booked_count is now at index 7
    rooms = [(room[0], room[1], room[2], room[3], room[4], room[5], room[6], int(room[7] or 0)) for room in rooms]

    conn.close()
    return rooms






@app.route('/rooms')
def rooms():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    # Fetch room data and booking status
    cursor.execute("""
        SELECT room.id, room.room_number, room.room_type, room.image_url, room.status, COUNT(bookings.id) AS booked_count
        FROM room 
        LEFT JOIN bookings ON room.id = bookings.room_id AND bookings.status = 'booked'
        GROUP BY room.id
    """)

    rooms = cursor.fetchall()

    rooms = [(room[0], room[1], room[2], room[3], room[4], room[5] or 0) for room in rooms]

    conn.close()
    
    return render_template('rooms.html', rooms=rooms)






@app.route('/toggle_status/<int:booking_id>', methods=['POST'])
@admin_required
def toggle_status(booking_id):
    conn = sqlite3.connect('database.db')
    cur = conn.cursor()

    # Get the booking details
    cur.execute("SELECT room_id, status FROM bookings WHERE id = ?", (booking_id,))
    booking = cur.fetchone()

    if booking:
        room_id = booking[0]
        current_status = booking[1]

        if current_status == 'available':
            # Book the room
            cur.execute("UPDATE bookings SET status = 'booked' WHERE id = ?", (booking_id,))
            cur.execute("UPDATE room SET status = 'booked' WHERE id = ?", (room_id,))
            flash('Room booked successfully!', 'success')
        else:
            # Cancel the booking
            cur.execute("UPDATE bookings SET status = 'available' WHERE id = ?", (booking_id,))
            release_room(cur, room_id)
            flash('Booking canceled successfully!', 'success')
        
        conn.commit()
    else:
        flash('Booking not found!', 'danger')

    conn.close()
    return redirect(url_for('admin_dashboard'))





@app.route('/toggle_room_status/<int:room_id>', methods=['POST'])
@admin_required
def toggle_room_status(room_id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    # Check current room status
    cursor.execute("SELECT status FROM room WHERE id = ?", (room_id,))
    room = cursor.fetchone()

    if room:
        current_status = room[0]

        # Toggle room status between 'booked' and 'Available'
        if current_status == 'Available':
            new_status = 'booked'
        else:
            new_status = 'Available'

        # Update room status
        cursor.execute("UPDATE room SET status = ? WHERE id = ?", (new_status, room_id))
        conn.commit()

    conn.close()
    return redirect(url_for('admin_dashboard'))  # Redirect back to the rooms list






@app.route('/contact')
def contact():
    return render_template('contact.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email')
        username = request.form.get('username')
        password = request.form.get('password')
        
        # Check if any fields are empty
        if not email or not username or not password:
            flash('All fields are required!', 'danger')
            return redirect(url_for('register', tab='signup'))

        hashed_password = generate_password_hash(password)

        try:
            conn = sqlite3.connect('database.db')
            cur = conn.cursor()
            
            # Check if the username already exists
            cur.execute("SELECT * FROM users WHERE username = ?", (username,))
            existing_user = cur.fetchone()
            if existing_user:
                flash('ชื่อผู้ใช้นี้มีอยู่แล้ว กรุณาเลือกชื่อผู้ใช้อื่น', 'danger')
                return redirect(url_for('register', tab='signup'))

            # Insert new user into the database
            cur.execute("INSERT INTO users (email, username, password) VALUES (?, ?, ?)", (email, username, hashed_password))
            conn.commit()
            flash('การลงทะเบียนสำเร็จ กรุณาเข้าสู่ระบบ', 'success')
            return redirect(url_for('register'))

        except Exception as e:
            flash(f'การลงทะเบียนไม่สำเร็จ: {str(e)}', 'danger')
            return redirect(url_for('register', tab='signup'))

        finally:
            conn.close()

    return render_template('register.html')


@app.route('/logout')
def logout():
    session.pop('user_id', None)
    logout_user()  
    flash('You have been logged out.', 'success')
    return redirect(url_for('register'))



@app.route('/room_detail/<int:id>')
def room_detail(id):
    conn = sqlite3.connect('database.db')
    cur = conn.cursor()
    cur.execute('SELECT * FROM room WHERE id = ?', (id,))
    room = cur.fetchone()
    conn.close()

    return render_template('room_detail.html', room=room, time_slots=TIME_SLOTS)


@app.route('/book_date_time', methods=['POST'])
@login_required
def book_date_time():
    room_id = request.form.get('room_id', type=int)
    booking_date = parse_date(request.form.get('booking_date'))
    booking_time = request.form.get('booking_time')

    with sqlite3.connect('database.db') as conn:
        cur = conn.cursor()
        cur.execute('SELECT room_number, status FROM room WHERE id = ?', (room_id,))
        room = cur.fetchone()

        if room is None:
            return redirect(url_for('rooms'))

        error = None
        if not booking_date or booking_date < datetime.now().strftime('%Y-%m-%d'):
            error = 'กรุณาเลือกวันที่ให้ถูกต้อง'
        elif booking_time not in TIME_SLOTS:
            error = 'กรุณาเลือกเวลาให้ถูกต้อง'
        elif room[1] != 'Available':
            error = 'ห้องนี้ไม่ว่างแล้ว'
        elif slot_taken(cur, room_id, booking_date, booking_time):
            error = 'ห้องนี้ถูกจองในวันและเวลานี้แล้ว กรุณาเลือกเวลาอื่น'

    if error:
        flash(error, 'danger')
        return redirect(url_for('room_detail', id=room_id))

    # Store the step 1 details in the session
    session['room_id'] = room_id
    session['booking_date'] = booking_date
    session['booking_time'] = booking_time

    # Render the template with the room number and booking details
    return render_template('book.html',
                           room_number=room[0],
                           booking_date=booking_date,
                           booking_time=booking_time,
                           user_email=current_user.email)


@app.route('/book', methods=['GET', 'POST'])
@login_required
def book():
    # Get session data
    room_id = session.get('room_id')
    booking_date = session.get('booking_date')
    booking_time = session.get('booking_time')
    user_email = current_user.email

    # ต้องเลือกห้อง วันที่ และเวลามาก่อน
    if not room_id or not booking_date or not booking_time:
        return redirect(url_for('rooms'))

    conn = sqlite3.connect('database.db', timeout=10, isolation_level=None)
    try:
        cur = conn.cursor()
        cur.execute('SELECT room_number FROM room WHERE id = ?', (room_id,))
        room = cur.fetchone()

        if request.method == 'GET':
            return render_template('book.html',
                                   room_number=room[0] if room else None,
                                   booking_date=booking_date,
                                   booking_time=booking_time,
                                   user_email=user_email)

        first_name = request.form['fname']
        last_name = request.form['lname']
        address = request.form['address']
        phone = request.form['phone']
        dob_day = request.form['dob_day']
        dob_month = request.form['dob_month']
        dob_year = request.form['dob_year']
        birth_date = f"{dob_year}-{dob_month}-{dob_day}"
        gender = request.form['gender']

        # ล็อกฐานข้อมูลก่อนเช็ก เพื่อไม่ให้สองคนที่กดพร้อมกันจองซ้ำได้
        cur.execute('BEGIN IMMEDIATE')
        cur.execute('SELECT status FROM room WHERE id = ?', (room_id,))
        room = cur.fetchone()
        error = None
        if room is None or room[0] != 'Available':
            error = 'ห้องนี้ไม่ว่างแล้ว'
        elif slot_taken(cur, room_id, booking_date, booking_time):
            error = 'ห้องนี้ถูกจองในวันและเวลานี้แล้ว กรุณาเลือกเวลาอื่น'

        if error:
            cur.execute('ROLLBACK')
            flash(error, 'danger')
            return redirect(url_for('room_detail', id=room_id))

        cur.execute('''INSERT INTO bookings
                       (user_id, room_id, first_name, last_name, a, address, booking_date, booking_time, birth_date, gender, phone)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                    (current_user.id, room_id, first_name, last_name, user_email, address,
                     booking_date, booking_time, birth_date, gender, phone))
        cur.execute('COMMIT')
    finally:
        conn.close()

    for key in ('room_id', 'booking_date', 'booking_time'):
        session.pop(key, None)

    flash('จองห้องสำเร็จ', 'success')
    return redirect(url_for('bookings'))


@app.route("/booking_infront", methods=['GET', 'POST'])
def booking_infront():
    if request.method == 'POST':
        # รับค่าจากฟอร์ม
        check_in = request.form.get('check_in')
        check_out = request.form.get('check_out')
        guests = request.form.get('guests')
        rooms = request.form.get('rooms')

        # ตรวจสอบข้อมูลว่าครบถ้วนหรือไม่
        if not check_in or not check_out or not guests or not rooms:
            flash('กรุณากรอกข้อมูลให้ครบถ้วน', 'error')
            return redirect('/')

        # บันทึกข้อมูลลงในฐานข้อมูล
        try:
            conn = sqlite3.connect('database.db')
            cur = conn.cursor()
            cur.execute('''INSERT INTO book_infront (check_in, check_out, guests, rooms) 
                           VALUES (?, ?, ?, ?)''', (check_in, check_out, guests, rooms))
            conn.commit()
            conn.close()

            flash('การจองสำเร็จ', 'success')
            return redirect('/')

        except Exception as e:
            flash(f'เกิดข้อผิดพลาด: {e}', 'error')
            return redirect('/')

    return render_template('index.html')




@app.route('/bookings')
@login_required
def bookings():
    conn = sqlite3.connect('database.db')
    cur = conn.cursor()
    
    cur.execute("""
    SELECT bookings.id, bookings.user_id, bookings.room_id, bookings.first_name, 
           bookings.last_name, bookings.a, bookings.address, 
           bookings.booking_date, bookings.booking_time, bookings.birth_date, 
           bookings.gender, room.room_type, room.room_number
    FROM bookings
    JOIN room ON bookings.room_id = room.id
    WHERE bookings.user_id = ?
""", (current_user.id,))

    
    booking_rows = cur.fetchall()
    
    bookings = []
    for row in booking_rows:
        bookings.append({
            'id': row[0],
            'user_id': row[1],
            'room_id': row[2],
            'first_name': row[3],
            'last_name': row[4],
            'email': row[5],
            'address': row[6],
            'booking_date': row[7],
            'booking_time': row[8],
            'birth_date': row[9],
            'gender': row[10],
            'room_type': row[11],  # Index 11 for room_type
            'room_number': row[12]  # Index 12 for room_number
        })

    
    conn.close()
    return render_template('bookings.html', bookings=bookings)



@app.route('/booking/edit/<int:booking_id>', methods=['GET', 'POST'])
@login_required
def edit_booking(booking_id):
    conn = sqlite3.connect('database.db')
    try:
        cur = conn.cursor()

        # ดึงเฉพาะการจองของผู้ใช้ที่ล็อกอินอยู่
        cur.execute('''SELECT bookings.id, bookings.room_id, bookings.booking_date, bookings.booking_time,
                              room.room_type, room.room_number
                       FROM bookings JOIN room ON bookings.room_id = room.id
                       WHERE bookings.id = ? AND bookings.user_id = ?''', (booking_id, current_user.id))
        row = cur.fetchone()

        if row is None:
            flash('ไม่พบการจองที่ต้องการแก้ไข', 'danger')
            return redirect(url_for('bookings'))

        booking = dict(zip(('id', 'room_id', 'booking_date', 'booking_time', 'room_type', 'room_number'), row))

        if request.method == 'POST':
            booking_date = parse_date(request.form.get('booking_date'))
            booking_time = request.form.get('booking_time')

            if not booking_date or booking_time not in TIME_SLOTS + [booking['booking_time']]:
                flash('กรุณาเลือกวันที่และเวลาให้ถูกต้อง', 'danger')
                return redirect(url_for('edit_booking', booking_id=booking_id))

            cur.execute('BEGIN IMMEDIATE')
            if slot_taken(cur, booking['room_id'], booking_date, booking_time, booking_id):
                flash('ห้องนี้ถูกจองในวันและเวลานี้แล้ว กรุณาเลือกเวลาอื่น', 'danger')
                return redirect(url_for('edit_booking', booking_id=booking_id))

            cur.execute('UPDATE bookings SET booking_date = ?, booking_time = ? WHERE id = ?',
                        (booking_date, booking_time, booking_id))
            conn.commit()
            flash('อัปเดตการจองสำเร็จแล้ว', 'success')
            return redirect(url_for('bookings'))
    finally:
        conn.close()

    return render_template('edit_booking.html', booking=booking, time_slots=TIME_SLOTS)


@app.route('/booking/delete/<int:booking_id>', methods=['POST'])
@login_required
def delete_booking(booking_id):
    conn = sqlite3.connect('database.db')
    cur = conn.cursor()
    # ลบได้เฉพาะการจองของตัวเอง
    cur.execute('SELECT 1 FROM bookings WHERE id = ? AND user_id = ?', (booking_id, current_user.id))
    if cur.fetchone():
        remove_booking(cur, booking_id)
        conn.commit()
        flash('ลบการจองเรียบร้อยแล้ว', 'success')
    else:
        flash('ไม่พบการจองที่ต้องการลบ', 'danger')
    conn.close()
    return redirect(url_for('bookings'))


@app.route('/admin_dashboard', methods=['GET', 'POST'])
@login_required
def admin_dashboard():
    if not current_user.is_admin:
        return redirect(url_for('home'))

    conn = sqlite3.connect('database.db')
    cur = conn.cursor()
    cur.execute("SELECT * FROM bookings")
    bookings = cur.fetchall()  

    cur.execute("SELECT * FROM users")
    users = cur.fetchall() 
    
    cur.execute("SELECT * FROM room")
    rooms = cur.fetchall()
    
    conn.close()

    return render_template('admin_dashboard.html', bookings=bookings, users=users , rooms=rooms)  



@app.route('/admin/edit_booking/<int:booking_id>', methods=['GET', 'POST'])
@admin_required
def admin_edit_booking(booking_id):
    conn = sqlite3.connect('database.db')
    try:
        cur = conn.cursor()
        cur.execute('''SELECT id, room_id, first_name, last_name, a, booking_date, booking_time, status
                       FROM bookings WHERE id = ?''', (booking_id,))
        row = cur.fetchone()

        if not row:
            flash('ไม่พบการจองที่ต้องการแก้ไข', 'danger')
            return redirect(url_for('admin_dashboard'))

        booking = dict(zip(('id', 'room_id', 'first_name', 'last_name', 'email',
                            'booking_date', 'booking_time', 'status'), row))
        cur.execute('SELECT id, room_type, room_number, status FROM room ORDER BY room_number')
        rooms = cur.fetchall()

        if request.method == 'POST':
            room_id = request.form.get('room_id', type=int)
            booking_date = parse_date(request.form.get('booking_date'))
            booking_time = request.form.get('booking_time')
            status = request.form.get('status')
            room_status = {room[0]: room[3] for room in rooms}

            cur.execute('BEGIN IMMEDIATE')
            error = None
            if (room_id not in room_status or not booking_date
                    or booking_time not in TIME_SLOTS + [booking['booking_time']]
                    or status not in ('available', 'booked')):
                error = 'กรุณากรอกข้อมูลให้ถูกต้อง'
            elif room_id != booking['room_id'] and room_status[room_id] != 'Available':
                error = 'ห้องที่เลือกไม่ว่าง'
            elif slot_taken(cur, room_id, booking_date, booking_time, booking_id):
                error = 'ห้องนี้ถูกจองในวันและเวลานี้แล้ว'

            if error:
                flash(error, 'danger')
                return redirect(url_for('admin_edit_booking', booking_id=booking_id))

            cur.execute('''UPDATE bookings SET room_id = ?, booking_date = ?, booking_time = ?, status = ?
                           WHERE id = ?''', (room_id, booking_date, booking_time, status, booking_id))
            if booking['status'] == 'booked':
                release_room(cur, booking['room_id'])
            if status == 'booked':
                cur.execute("UPDATE room SET status = 'booked' WHERE id = ?", (room_id,))
            conn.commit()

            flash('การจองได้รับการอัปเดตเรียบร้อยแล้ว', 'success')
            return redirect(url_for('admin_dashboard'))
    finally:
        conn.close()

    return render_template('admin_edit_booking.html', booking=booking, rooms=rooms, time_slots=TIME_SLOTS)


@app.route('/admin/delete_booking/<int:booking_id>', methods=['POST'])
@admin_required
def admin_delete_booking(booking_id):
    conn = sqlite3.connect('database.db')
    cur = conn.cursor()
    remove_booking(cur, booking_id)
    conn.commit()
    conn.close()

    flash('การจองถูกลบเรียบร้อยแล้ว', 'success')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/edit_user/<int:user_id>', methods=['GET', 'POST'])
@login_required
def admin_edit_user(user_id):
    if not current_user.is_admin:
        return redirect(url_for('home'))

    conn = sqlite3.connect('database.db')
    cur = conn.cursor()

    cur.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user_data = cur.fetchone()
    conn.close()

    # Check if user exists
    if not user_data:
        flash('ไม่พบผู้ใช้ที่ต้องการแก้ไข', 'danger')
        return redirect(url_for('admin_dashboard'))

    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        is_admin = 1 if 'is_admin' in request.form else 0  

        conn = sqlite3.connect('database.db')
        cur = conn.cursor()
        try:
            cur.execute("UPDATE users SET username = ?, email = ?, is_admin = ? WHERE id = ?",
                        (username, email, is_admin, user_id))
            conn.commit()
        except sqlite3.IntegrityError:
            flash('ชื่อผู้ใช้นี้มีอยู่แล้ว กรุณาเลือกชื่อผู้ใช้อื่น', 'danger')
            return redirect(url_for('admin_dashboard'))
        finally:
            conn.close()

        flash('ข้อมูลผู้ใช้ถูกแก้ไขเรียบร้อยแล้ว', 'success')
        return redirect(url_for('admin_dashboard'))

    return render_template('admin_edit_user.html', user=user_data)


@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
@login_required
def admin_delete_user(user_id):
    if not current_user.is_admin:
        return redirect(url_for('home'))

    conn = sqlite3.connect('database.db')
    cur = conn.cursor()
    
    # Delete the user from the database
    cur.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()

    flash('ลบผู้ใช้เรียบร้อยแล้ว', 'success')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/add_room', methods=['GET', 'POST'])
@login_required
def admin_add_room():
    if not current_user.is_admin:
        return redirect(url_for('home'))

    if request.method == 'POST':
        room_type = request.form['room_type']
        room_number = request.form['room_number']
        description = request.form['description']
        price = request.form['price']
        status = request.form.get('status', 'Unavailable') 
        
        # การจัดการอัปโหลดรูปภาพ
        image = request.files.get('image_url')
        image_url = None

        if image and image.filename:
            try:
                image_url = save_room_image(image)
            except ValueError as e:
                flash(str(e), 'danger')
                return redirect(url_for('admin_add_room'))

        # เพิ่มข้อมูลห้องในฐานข้อมูล
        conn = sqlite3.connect('database.db')
        cur = conn.cursor()
        cur.execute('''INSERT INTO room (room_type, room_number, image_url, description, price, status)
                       VALUES (?, ?, ?, ?, ?, ?)''', 
                       (room_type, room_number, image_url, description, price, status))
        conn.commit()
        conn.close()
        
        flash('ห้องถูกเพิ่มเรียบร้อยแล้ว', 'success')
        return redirect(url_for('admin_dashboard'))

    return render_template('admin_add_room.html')


@app.route('/admin/edit_room/<int:room_id>', methods=['GET', 'POST'])
@admin_required
def admin_edit_room(room_id):
    conn = sqlite3.connect('database.db')
    cur = conn.cursor()

    if request.method == 'POST':
        room_type = request.form.get('room_type')
        room_number = request.form.get('room_number')
        description = request.form.get('description')
        price = request.form.get('price')

        image_url = None
        if 'image_url' in request.files:
            image = request.files['image_url']
            if image and image.filename != '':
                try:
                    image_url = save_room_image(image)
                except ValueError as e:
                    conn.close()
                    flash(str(e), 'danger')
                    return redirect(url_for('admin_edit_room', room_id=room_id))

        if image_url:
            cur.execute('''
                UPDATE room 
                SET room_type=?, room_number=?, image_url=?, description=?, price=? 
                WHERE id=?
            ''', (room_type, room_number, image_url, description, price, room_id))
        else:
            cur.execute('''
                UPDATE room 
                SET room_type=?, room_number=?, description=?, price=? 
                WHERE id=?
            ''', (room_type, room_number, description, price, room_id))

        conn.commit()
        conn.close()
        return redirect(url_for('admin_dashboard'))

    else:
        cur.execute('SELECT * FROM room WHERE id = ?', (room_id,))
        room = cur.fetchone()
        conn.close()

        return render_template('admin_edit_room.html', room=room)



@app.route('/admin/delete_room/<int:room_id>', methods=['POST'])
@admin_required
def admin_delete_room(room_id):
    conn = sqlite3.connect('database.db')
    cur = conn.cursor()
    cur.execute('DELETE FROM room WHERE id=?', (room_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin_dashboard'))  # เปลี่ยนไปที่แดชบอร์ดของผู้ดูแลระบบ

@app.route('/D01')
def D01():
    return render_template('D01.html')


if __name__ == '__main__':
    app.run(debug=True)





'''
จาก test.py
app.secret_key = 'your_secret_key_here'

DATABASE = 'path_to_your_database.db'

def get_db_connection():
    conn = getattr(g, '_database', None)
    if conn is None:
        conn = g._database = sqlite3.connect('path_to_your_database.db')
        conn.row_factory = sqlite3.Row
    return conn

@app.route('/', methods=['GET'])
def index():
    return render_template('register_1.html')

@app.route('/login', methods=['POST'])
def login():
    username = request.form['username']
    password = request.form['password']

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()
    conn.close()

    if user and check_password_hash(user[3], password):
        flash('Login successful!')
        return redirect(url_for('index'))
    else:
        flash('Invalid username or password')
        return redirect(url_for('index'))

@app.route('/register', methods=['POST'])
def register():
    email = request.form['email']
    username = request.form['username']
    password = request.form['password']
    hashed_password = generate_password_hash(password, method='sha256')

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO users (email, username, password) VALUES (?, ?, ?)", (email, username, hashed_password))
        conn.commit()
        conn.close()
        flash('Registration successful!')
    except sqlite3.IntegrityError:
        flash('Username or email already exists')
    
    return redirect(url_for('index'))
'''

'''
test2.py
import sqlite3

# กำหนดไฟล์ฐานข้อมูล SQLite
DATABASE = 'path_to_your_database.db'

# สร้างตาราง tbl_booking
def create_tbl_booking():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('
        CREATE TABLE IF NOT EXISTS tbl_booking (
            no INTEGER PRIMARY KEY AUTOINCREMENT,
            table_id INTEGER NOT NULL,
            booking_name TEXT NOT NULL,
            booking_date DATE NOT NULL,
            booking_time TIME NOT NULL,
            booking_phone TEXT NOT NULL,
            booking_staff TEXT NOT NULL,
            dateCreate DATETIME NOT NULL
        )
    '')
    conn.commit()
    conn.close()

# สร้างตาราง tbl_table และเพิ่มข้อมูลเริ่มต้น
def create_tbl_table():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute(
        CREATE TABLE IF NOT EXISTS tbl_table (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            table_name TEXT NOT NULL,
            table_status INTEGER NOT NULL
        )
    )
    
    # เพิ่มข้อมูลเริ่มต้นในตาราง tbl_table
    tables_data = [
        (1, 'A01', 1),
        (2, 'A02', 0),
        (3, 'A03', 0),
        (4, 'A04', 0),
        (5, 'A05', 1),
        (6, 'B01', 0),
        (7, 'B02', 0),
        (8, 'B03', 0),
        (9, 'B04', 0),
        (10, 'B05', 0),
        (11, 'C01', 0),
        (12, 'C02', 0),
        (13, 'C03', 0),
        (14, 'C04', 0),
        (15, 'C05', 0),
        (16, 'D01', 0),
        (17, 'D02', 0),
        (18, 'D03', 0),
        (19, 'D04', 0),
        (20, 'D05', 0)
    ]
    
    cursor.executemany('INSERT INTO tbl_table (id, table_name, table_status) VALUES (?, ?, ?)', tables_data)
    
    conn.commit()
    conn.close()

if __name__ == '__main__':
    create_tbl_booking()
    create_tbl_table()
    print("Database tables created successfully.")
'''


''''

# Function to connect to SQLite database
def get_db_connection():
    conn = sqlite3.connect('mydatabase.db')
    conn.row_factory = sqlite3.Row
    return conn


# Main route to render the registration form
@app.route("/")
def register_main():
    return render_template('AddClient.html')

# Route to display all clients
@app.route("/ShowClient")
def ShowClient():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM client")
    rows = cursor.fetchall()
    conn.close()
    return render_template('index.html', clients=rows)

# Route to handle form submission and insert data into database
@app.route("/insert", methods=['POST'])
def insert():
    if request.method == "POST":
        fname = request.form['fname']
        lname = request.form['lname']
        id = request.form['id']
        email = request.form['email']
        tel = request.form['tel']
        room = request.form['room']
        date = request.form['date']

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO client (fname, lname, id, email, tel, room, datetime) VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (fname, lname, id, email, tel, room, date))
        conn.commit()
        conn.close()
    return redirect(url_for('show_latest_client'))

# Route to display the latest inserted client
@app.route("/latest_client", methods=['GET'])
def show_latest_client():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM client ORDER BY Number DESC LIMIT 1")
    client = cursor.fetchone()
    conn.close()
    return render_template('latest_client.html', client=client)

# Route to delete the latest inserted client
@app.route("/delete_latest_client", methods=['POST'])
def delete_latest_client():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM client WHERE id = (SELECT MAX(id) FROM client)")
    conn.commit()
    conn.close()
    return redirect(url_for('ShowClient'))

#walin
@app.route("/walk_in")
def walk_in():
    return render_template('walk-in.html')

# Route to handle form submission and insert data into database
@app.route("/insert_walk_in", methods=['POST'])
def insert_walk_in():
    if request.method == "POST":
        id = request.form['id_card']
        name = request.form['name']
        email = request.form['email']
        phone = request.form['phone']
        date = request.form['date']

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO Walkin (id, name, email, phone, date) VALUES (?, ?, ?, ?, ?)",
                       (id, name, email, phone, date))
        conn.commit()
        conn.close()
    return redirect(url_for('ShowClient'))


#Clien Book
@app.route("/Clientbook")
def Client_Book():
    return render_template('AddClientBook.html')

@app.route("/insert_ClientBook", methods=['POST'])
def insert_ClientBook():
    if request.method == "POST":
        fname = request.form['fname']
        lname = request.form['lname']
        id = request.form['id']
        email = request.form['email']
        tel = request.form['tel']
        room = request.form['room']
        date = request.form['date']

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO ClientBook (fname, lname, id, email, tel, room, datetime) VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (fname, lname, id, email, tel, room, date))
        conn.commit()
        conn.close()
    return redirect(url_for('show_latest_client'))


#Apartment
room_status = {
    '101': 'grey', '102': 'grey', '103': 'grey', '104': 'grey', '105': 'grey',
    '201': 'grey', '202': 'grey', '203': 'grey', '204': 'grey', '205': 'grey'
}

@app.route('/apartment')
def apart():
    return render_template('ApartmentBackend.html', room_status=room_status)

@app.route('/change_status', methods=['POST'])
def change_status():
    room_id = request.form['room_id']
    current_status = room_status.get(room_id)

    if not current_status or current_status == 'grey':
        room_status[room_id] = 'orange'
    elif current_status == 'orange':
        room_status[room_id] = 'green'
    elif current_status == 'green':
        room_status[room_id] = 'grey'

    return {'status': 'success'}

'''


''''from flask import Flask, render_template, request, redirect, url_for, g, flash, send_from_directory
import sqlite3
from PIL import Image
from datetime import datetime
import urllib.request
import os
from datetime import datetime, timedelta
from flask_wtf.file import FileField, FileRequired, FileAllowed
from flask_uploads import UploadSet, IMAGES, configure_uploads
from wtforms import SubmitField
from werkzeug.utils import secure_filename
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import InputRequired, Length, Email, EqualTo
from flask_bcrypt import Bcrypt

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key'  # secret key

login_manager = LoginManager(app)
login_manager.login_view = 'login'

bcrypt = Bcrypt(app)

# Function to connect to SQLite database
def get_db_connection():
    conn = getattr(g, '_database', None)
    if conn is None:
        conn = g._database = sqlite3.connect('path_to_your_database.db')
        conn.row_factory = sqlite3.Row
    return conn

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()


#ส่วนright here คือ login กับ register
#right here
class User(UserMixin):
    def __init__(self, id, username, email, password):
        self.id = id
        self.username = username
        self.email = email
        self.password = password

@login_manager.user_loader
def load_user(user_id):
    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
    conn.close()
    if user:
        return User(user['id'], user['username'], user['email'], user['password'])
    return None

class RegisterForm(FlaskForm):
    username = StringField('Username', validators=[InputRequired(), Length(min=4, max=150)])
    email = StringField('Email', validators=[InputRequired(), Email()])
    password = PasswordField('Password', validators=[InputRequired(), Length(min=8, max=150)])
    confirm_password = PasswordField('Confirm Password', validators=[InputRequired(), EqualTo('password')])
    submit = SubmitField('Register')

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[InputRequired()])
    password = PasswordField('Password', validators=[InputRequired()])
    submit = SubmitField('Login')

@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        hashed_password = bcrypt.generate_password_hash(form.password.data).decode('utf-8')
        conn = get_db_connection()
        try:
            conn.execute('INSERT INTO users (username, email, password) VALUES (?, ?, ?)',
                         (form.username.data, form.email.data, hashed_password))
            conn.commit()
            flash('บัญชีผู้ใช้ถูกสร้างขึ้นสำเร็จ!', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('ชื่อผู้ใช้หรืออีเมลมีอยู่แล้ว', 'danger')
        finally:
            conn.close()
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ?', (form.username.data,)).fetchone()
        conn.close()
        if user and bcrypt.check_password_hash(user['password'], form.password.data):
            user_obj = User(user['id'], user['username'], user['email'], user['password'])
            if user['status'] == 1:
                # ถ้าสถานะเป็น 1 นำทางไปที่หน้า admin
                return redirect(url_for('Admin'))
            login_user(user_obj)
            flash('เข้าสู่ระบบสำเร็จ!', 'success')
            return redirect(url_for('home'))
        else:
            flash('ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง', 'danger')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('คุณได้ออกจากระบบแล้ว', 'info')
    return redirect(url_for('home'))


# right here


# #ส่วนของเวลา สัปดาห์ เดือน ไตรมาส การแสดง ห้องที่คนชอบจอง
# def get_booking_data():
#     conn = get_db_connection()  # เปลี่ยนให้ตรงกับชื่อไฟล์ฐานข้อมูลของคุณ
#     cursor = conn.cursor()

#     # กำหนดวันที่เริ่มต้นสำหรับการกรอง
#     today = datetime.now()
#     week_start = today - timedelta(days=today.weekday())  # วันจันทร์ของสัปดาห์นี้
#     month_start = today.replace(day=1)  # วันแรกของเดือนนี้
#     quarter_start = today - timedelta(days=(today.month - 1) % 3 * 30)  # เริ่มต้นไตรมาส

#     # ค้นหาข้อมูลการจองรายสัปดาห์
#     cursor.execute("SELECT table_name, type, SUM(booking_count) FROM tbl_booking_count WHERE booking_date >= ? GROUP BY table_name, type ORDER BY SUM(booking_count) DESC LIMIT 5", (week_start,))
#     weekly_bookings = cursor.fetchall()

#     # ค้นหาข้อมูลการจองรายเดือน
#     cursor.execute("SELECT table_name, type, SUM(booking_count) FROM tbl_booking_count WHERE booking_date >= ? GROUP BY table_name, type ORDER BY SUM(booking_count) DESC LIMIT 5", (month_start,))
#     monthly_bookings = cursor.fetchall()

#     # ค้นหาข้อมูลการจองรายไตรมาส
#     cursor.execute("SELECT table_name, type, SUM(booking_count) FROM tbl_booking_count WHERE booking_date >= ? GROUP BY table_name, type ORDER BY SUM(booking_count) DESC LIMIT 5", (quarter_start,))
#     quarterly_bookings = cursor.fetchall()

#     conn.close()
    
#     return weekly_bookings, monthly_bookings, quarterly_bookings



#Home อย่าไปยุ่งจะดีกว่าตัวแสดงรูปภาพเมื่อเราuploadรูปภาพจะโฟล์เดอร์ไปใส่ใน
#static/image แต่ละรูปมันจะ แสดงให้เลย แก้ไม่ได้พัง เอาไว้แสดงบอกว่าห้องไหนมีคนจองไปแล้วอะไรแบบนี้โชว์หน้าเพจให้เลย
@app.route('/')
def home():
    image_files = os.listdir('static/image')  # ได้รับรายการไฟล์ในโฟลเดอร์
    # กรองเฉพาะไฟล์ที่มีนามสกุลที่ต้องการ เช่น .jpg, .png
    image_files = [f for f in image_files if f.endswith(('.jpg', '.jpeg', '.png'))]
    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute('SELECT * FROM tbl_booking_count WHERE booking_count > 1')
    week =  cursor.fetchall()
    cursor.execute('SELECT * FROM tbl_booking_count WHERE booking_count > 5')
    month =  cursor.fetchall()
    cursor.execute('SELECT * FROM tbl_booking_count WHERE booking_count > 10')
    quarter =  cursor.fetchall()
    return render_template('base.html', images=image_files,
                           weekly_bookings=week, monthly_bookings=month,quarterly_bookings=quarter)


#Room
@app.route('/index')
def show_tables():
    db = get_db_connection()
    cursor = db.execute('SELECT * FROM tbl_table ORDER BY id ASC')
    tables = cursor.fetchall()
    return render_template('index2.html', tables=tables)


#Booking ตรงนี้ส่วนของ Payment  การจอง
@app.route('/booking/<int:id>', methods=['GET', 'POST'])
def booking(id):
    db = get_db_connection()
    cursor = db.execute('SELECT * FROM tbl_table WHERE id = ?', (id,))
    table = cursor.fetchone()

    if request.method == 'POST':
        # อ่านค่าจากฟอร์ม
        booking_fname = request.form['fname']
        booking_lname = request.form['lname']
        booking_email = request.form['email']
        booking_id = request.form['id']
        booking_address = request.form['address']
        booking_city = request.form['city']
        booking_type = request.form['type']
        booking_phone = request.form['tel']
        booking_date = request.form['date']
        booking_time = request.form['time']
        username = request.form['username']  # รับค่าจากฟอร์ม

        # บันทึกข้อมูลการจองลงในฐานข้อมูล
        cursor.execute('INSERT INTO tbl_booking (table_id, booking_fname, booking_lname, booking_email, booking_id, booking_address, booking_city, booking_phone, booking_type, booking_date, booking_time, username, dateCreate) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                       (id, booking_fname, booking_lname, booking_email, booking_id, booking_address, booking_city, booking_type, booking_phone, booking_date, booking_time, username, datetime.now()))

        cursor.execute('UPDATE tbl_booking_count SET booking_count = booking_count+1, booking_date = ? WHERE table_id = ? AND type = ?',('2023-09-21',id,booking_type,)) 
        db.commit()

        # ปิดการเชื่อมต่อ
        cursor.close()
        db.close()

        return redirect(url_for('home'))

    cursor.close()

    return render_template('Payment.html', table=table)



#detail_booking   อันนี้คือการค้นหาข้อมูลการจอง ถ้าจะเข้าหา detail_book.htmlต้อง logout ก่อนเดี๋ยวพัง
@app.route("/detail_book", methods=['GET', 'POST'])
def detail():
    db = get_db_connection()
    cursor = db.cursor()
    
    rows = None  # Default rows to None

    if request.method == 'POST':
        username = request.form['username']
        fname = request.form['fname']
        id = request.form['id']
        
        # Fetch booking data
        cursor.execute("SELECT * FROM tbl_booking WHERE username = ? AND booking_fname = ? AND booking_id = ?", (username, fname, id))
        rows = cursor.fetchall()
    
    cursor.close()
    db.close()
    
    return render_template('detail_book.html', tbl_booking=rows)




# USER ที่ทำการลบข้อมูลและแก้ไขข้อมูล
#delete for detail_book  ตรงนี้คือลบข้อมูล ลูกค้าด้วยตัวเอง
@app.route("/delete/<int:id_data>", methods=['GET'])
def delete(id_data):
    db = get_db_connection()
    try:
        cursor = db.cursor()
        cursor.execute('DELETE FROM tbl_booking WHERE table_id = ?', (id_data,))
        db.commit() 
    except Exception as e:
        print(f"An error occurred: {e}")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('detail'))


#Update for detail_book ตรงนี้คือแก้ไขข้อมูล ลูกค้าด้วยตัวเอง
@app.route('/update', methods=['GET', 'POST'])
def update():
    if request.method == 'POST':
        no = request.form['id']
        booking_fname = request.form['fname']
        booking_lname = request.form['lname']
        booking_email = request.form['email']
        booking_address = request.form['address']
        booking_city = request.form['city']
        booking_phone = request.form['phone']
        booking_time = request.form['time']
        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute('UPDATE tbl_booking SET booking_fname = ?, booking_lname = ?, booking_email = ?, booking_address= ?, booking_city = ?, booking_phone = ?, booking_time = ? WHERE no = ?'
                       , (booking_fname,booking_lname,booking_email,booking_address,booking_city,booking_phone,booking_time,no))
        db.commit()
        db.close()
        return redirect(url_for('detail'))





# ตรงนี้ส่วนของ ADMIN
# Route to display all clients หน้า HTML ของ admin.html
@app.route("/Admin", methods=['GET', 'POST'])
def Admin():
    db = get_db_connection()
    cursor = db.cursor()

    if request.method == 'POST':
        id = request.form['id']
        status = request.form['status']
        cursor.execute('UPDATE tbl_table SET table_status = ? WHERE id = ?', (status, id))
        db.commit()
        db.close()
        return redirect(url_for('Admin'))

    cursor.execute("SELECT * FROM tbl_booking")
    rows = cursor.fetchall()
    db.close()
    
    return render_template('admin.html', tbl_booking=rows)




#delete for admin อันนี้คือลบข้อมูลลูกค้า
@app.route("/delete_page_admin/<int:id_data>", methods=['GET'])
def delete_page_admin(id_data):
    db = get_db_connection()
    try:
        cursor = db.cursor()
        cursor.execute('DELETE FROM tbl_booking WHERE table_id = ?', (id_data,))
        db.commit()  # ใช้ db.commit() แทน cursor.commit()
    except Exception as e:
        print(f"An error occurred: {e}")
    finally:
        cursor.close()
        db.close()  # ปิดการเชื่อมต่อฐานข้อมูลเสมอ

    return redirect(url_for('Admin'))

#delete
#Booking for admin # สำหรับการ แก้ไขข้อมูลใน form ลูกค้า
@app.route('/update_page_admin', methods=['GET', 'POST'])
def update_page_admin():
    if request.method == 'POST':
        no = request.form['id']
        booking_fname = request.form['fname']
        booking_lname = request.form['lname']
        booking_email = request.form['email']
        booking_address = request.form['address']
        booking_city = request.form['city']
        booking_phone = request.form['phone']
        booking_time = request.form['time']
        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute('UPDATE tbl_booking SET booking_fname = ?, booking_lname = ?, booking_email = ?, booking_address= ?, booking_city = ?, booking_phone = ?, booking_time = ? WHERE no = ?'
                       , (booking_fname,booking_lname,booking_email,booking_address,booking_city,booking_phone,booking_time,no))
        db.commit()
        db.close()
        return redirect(url_for('Admin'))
    



# สำหรับรูปภาพ
# ตั้งค่าการอัปโหลด อันนี้พัง อย่าไปยุ่งเดี๋ยวระเบิด
@app.route('/upload_image', methods=['POST'])
def upload_image():
    if 'image' not in request.files:
        flash('No file part', 'danger')
        return redirect(url_for('Admin'))

    file = request.files['image']
    if file.filename == '':
        flash('No selected file', 'danger')
        return redirect(url_for('Admin'))

    if file:
        filename = secure_filename(file.filename)
        file_path = os.path.join('static/image', filename)
        file.save(file_path)
        flash('Image uploaded successfully!', 'success')
        return redirect(url_for('Admin'))

    return redirect(url_for('Admin'))

'''