"""Writes a new vehicle into the 5 source databases (called by the /add_vehicle route).

One row is inserted per system, using the same SOURCES / connections as integration.py:
  capture      -> vehicle_capture      (always inserted)
  registration -> registration_info    (only if at least one field is filled)
  insurance    -> policy_records       (only if at least one field is filled)
  incident     -> vehicle_incidents    (only if at least one field is filled)
  ministry     -> ministry_reports     (only if at least one field is filled)

Blank fields are left out of the INSERT, so the database defaults / auto-increment apply.

How the write works (changed from the first version):
  1. Duplicate check on every reachable system first (read-only, nothing written yet).
  2. Insert + COMMIT one system at a time, registration first. Committing right away
     (instead of keeping 5 connections open with uncommitted rows) removes the
     "1205 Lock wait timeout" that happens when one table points to a row another
     open connection has not committed yet.
  3. If a later system fails, the rows already committed are deleted again (undo).
  4. ALLOW_SKIP: a system that is switched off, unreachable or refuses INSERT (errors 1044,
     1045, 1142, 2003 ...) is skipped instead of cancelling everything. Registration is the
     authority system and is never skipped. Set ALLOW_SKIP = False for strict all-or-nothing.
"""
import logging
import re

from integration import SOURCES, get_connection
from matching import normalize

logger = logging.getLogger(__name__)

ALLOW_SKIP = True                 # False = every system must accept the vehicle or nothing is saved
AUTHORITY = "registration"        # never skipped
SKIPPABLE_ERRNOS = {1044, 1045, 1142, 1143, 2003, 2005, 2006, 2013}   # access denied / host down

# form field names == column names (same keys app.py reads from each row)
FIELDS = {
    "capture": ["vehicle_type", "vehicle_make", "vehicle_model", "vehicle_color",
                "location", "capture_datetime", "camera_id"],
    "registration": ["registered_on", "registering_authority", "owner_name",
                     "vehicle_class", "registration_status"],
    "insurance": ["policy_id", "insurer_name", "policy_start", "policy_expiry",
                  "premium", "insurance_status"],
    "incident": ["theft_status", "recovery_status", "shredding_status", "shredding_date"],
    "ministry": ["report_date", "report_status", "risk_level", "recommended_action", "reason"],
}


class DuplicateVehicle(Exception):
    """Raised when the plate already exists in a system we are about to write to."""


_INT_TYPES = {"tinyint", "smallint", "mediumint", "int", "integer", "bigint"}


def _required_missing(cur, s):
    """Columns that are NOT NULL, have no default and are not auto-increment (insert must set them)."""
    cur.execute(
        "SELECT COLUMN_NAME, DATA_TYPE FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND IS_NULLABLE='NO' AND COLUMN_DEFAULT IS NULL "
        "AND EXTRA NOT LIKE %s AND EXTRA NOT LIKE %s",
        (s["db"], s["table"], "%auto_increment%", "%GENERATED%"))
    return [(r[0], str(r[1]).lower()) for r in cur.fetchall()]


def _next_id(cur, s, col, data_type):
    """Next id in the same style as the existing ones: 41 -> 42, 'CAP0007' -> 'CAP0008'."""
    cur.execute(f"SELECT `{col}` FROM {s['table']}")
    vals = [r[0] for r in cur.fetchall() if r[0] is not None]
    if data_type in _INT_TYPES:
        return (max(vals) if vals else 0) + 1
    best = None
    for v in vals:
        m = re.match(r"^(.*?)(\d+)$", str(v))
        if m and (best is None or int(m.group(2)) > int(best.group(2))):
            best = m
    if not best:
        raise ValueError(f"Cannot auto-generate {s['table']}.{col}: no existing ids to copy the format from")
    digits = best.group(2)
    return f"{best.group(1)}{int(digits) + 1:0{len(digits)}d}"


