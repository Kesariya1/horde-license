#!/usr/bin/env python3
"""Horde license server (stdlib + optional Postgres) with monthly expiry.

Device-bound keys are ECDSA-signed offline by the admin (unforgeable, work
without any network and prove "admin authorized THIS device"). The server adds
what offline keys can't: per-device EXPIRY (monthly subscription), plus REVOKE /
RE-ENABLE at any time. The same key keeps working month after month — the admin
just extends the device's expiry when the buyer pays. No new key to resend.

Storage:
  * Local/testing  -> SQLite file (LIC_DB, default server/licenses.db)
  * Cloud/selling  -> set DATABASE_URL (Postgres, e.g. free Neon) so expiry and
                      revocations survive redeploys. Auto-detected.

Env:
  PORT / LIC_PORT      listen port (cloud hosts inject PORT)
  LIC_ADMIN_TOKEN      admin bearer token (REQUIRED in cloud; never commit it)
  DATABASE_URL         Postgres URL -> use Postgres instead of SQLite
  LIC_DB               SQLite path (when no DATABASE_URL)
  LIC_DEFAULT_DAYS     default subscription length on register (default 30)

Endpoints
  GET  /v1/ping                                                        (health)
  POST /v1/check              {device_id, key}  -> {status, expires}    (app)
  POST /v1/admin/register     {device_id, key_b64, label?, days?}      (admin)
  POST /v1/admin/extend       {device_id, days?}   renew / add time     (admin)
  POST /v1/admin/revoke       {device_id}                              (admin)
  POST /v1/admin/reactivate   {device_id}                              (admin)
  GET  /v1/admin/list                                                  (admin)
status = active | expired | revoked | unknown
"""
import json, os, time, hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("PORT") or os.environ.get("LIC_PORT") or "8787")
PG_URL = os.environ.get("DATABASE_URL", "").strip()
USE_PG = PG_URL.startswith(("postgres://", "postgresql://"))
SQLITE_DB = os.environ.get("LIC_DB", os.path.join(HERE, "licenses.db"))
DEFAULT_DAYS = int(os.environ.get("LIC_DEFAULT_DAYS", "30"))
DAY = 86400.0

if USE_PG:
    import psycopg  # psycopg3; installed via requirements.txt in cloud

def admin_token():
    t = os.environ.get("LIC_ADMIN_TOKEN")
    if t: return t.strip()
    p = os.path.join(HERE, "admin_token.txt")
    return open(p).read().strip() if os.path.exists(p) else ""
ADMIN = admin_token()

def _conn():
    if USE_PG:
        return psycopg.connect(PG_URL, autocommit=True)
    import sqlite3
    return sqlite3.connect(SQLITE_DB)

def q(sql):
    return sql.replace("?", "%s") if USE_PG else sql

def init_schema():
    ts = "DOUBLE PRECISION" if USE_PG else "REAL"
    ddl = f"""CREATE TABLE IF NOT EXISTS devices(
        device_id TEXT PRIMARY KEY, key_b64 TEXT, label TEXT,
        status TEXT NOT NULL DEFAULT 'active',
        expires {ts}, created {ts}, updated {ts}, last_seen {ts})"""
    c = _conn(); cur = c.cursor(); cur.execute(ddl)
    # tolerate older DBs missing the column
    try:
        cur.execute(f"ALTER TABLE devices ADD COLUMN expires {ts}")
    except Exception:
        pass
    if not USE_PG: c.commit()
    cur.close(); c.close()

