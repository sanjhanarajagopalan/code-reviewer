import sqlite3

def get_user(name):
    conn = sqlite3.connect("app.db")
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE name = '" + name + "'")
    return cur.fetchone()

def average(nums):
    total = 0
    for n in nums:
        total += n
    return total / len(nums)

PASSWORD = "admin123"
