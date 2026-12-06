"""
adding.py - add a new vehicle from the web page (matches the "+ Add vehicle" form).
Each system gets a row only when its section of the form is filled
(Vehicle make/model are required, so capture is always added).
"""
import logging
from datetime import date, datetime

from integration import SOURCES, get_connection, fetch_candidates, flatten
from matching import normalize, build_entities, rank_entities

logger = logging.getLogger(__name__)
SRC = {s["name"]: s for s in SOURCES}


def _insert(source, data, id_col=None):
    s = SRC[source]
    conn = get_connection(s["host"], s["db"])
    cur = conn.cursor()
    try:
        if id_col:
            cur.execute(f"SELECT COALESCE(MAX({id_col}), 0) + 1 FROM {s['table']}")
            data = {id_col: cur.fetchone()[0], **data}
        cols = ", ".join(data)
        marks = ", ".join(["%s"] * len(data))
        cur.execute(f"INSERT INTO {s['table']} ({cols}) VALUES ({marks})", list(data.values()))
        conn.commit()
        logger.info(f"ADDED to {s['table']}: {data}")
    finally:
        cur.close()
        conn.close()


def add_vehicle(form):
    g = lambda k: (form.get(k) or "").strip()
    n = lambda k: g(k) or None
    plate = normalize(g("vehicle_number"))
    if not 6 <= len(plate) <= 11:
        raise ValueError("Enter a valid vehicle number (6 to 11 letters/digits).")
    if not (g("vehicle_make") and g("vehicle_model")):
        raise ValueError("Make and model are required.")

    entities = build_entities(flatten(fetch_candidates([plate])[0]))
    if any(e["canonical"] == plate and e["registered"] for e in entities):
        raise ValueError(f"{plate} is already registered.")
    similar = rank_entities(plate, entities, None, 0.85)
    note = ""
    if similar:
        note = (f" A very similar plate already exists ({similar[0]['entity']['canonical']}); "
                "check that this is a different vehicle.")

    today = date.today().isoformat()
    cap_dt = g("capture_datetime").replace("T", " ")
    if len(cap_dt) == 16:
        cap_dt += ":00"
    cap_dt = cap_dt or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    steps = []
    if any(g(k) for k in ("registered_on", "registering_authority", "owner_name",
                          "vehicle_class", "registration_status")):
        steps.append(("Registration", "registration", {
            "registration_number": plate, "registered_on": n("registered_on") or today,
            "registering_authority": n("registering_authority"), "owner_name": n("owner_name"),
            "vehicle_class": n("vehicle_class"),
            "registration_status": g("registration_status") or "Valid"}, "registration_id"))
    steps.append(("Capture", "capture", {
        "plate_number": plate, "vehicle_type": n("vehicle_type"),
        "vehicle_make": g("vehicle_make"), "vehicle_model": g("vehicle_model"),
        "vehicle_color": n("vehicle_color"), "capture_datetime": cap_dt,
        "camera_id": g("camera_id") or "WEB", "location": n("location")}, "capture_id"))
    if g("policy_id"):
        expiry = n("policy_expiry")
        status = g("insurance_status") or ("Active" if (expiry and expiry >= today) else "Expired")
        steps.append(("Insurance", "insurance", {
            "policy_id": g("policy_id"), "vehicle_registration": plate,
            "insurer_name": n("insurer_name"), "policy_start": n("policy_start"),
            "policy_expiry": expiry, "premium": n("premium"),
            "insurance_status": status}, None))
    steps.append(("Theft/Shredding", "incident", {
        "vehicle_ref": plate, "theft_status": g("theft_status") or "Clear",
        "recovery_status": g("recovery_status") or "N/A",
        "shredding_status": g("shredding_status") or "Active",
        "shredding_date": n("shredding_date")}, "incident_id"))
    if any(g(k) for k in ("report_date", "report_status", "risk_level",
                          "recommended_action", "reason")):
        steps.append(("Ministry", "ministry", {
            "vehicle_number": plate, "report_date": n("report_date") or today,
            "reason": n("reason"), "risk_level": n("risk_level"),
            "recommended_action": n("recommended_action"),
            "report_status": n("report_status")}, "report_id"))

    done, failed = [], []
    for i, (label, source, data, id_col) in enumerate(steps):
        try:
            _insert(source, data, id_col)
            done.append(label)
        except Exception as e:
            if i == 0:
                raise
            logger.error(f"Add failed for {label}: {e}")
            failed.append(f"{label}: {e}")
    return {"plate": plate, "done": done, "failed": failed, "note": note,
            "message": f"{plate} saved in: {', '.join(done)}.{note}"}