def status_for(st, exp, now):
    if st == "revoked": return "revoked"
    if exp and now > exp: return "expired"
    return "active"

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        try: return json.loads(self.rfile.read(n) or b"{}")
        except Exception: return {}

    def _is_admin(self):
        got = (self.headers.get("X-Admin-Token") or "").strip()
        return bool(ADMIN) and hmac.compare_digest(got, ADMIN)

    def do_GET(self):
        if self.path == "/v1/ping":
            return self._send(200, {"ok": True, "pg": USE_PG, "time": time.time()})
        if self.path == "/v1/admin/list":
            if not self._is_admin(): return self._send(401, {"error": "unauthorized"})
            now = time.time()
            c = _conn(); cur = c.cursor()
            cur.execute("SELECT device_id,label,status,expires,created,last_seen FROM devices ORDER BY created DESC")
            rows = cur.fetchall(); cur.close(); c.close()
            out = []
            for r in rows:
                did, label, st, exp, created, seen = r
                eff = status_for(st, exp, now)
                days_left = int((exp - now) / DAY) if exp else None
                out.append({"device_id": did, "label": label, "status": eff,
                            "raw_status": st, "expires": exp, "days_left": days_left,
                            "created": created, "last_seen": seen})
            return self._send(200, {"devices": out, "time": now})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        p = self.path; d = self._body(); now = time.time()

        if p == "/v1/check":
            did = (d.get("device_id") or "").strip()
            if not did: return self._send(400, {"error": "device_id required"})
            c = _conn(); cur = c.cursor()
            cur.execute(q("SELECT status,expires FROM devices WHERE device_id=?"), (did,))
            row = cur.fetchone()
            if row:
                cur.execute(q("UPDATE devices SET last_seen=? WHERE device_id=?"), (now, did))
                if not USE_PG: c.commit()
            cur.close(); c.close()
            if not row:
                return self._send(200, {"status": "unknown", "expires": None, "time": now})
            st, exp = row
            return self._send(200, {"status": status_for(st, exp, now), "expires": exp, "time": now})

        if p.startswith("/v1/admin/"):
            if not self._is_admin(): return self._send(401, {"error": "unauthorized"})
            did = (d.get("device_id") or "").strip()

            if p == "/v1/admin/register":
                if not did: return self._send(400, {"error": "device_id required"})
                days = float(d.get("days") or DEFAULT_DAYS)
                exp = now + days * DAY
                c = _conn(); cur = c.cursor()
                cur.execute(q("""INSERT INTO devices(device_id,key_b64,label,status,expires,created,updated,last_seen)
                    VALUES(?,?,?,'active',?,?,?,NULL)
                    ON CONFLICT(device_id) DO UPDATE SET key_b64=excluded.key_b64,
                    label=excluded.label, status='active', expires=excluded.expires,
                    updated=excluded.updated"""),
                    (did, d.get("key_b64"), d.get("label"), exp, now, now))
                if not USE_PG: c.commit()
                cur.close(); c.close()
                return self._send(200, {"ok": True, "device_id": did, "status": "active",
                                        "expires": exp, "days": days})

            if p == "/v1/admin/extend":
                days = float(d.get("days") or DEFAULT_DAYS)
                c = _conn(); cur = c.cursor()
                cur.execute(q("SELECT expires FROM devices WHERE device_id=?"), (did,))
                row = cur.fetchone()
                if not row:
                    cur.close(); c.close(); return self._send(404, {"error": "device not found"})
                cur_exp = row[0] or 0
                base = cur_exp if cur_exp > now else now   # renew early -> stacks; after lapse -> from now
                new_exp = base + days * DAY
                cur.execute(q("UPDATE devices SET expires=?,status='active',updated=? WHERE device_id=?"),
                            (new_exp, now, did))
                if not USE_PG: c.commit()
                cur.close(); c.close()
                return self._send(200, {"ok": True, "device_id": did, "status": "active",
                                        "expires": new_exp, "days_added": days})

            if p in ("/v1/admin/revoke", "/v1/admin/reactivate"):
                st = "revoked" if p.endswith("revoke") else "active"
                c = _conn(); cur = c.cursor()
                cur.execute(q("UPDATE devices SET status=?,updated=? WHERE device_id=?"), (st, now, did))
                n = cur.rowcount
                if not USE_PG: c.commit()
                cur.close(); c.close()
                if not n: return self._send(404, {"error": "device not found"})
                return self._send(200, {"ok": True, "device_id": did, "status": st})

            return self._send(404, {"error": "unknown admin action"})

        self._send(404, {"error": "not found"})

if __name__ == "__main__":
    if not ADMIN:
        raise SystemExit("No admin token. Set LIC_ADMIN_TOKEN (cloud) or server/admin_token.txt (local).")
    init_schema()
    print(f"Horde license server on 0.0.0.0:{PORT}  backend={'postgres' if USE_PG else 'sqlite:'+SQLITE_DB}  default_days={DEFAULT_DAYS}")
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
