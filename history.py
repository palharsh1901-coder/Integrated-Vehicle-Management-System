"""
history.py - vehicle photos + timeline for the History section.
Photos live on disk: static/vehicle_images/<PLATE>/<YYYYmmdd_HHMMSS>_<source>.<ext>
No database change is needed.
"""
import base64
import logging
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime, date

from matching import normalize

logger = logging.getLogger(__name__)
IMG_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "vehicle_images")
MAX_BYTES = 8 * 1024 * 1024
LABELS = {"scan": "Scanned image", "upload": "Uploaded photo", "add": "Added with vehicle"}


def _ext(data):
    """Detect real image type from the first bytes (never trust the file name)."""
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def save_image(plate, data, source="upload"):
    plate = normalize(plate)
    if not plate or not data:
        return None
    if len(data) > MAX_BYTES:
        raise ValueError("Image is too large (max 8 MB).")
    ext = _ext(data)
    if not ext:
        raise ValueError("Only JPG, PNG or WebP images are allowed.")
    folder = os.path.join(IMG_ROOT, plate)
    os.makedirs(folder, exist_ok=True)
    name = f"{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}_{source}.{ext}"
    with open(os.path.join(folder, name), "wb") as fh:
        fh.write(data)
    logger.info(f"Saved image {plate}/{name}")
    return name


def save_data_url(plate, data_url, source="scan"):
    """For the photo taken by the scan feature (sent as a data: URL)."""
    m = re.match(r"^data:image/(?:jpeg|jpg|png|webp);base64,(.+)$", data_url or "", re.S)
    if not m:
        return None
    return save_image(plate, base64.b64decode(m.group(1)), source)


def list_photos(plates):
    """Newest first. plates = canonical plate + noisy variants."""
    out = []
    for p in {normalize(x) for x in plates if x}:
        folder = os.path.join(IMG_ROOT, p)
        if not os.path.isdir(folder):
            continue
        for fn in os.listdir(folder):
            m = re.match(r"^(\d{8}_\d{6})_\d+_(\w+)\.(jpg|png|webp)$", fn)
            if not m:
                continue
            taken = datetime.strptime(m.group(1), "%Y%m%d_%H%M%S")
            out.append({"path": f"vehicle_images/{p}/{fn}", "taken": taken,
                        "taken_text": taken.strftime("%d %b %Y, %H:%M"),
                        "source": LABELS.get(m.group(2), m.group(2).title())})
    out.sort(key=lambda x: x["taken"], reverse=True)
    return out


def _dt(v):
    if isinstance(v, datetime):
        return v
    if isinstance(v, date):
        return datetime(v.year, v.month, v.day)
    try:
        return datetime.strptime(str(v)[:19].replace("T", " "), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        try:
            return datetime.strptime(str(v)[:10], "%Y-%m-%d")
        except ValueError:
            return None


def build_timeline(members):
    """members: entity members [{'source','plate','row'}]. Returns events, newest first."""
    ev = []

    def add(when, kind, icon, title, detail):
        d = _dt(when)
        if d:
            ev.append({"when": d, "when_text": d.strftime("%d %b %Y"), "kind": kind,
                       "icon": icon, "title": title, "detail": detail})

    for m in members:
        r, s = m["row"], m["source"]
        if s == "registration":
            add(r.get("registered_on"), "good", "📄", "Registered",
                f"{r.get('registering_authority') or '-'} · Owner: {r.get('owner_name') or '-'} · "
                f"Class: {r.get('vehicle_class') or '-'} · Status: {r.get('registration_status') or '-'}")
        elif s == "capture":
            add(r.get("capture_datetime"), "info", "📷", "Captured by camera",
                f"{r.get('vehicle_make') or ''} {r.get('vehicle_model') or ''} · "
                f"{r.get('vehicle_color') or '-'} · Camera {r.get('camera_id') or '-'} · "
                f"{r.get('location') or '-'}" + (f" · Recorded as {m['plate']}" if m.get("noisy") else ""))
        elif s == "insurance":
            add(r.get("policy_start"), "good", "🛡️", "Insurance policy started",
                f"Policy {r.get('policy_id') or '-'} · {r.get('insurer_name') or '-'} · "
                f"Premium {r.get('premium') or '-'} · Status: {r.get('insurance_status') or '-'}")
            add(r.get("policy_expiry"), "warn", "⏳", "Insurance policy expiry",
                f"Policy {r.get('policy_id') or '-'} valid until this date")
        elif s == "incident":
            add(r.get("theft_report_date") or r.get("theft_date"), "bad", "⚠️", "Theft record",
                f"Theft status: {r.get('theft_status') or '-'} · Recovery: {r.get('recovery_status') or '-'}")
            add(r.get("shredding_date"), "bad", "♻️", "Shredding record",
                f"Shredding status: {r.get('shredding_status') or '-'}")
        elif s == "ministry":
            add(r.get("report_date"), "warn", "🏛️", "Ministry report",
                f"{r.get('reason') or '-'} · Risk: {r.get('risk_level') or '-'} · "
                f"Action: {r.get('recommended_action') or '-'} · Status: {r.get('report_status') or '-'}")
    ev.sort(key=lambda e: e["when"], reverse=True)
    return ev


# ------------------------------------------------------------------
# Search history (last searches, kept in a small local SQLite file)
# ------------------------------------------------------------------
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "search_history.db")
KEEP = 200          # stored
SHOW = 50           # shown in the History tab (always >= 20)


def _conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.execute("""CREATE TABLE IF NOT EXISTS searches (
                   id INTEGER PRIMARY KEY AUTOINCREMENT, searched_at TEXT, searched TEXT,
                   resolved TEXT, decision TEXT, make_model TEXT, score REAL, photo TEXT)""")
    return c


def log_search(searched, resolved=None, decision=None, make_model=None, score=None, photo=None):
    """Never lets a logging problem break the search itself."""
    try:
        with closing(_conn()) as c:
            c.execute("INSERT INTO searches (searched_at, searched, resolved, decision, make_model,"
                      " score, photo) VALUES (?,?,?,?,?,?,?)",
                      (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), searched, resolved,
                       decision, make_model, score, photo))
            c.execute("DELETE FROM searches WHERE id NOT IN "
                      "(SELECT id FROM searches ORDER BY id DESC LIMIT ?)", (KEEP,))
            c.commit()
    except Exception as e:
        logger.error(f"Could not log search: {e}")


def recent_searches(limit=SHOW):
    try:
        with closing(_conn()) as c:
            rows = c.execute("SELECT searched_at, searched, resolved, decision, make_model, score, photo"
                             " FROM searches ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    except Exception as e:
        logger.error(f"Could not read search history: {e}")
        return []
    out = []
    for at, searched, resolved, decision, mm, score, photo in rows:
        d = datetime.strptime(at, "%Y-%m-%d %H:%M:%S")
        out.append({"when_text": d.strftime("%d %b %Y, %H:%M"), "searched": searched,
                    "resolved": resolved, "decision": decision, "make_model": (mm or "").strip(),
                    "score": score, "photo": photo})
    return out


def clear_searches():
    with closing(_conn()) as c:
        c.execute("DELETE FROM searches")
        c.commit()