def _clean(col, value):
    value = (value or "").strip()
    if not value:
        return None
    if col == "capture_datetime":          # datetime-local gives 2026-10-21T01:00
        value = value.replace("T", " ")
    return value


def _skippable(err, s):
    return (ALLOW_SKIP and s["name"] != AUTHORITY
            and getattr(err, "errno", None) in SKIPPABLE_ERRNOS)


def _write_one(s, vals, plate):
    """Insert the vehicle into ONE system and commit. Raises on any problem."""
    conn = get_connection(s["host"], s["db"])
    try:
        cur = conn.cursor()
        vals = dict(vals)
        # NOT NULL columns without a default (e.g. capture_id): generate ids, else explain
        for col, dtype in _required_missing(cur, s):
            if col == s["plate_col"] or col in vals:
                continue
            if col.lower().endswith("id"):
                vals[col] = _next_id(cur, s, col, dtype)
                logger.info(f"Generated {s['table']}.{col} = {vals[col]}")
            else:
                raise ValueError(f"{s['table']}.{col} is required but the form has no field for it")
        cols = [s["plate_col"]] + list(vals)
        sql = (f"INSERT INTO {s['table']} (" + ", ".join(f"`{c}`" for c in cols) + ") "
               f"VALUES (" + ", ".join(["%s"] * len(cols)) + ")")
        cur.execute(sql, [plate] + list(vals.values()))
        conn.commit()
        cur.close()
    except BaseException:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        try:
            conn.close()
        except Exception:
            pass


def add_vehicle_record(form):
    """Returns {"added": [system names], "skipped": [{"system":..., "reason":...}]}."""
    plate = form["vehicle_number"].strip().upper()
    key = normalize(plate)

    jobs = []
    for s in SOURCES:
        vals = {c: _clean(c, form.get(c)) for c in FIELDS[s["name"]]}
        vals = {c: v for c, v in vals.items() if v is not None}
        if s["name"] in ("capture", AUTHORITY) or vals:   # registration row is always created
            jobs.append((s, vals))
    jobs.sort(key=lambda j: j[0]["name"] != AUTHORITY)       # registration first

    skipped, todo = [], []

    # 1) read-only duplicate check on every reachable system
    for s, vals in jobs:
        try:
            conn = get_connection(s["host"], s["db"])
            try:
                cur = conn.cursor()
                cur.execute(f"SELECT {s['plate_col']} FROM {s['table']}")
                if any(normalize(r[0]) == key for r in cur.fetchall()):
                    raise DuplicateVehicle(f"{plate} already in {s['table']}")
                cur.close()
            finally:
                conn.close()
            todo.append((s, vals))
        except DuplicateVehicle:
            raise
        except Exception as e:
            if not _skippable(e, s):
                raise
            skipped.append({"system": s["name"], "reason": str(e)})
            logger.warning(f"Skipping {s['name']} for {plate} (check): {e}")

    # 2) insert + commit one system at a time; undo earlier ones if a later one fails
    committed = []
    try:
        for s, vals in todo:
            try:
                _write_one(s, vals, plate)
                committed.append(s)
                logger.info(f"Inserted {plate} into {s['table']}")
            except Exception as e:
                if not _skippable(e, s):
                    raise
                skipped.append({"system": s["name"], "reason": str(e)})
                logger.warning(f"Skipping {s['name']} for {plate} (insert): {e}")
    except BaseException:
        for s in reversed(committed):
            try:
                c = get_connection(s["host"], s["db"])
                cur = c.cursor()
                cur.execute(f"DELETE FROM {s['table']} WHERE {s['plate_col']}=%s", (plate,))
                c.commit()
                cur.close()
                c.close()
                logger.warning(f"Rolled back {plate} from {s['table']}")
            except Exception as undo_err:
                logger.error(f"Could not undo insert in {s['table']} for {plate}: {undo_err}")
        raise

    return {"added": [s["name"] for s in committed], "skipped": skipped}
