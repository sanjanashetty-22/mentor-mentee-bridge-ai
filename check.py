import sqlite3
con = sqlite3.connect("mentor.db")
rows = con.execute("SELECT username, role FROM users").fetchall()
for r in rows:
    print(r)
con.close()