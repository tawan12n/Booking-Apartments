import sqlite3


conn = sqlite3.connect('database.db')
cur = conn.cursor()


cur.execute('''CREATE TABLE IF NOT EXISTS book_infront (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    check_in TEXT NOT NULL,
    check_out TEXT NOT NULL,
    guests INTEGER NOT NULL,
    rooms INTEGER NOT NULL
)''')

conn.commit()
conn.close()