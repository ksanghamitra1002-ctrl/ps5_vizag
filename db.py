"""Shared SQLite database for the caller app and the control room."""
import json, os, sqlite3

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ps5.db")

def run(sql, args=()):
    con = sqlite3.connect(PATH, timeout=10)
    with con:
        con.execute("CREATE TABLE IF NOT EXISTS reports(ref TEXT PRIMARY KEY, data TEXT)")
        con.execute("CREATE TABLE IF NOT EXISTS dispatch(incident TEXT PRIMARY KEY, unit TEXT)")
        con.execute("CREATE TABLE IF NOT EXISTS closed(incident TEXT PRIMARY KEY)")
        con.execute("CREATE TABLE IF NOT EXISTS alerts(incident TEXT PRIMARY KEY, tried INT, state TEXT)")
        rows = con.execute(sql, args).fetchall()
    con.close()
    return rows

def add(report):
    run("INSERT INTO reports VALUES(?,?)", (report["ref"], json.dumps(report)))

def reports():
    return [json.loads(d) for (d,) in run("SELECT data FROM reports ORDER BY rowid")]

def dispatches():
    return dict(run("SELECT incident, unit FROM dispatch"))

def save_dispatches(d):
    run("DELETE FROM dispatch")
    for item in d.items():
        run("INSERT INTO dispatch VALUES(?,?)", item)

def closed():
    return {i for (i,) in run("SELECT incident FROM closed")}

def close(i):
    run("INSERT OR IGNORE INTO closed VALUES(?)", (i,))
    run("DELETE FROM dispatch WHERE incident=?", (i,))

def alert(i):
    rows = run("SELECT tried, state FROM alerts WHERE incident=?", (i,))
    return rows[0] if rows else (0, "Alert sent")

def set_alert(i, tried, state):
    run("INSERT OR REPLACE INTO alerts VALUES(?,?,?)", (i, tried, state))

def reset():
    for t in ("reports", "dispatch", "closed", "alerts"):
        run(f"DELETE FROM {t}")
