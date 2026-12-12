"""Serve the app and persist contributed menus and price rows."""
import base64
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import re
from secrets import compare_digest
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "public/catalog.json"
DATABASE = Path(os.environ.get("MENU_DATABASE", ROOT / "work/contributions.sqlite3"))
MAX_FILE = 5 * 1024 * 1024
# Uploads are administrative until moderation and abuse controls exist.
MENU_UPLOAD_KEY = os.environ.get('MENU_UPLOAD_KEY', '')


def connect():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE)
    connection.execute("""CREATE TABLE IF NOT EXISTS menus (
        id INTEGER PRIMARY KEY, venue TEXT, mime TEXT, attachment BLOB, offers TEXT
    )""")
    return connection


def attachment_type(data):
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    raise ValueError("Choose a PDF, PNG, JPEG or WebP menu.")


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        try:
            super().log_message(format, *args)
        except OSError:
            # The preview can outlive the terminal attached to stderr.
            pass

    def payload(self, value, status=200):
        output = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(output)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(output)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/app-config.json":
            self.payload({"uploadsEnabled": bool(MENU_UPLOAD_KEY)})
            return
        if path == "/healthz":
            self.payload({"status": "ok"})
            return
        if path == "/catalog.json":
            catalog = json.loads(CATALOG.read_text())
            with connect() as db:
                catalog["uploads"] = []
                for menu_id, venue_id, raw in db.execute("SELECT id, venue, offers FROM menus ORDER BY id"):
                    catalog["uploads"].append(dict(venueId=venue_id, source=f"/menu-file/{menu_id}"))
                    catalog["offers"].extend(dict(row, source=f"/menu-file/{menu_id}") for row in json.loads(raw))
            self.payload(catalog)
            return
        if path.startswith("/menu-file/"):
            try:
                menu_id = int(path.rsplit("/", 1)[1])
            except ValueError:
                self.send_error(404)
                return
            with connect() as db:
                row = db.execute("SELECT mime, attachment FROM menus WHERE id = ?", (menu_id,)).fetchone()
            if not row:
                self.send_error(404)
                return
            mime, attachment = row
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(attachment)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Disposition", "attachment")
            self.end_headers()
            self.wfile.write(attachment)
            return
        super().do_GET()

    def do_POST(self):
        if urlparse(self.path).path != "/menus":
            self.send_error(404)
            return
        # A public, anonymous upload endpoint would allow anyone to exhaust
        # the attached database volume or inject fabricated menu prices.
        if not MENU_UPLOAD_KEY:
            self.payload({"error": "Menu uploads are not enabled."}, 403)
            return
        supplied_key = self.headers.get("X-Upload-Key", "")
        if not supplied_key or not compare_digest(supplied_key, MENU_UPLOAD_KEY):
            self.payload({"error": "An admin upload key is required."}, 401)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8 * 1024 * 1024:
                raise ValueError("Menu upload is too large.")
            submitted = json.loads(self.rfile.read(size))
            venues = json.loads(CATALOG.read_text())["venues"]
            venue = submitted["venueId"]
            if not any(place["id"] == venue for place in venues):
                raise ValueError("Select a restaurant from the list.")
            attachment = base64.b64decode(submitted["attachment"], validate=True)
            if len(attachment) > MAX_FILE:
                raise ValueError("Menu files must be 5 MB or smaller.")
            mime = attachment_type(attachment)
            offers = []
            if len(submitted["offers"]) > 150:
                raise ValueError("Add up to 150 items per upload.")
            for row in submitted["offers"]:
                name = row["name"].strip()
                category = row["category"].strip()
                variant = row.get("variant", "").strip()[:70]
                if re.search(r"[\u0590-\u05ff]", name + category + variant):
                    raise ValueError("Enter English item names, categories and portions. You can attach a Hebrew menu.")
                price = Decimal(str(row["price"]).replace(",", "."))
                if not name or not category or len(name) > 150 or len(category) > 50:
                    raise ValueError("Each item needs a name and category.")
                if not price.is_finite() or not 0 < price <= 10000 or price != price.quantize(Decimal(".01")):
                    raise ValueError("Enter a valid price in ₪.")
                if row["channel"] not in {"Dine-in menu", "Takeaway menu", "Delivery menu", "Channel unknown"}:
                    raise ValueError("Choose a price source.")
                offers.append(dict(venueId=venue, name=name, category=category, price=float(price),
                                   variant=variant, channel=row["channel"],
                                   checked=date.today().isoformat(), note="Community upload"))
            with connect() as db:
                db.execute("INSERT INTO menus (venue, mime, attachment, offers) VALUES (?, ?, ?, ?)",
                           (venue, mime, attachment, json.dumps(offers, ensure_ascii=False)))
        except (ValueError, KeyError, TypeError, AttributeError, InvalidOperation) as error:
            self.payload({"error": str(error) if isinstance(error, ValueError) else "Check the upload fields."}, 400)
            return
        self.payload({"items": len(offers)}, 201)


if __name__ == "__main__":
    with connect():
        pass
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "3000"))), partial(Handler, directory=ROOT / "public")).serve_forever()
