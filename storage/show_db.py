import sqlite3

conn = sqlite3.connect("storage/forest_fire.db")
conn.row_factory = sqlite3.Row

print("tables:", [r[0] for r in conn.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")])
print("schema detection_events:")
for row in conn.execute("PRAGMA table_info(detection_events)"):
    print(f"  {row['name']:20} {row['type']}")
print("jumlah event:", conn.execute("SELECT COUNT(*) FROM detection_events").fetchone()[0])
print("event terbaru:")
for row in conn.execute("SELECT * FROM detection_events ORDER BY last_seen_at DESC LIMIT 5"):
    print(" ", dict(row))
