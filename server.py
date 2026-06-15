#!/usr/bin/env python3
"""MiniAnki 服务器：HTTPS 静态页 + SQLite 卡片存储（单卡保存不再重写整个 JSON）"""

import json
import os
import sqlite3
import ssl
import threading
import traceback
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
DATA_FILE = DATA_DIR / "minianaki-data.json"
DB_FILE = DATA_DIR / "minianaki.db"
_file_lock = threading.Lock()
API_VERSION = 2


def _conn():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_FILE, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS cards (
                id TEXT PRIMARY KEY,
                data TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        conn.commit()


def migrate_json_if_needed():
    init_db()
    with _conn() as conn:
        count = conn.execute("SELECT COUNT(*) AS n FROM cards").fetchone()["n"]
        if count > 0 or not DATA_FILE.exists():
            return
        try:
            with DATA_FILE.open("r", encoding="utf-8") as f:
                payload = json.load(f)
        except (OSError, json.JSONDecodeError):
            return
        for card in payload.get("cards", []):
            cid = card.get("id")
            if not cid:
                continue
            conn.execute(
                "INSERT OR REPLACE INTO cards (id, data) VALUES (?, ?)",
                (cid, json.dumps(card, ensure_ascii=False, separators=(",", ":"))),
            )
        settings = payload.get("settings") or {}
        conn.execute(
            "INSERT OR REPLACE INTO meta (key, value) VALUES ('settings', ?)",
            (json.dumps(settings, ensure_ascii=False, separators=(",", ":")),),
        )
        conn.commit()
        print(f"已从 JSON 迁移 {len(payload.get('cards', []))} 张卡片到 SQLite")


def read_data():
    migrate_json_if_needed()
    with _conn() as conn:
        rows = conn.execute("SELECT data FROM cards").fetchall()
        row = conn.execute("SELECT value FROM meta WHERE key='settings'").fetchone()
    settings = {}
    if row:
        try:
            settings = json.loads(row["value"])
        except json.JSONDecodeError:
            settings = {}
    cards = []
    for row in rows:
        try:
            cards.append(json.loads(row["data"]))
        except json.JSONDecodeError:
            continue
    return {
        "version": 1,
        "cards": cards,
        "settings": settings,
        "savedAt": datetime.now(timezone.utc).isoformat(),
    }


def write_data(payload):
    with _file_lock:
        init_db()
        with _conn() as conn:
            conn.execute("DELETE FROM cards")
            for card in payload.get("cards", []):
                cid = card.get("id")
                if not cid:
                    continue
                conn.execute(
                    "INSERT INTO cards (id, data) VALUES (?, ?)",
                    (cid, json.dumps(card, ensure_ascii=False, separators=(",", ":"))),
                )
            conn.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('settings', ?)",
                (json.dumps(payload.get("settings") or {}, ensure_ascii=False, separators=(",", ":")),),
            )
            conn.commit()
        backup_json(payload)


def upsert_card(card):
    cid = card.get("id")
    if not cid:
        raise ValueError("Missing card id")
    blob = json.dumps(card, ensure_ascii=False, separators=(",", ":"))
    with _file_lock:
        init_db()
        with _conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO cards (id, data) VALUES (?, ?)",
                (cid, blob),
            )
            conn.commit()


def update_settings(settings):
    with _file_lock:
        init_db()
        with _conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO meta (key, value) VALUES ('settings', ?)",
                (json.dumps(settings or {}, ensure_ascii=False, separators=(",", ":")),),
            )
            conn.commit()


def backup_json(payload):
    try:
        payload = dict(payload)
        payload["savedAt"] = datetime.now(timezone.utc).isoformat()
        tmp = DATA_FILE.with_suffix(".json.tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        tmp.replace(DATA_FILE)
    except OSError as e:
        print(f"JSON 备份失败（不影响 SQLite）: {e}")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} - {fmt % args}")

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        path = self.path.split("?")[0]
        if path in ("/", "/index.html") or path.endswith(".html"):
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def _read_json_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            raise ValueError("Empty body")
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def _send_json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        try:
            if path == "/api/health":
                self._send_json({"ok": True, "api": API_VERSION})
                return
            if path == "/api/data":
                self._send_json(read_data())
                return
        except Exception as e:
            print(f"GET {path} error: {e}")
            traceback.print_exc()
            self.send_error(500, "Server error")
            return
        super().do_GET()

    def do_POST(self):
        path = self.path.split("?")[0]
        try:
            if path == "/api/card":
                card = self._read_json_body()
                upsert_card(card)
                self._send_json({"ok": True, "id": card["id"]})
                return
            if path == "/api/settings":
                update_settings(self._read_json_body())
                self._send_json({"ok": True})
                return
            if path == "/api/data":
                write_data(self._read_json_body())
                self._send_json({"ok": True})
                return
        except json.JSONDecodeError as e:
            print(f"POST {path} JSON error: {e}")
            self.send_error(400, "Invalid JSON")
            return
        except ValueError as e:
            self.send_error(400, str(e))
            return
        except OSError as e:
            print(f"POST {path} write error: {e}")
            self.send_error(507, "Disk write failed")
            return
        except Exception as e:
            print(f"POST {path} error: {e}")
            traceback.print_exc()
            self.send_error(500, "Server error")
            return
        self.send_error(404)


def wrap_ssl(httpd):
    cert = ROOT / "certs" / "cert.pem"
    key = ROOT / "certs" / "key.pem"
    use_ssl = os.environ.get("SSL", "").lower() in ("1", "true", "yes")
    if use_ssl and cert.is_file() and key.is_file():
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(str(cert), str(key))
        httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
        return "https"
    if use_ssl:
        print("警告: SSL=1 但未找到 certs/cert.pem，仍以 HTTP 运行")
    return "http"


if __name__ == "__main__":
    init_db()
    migrate_json_if_needed()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8080"))
    httpd = ThreadingHTTPServer((host, port), Handler)
    scheme = wrap_ssl(httpd)
    print(f"MiniAnki v{API_VERSION}: {scheme}://{host}:{port}")
    print(f"SQLite: {DB_FILE}")
    print(f"JSON 备份: {DATA_FILE}")
    httpd.serve_forever()
