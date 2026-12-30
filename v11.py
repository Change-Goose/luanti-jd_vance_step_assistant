"""Wake v11 – Geburtsdatum, Abrufprotokoll, Registrierung aus, Auto-Update."""
import datetime as dt, html, json, time
W = {}
def setup():
    with W["db"].tx("users.db") as c:
        c.execute("CREATE TABLE IF NOT EXISTS birth(user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE, value TEXT NOT NULL)")
        c.execute("CREATE TABLE IF NOT EXISTS access(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, ohash TEXT NOT NULL, entry TEXT NOT NULL)")

def alt_url(cfg):
    u = str(cfg.get("alt_server") or "")
    return u if u.startswith("https://") else ""

def alt_link(cfg, T):
    u = alt_url(cfg)
    return f'<p><a class="btn small" href="{html.escape(u)}">{html.escape(T.get(805, ""))}</a></p>' if u else ""

def parse_date(v):
    try: d = dt.date.fromisoformat(v)
    except (TypeError, ValueError): return None
    return d if 1900 <= d.year and d <= dt.date.today() else None

def birth(c, uid):
    r = c.execute("SELECT value FROM birth WHERE user_id=?", (uid,)).fetchone()
    d = parse_date(W["wc"].dec(r["value"], f"birth|{uid}")) if r else None
    if not d: return {"birth_date": "", "over16": "", "over18": ""}
    t = dt.date.today()
    age = t.year - d.year - ((t.month, t.day) < (d.month, d.day))
    return {"birth_date": d.isoformat(), "over16": "ja" if age >= 16 else "nein", "over18": "ja" if age >= 18 else "nein"}

def save_birth(uid, value):
    with W["db"].tx("users.db") as c:
        if not value: c.execute("DELETE FROM birth WHERE user_id=?", (uid,))
        elif parse_date(value): c.execute("INSERT OR REPLACE INTO birth VALUES(?,?)", (uid, W["wc"].enc(value, f"birth|{uid}")))
        else: return False
    return True

def log_access(uid, ohash, fields):
    e = W["wc"].enc(json.dumps({"time": int(time.time()), "fields": fields}), f"access|{uid}")
    with W["db"].tx("users.db") as c:
        c.execute("INSERT INTO access(user_id,ohash,entry) VALUES(?,?,?)", (uid, ohash, e))
        c.execute("DELETE FROM access WHERE user_id=? AND ohash=? AND id NOT IN (SELECT id FROM access WHERE user_id=? AND ohash=? ORDER BY id DESC LIMIT 100)", (uid, ohash) * 2)

def init(ns):
    W.update(ns)
    app, login = ns["app"], ns["login_required"]

    @app.put("/api/birth")
    @login
    def put_birth():
        ok = save_birth(W["g"].user["id"], str((W["request"].get_json(silent=True) or {}).get("value", "")))
        return W["jsonify"]({"ok": True}) if ok else W["bad"](515)

    @app.get("/api/sites/<int:sid>/access")
    @login
    def get_access(sid):
        uid = W["g"].user["id"]
        with W["db"].tx("users.db") as c:
            rows = c.execute("SELECT a.entry FROM access a JOIN sites s ON s.user_id=a.user_id AND s.ohash=a.ohash "
                             "WHERE s.id=? AND s.user_id=? ORDER BY a.id DESC", (sid, uid)).fetchall()
        return W["jsonify"]({"ok": True, "items": [json.loads(W["wc"].dec(r["entry"], f"access|{uid}")) for r in rows]})
