import sqlite3

# เชื่อมต่อกับฐานข้อมูล
conn = sqlite3.connect('database.db')
cur = conn.cursor()

# สร้างตาราง users
cur.execute('''CREATE TABLE IF NOT EXISTS users
               (id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                is_admin BOOLEAN DEFAULT 0
                
)''')

# สร้างตาราง room
cur.execute('''CREATE TABLE IF NOT EXISTS room
               (id INTEGER PRIMARY KEY AUTOINCREMENT,
                room_type TEXT NOT NULL,
                room_number TEXT NOT NULL,
                image_url TEXT,
                description TEXT,
                price REAL NOT NULL,
                status TEXT DEFAULT 'Available')''')

# สร้างตาราง bookings และเชื่อมกับตาราง room ด้วย room_id เป็น Foreign Key
cur.execute('''CREATE TABLE IF NOT EXISTS bookings
               (id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                room_id INTEGER,
                first_name TEXT NOT NULL,
                last_name TEXT NOT NULL,a
                email TEXT NOT NULL,
                address TEXT,
                booking_date DATE NOT NULL,
                booking_time TIME NOT NULL,
                birth_date DATE,
                gender TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (room_id) REFERENCES room(id))''')

conn.commit()
conn.close()

print("Tables 'users', 'bookings', and 'room' created and linked successfully.")
