import sqlite3

conn = sqlite3.connect("backend/gofood.db")
cur = conn.cursor()

cur.execute("""
UPDATE restaurants
SET latitude = ?, longitude = ?
WHERE id = ?
""", (
    -7.422685,
    109.229444,
    "d47826c5-468a-4808-9760-914dba65dc07"
))

conn.commit()
print("Koordinat berhasil diupdate")
conn.close()