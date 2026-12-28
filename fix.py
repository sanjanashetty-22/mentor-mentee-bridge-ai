import sqlite3
con = sqlite3.connect("mentor.db")
con.execute("UPDATE users SET role='Alumni' WHERE username='sanvitha'")
con.commit()
print("Fixed - sanvitha is now Alumni")
con.close()