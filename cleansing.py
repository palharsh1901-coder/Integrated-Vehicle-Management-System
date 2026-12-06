"""
cleansing.py - Phase 2: remove noise / anomalies from the recorded data.
run(apply=False) -> preview plan.   run(apply=True) -> executes UPDATEs and logs them.
"""
import logging
from collections import Counter
from datetime import date, datetime

from matching import normalize, build_entities, weighted_dl_distance
from integration import SOURCES, get_connection, load_all, flatten

logger = logging.getLogger(__name__)
SRC = {s["name"]: s for s in SOURCES}


def _to_date(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        return datetime.strptime(str(v)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _vocab_fix(values, max_dist=1.5):
    """
    Fix spelling/case noise ('Swfit' -> 'Swift', 'white' -> 'White') without touching
    valid values like 'BMW', 'i20', 'Swift Dzire'.
    A rarer spelling is merged into a more frequent one only if the edit distance is tiny.
    """
    cnt = Counter(v for v in values if v)
    canon = []                      # [(canonical spelling, count)]
    mapping = {}
    for raw, n in cnt.most_common():
        norm = " ".join(str(raw).split())
        target = None
        for c, cn in canon:
            if n < cn and len(norm) >= 4 and \
                    weighted_dl_distance(norm.lower(), c.lower()) <= max_dist:
                target = c
                break
        if target is None:
            target = norm.title() if norm.isalpha() and norm.islower() else norm
            canon.append((target, n))
        mapping[raw] = target
    return mapping


def build_plan():
    tables = load_all()
    rows = flatten(tables)
    entities = build_entities(rows)
    plan, anomalies = [], []

    # 1. Plate noise: rewrite every noisy plate to the canonical (registered) plate
    for e in entities:
        for m in e["members"]:
            if m["plate"] != e["canonical"]:
                s = SRC[m["source"]]
                raw = m["row"][s["plate_col"]]
                plan.append(dict(source=m["source"], table=s["table"], col=s["plate_col"],
                                 old=raw, new=e["canonical"], where_col=s["plate_col"],
                                 where_val=raw, reason="OCR/plate noise -> canonical plate"))
        if not e["registered"]:
            anomalies.append(f"Plate {e['canonical']} is not in registration (unregistered vehicle)")

    # 2. Context noise: make / model / color spelling & case in capture data
    cap = tables["capture"]
    for field in ("vehicle_make", "vehicle_model", "vehicle_color"):
        mapping = _vocab_fix([r.get(field) for r in cap])
        for old, new in mapping.items():
            if old != new:
                plan.append(dict(source="capture", table=SRC["capture"]["table"], col=field,
                                 old=old, new=new, where_col=field, where_val=old,
                                 reason=f"Spelling/case cleanup in {field}"))

    # 3. Logical anomalies
    for r in tables["insurance"]:
        exp, status = _to_date(r.get("policy_expiry")), r.get("insurance_status")
        if exp:
            should = "Expired" if exp < date.today() else "Active"
            if status != should:
                plan.append(dict(source="insurance", table=SRC["insurance"]["table"],
                                 col="insurance_status", old=status, new=should,
                                 where_col="policy_id", where_val=r.get("policy_id"),
                                 reason=f"Status inconsistent with expiry {exp}"))
    reg = {normalize(r.get("registration_number")): r for r in tables["registration"]}
    for r in tables["incident"]:
        p = normalize(r.get("vehicle_ref"))
        if r.get("shredding_status") == "Shredded" and \
                (reg.get(p) or {}).get("registration_status") == "Active":
            anomalies.append(f"{p}: shredded but registration still Active (needs manual review)")
        if r.get("theft_status") == "Stolen" and r.get("recovery_status") == "Recovered":
            anomalies.append(f"{p}: marked Stolen and Recovered at the same time")
    return plan, anomalies


def run(apply=False):
    plan, anomalies = build_plan()
    if apply and plan:
        by_src = {}
        for p in plan:
            by_src.setdefault(p["source"], []).append(p)
        for name, items in by_src.items():
            s = SRC[name]
            conn = get_connection(s["host"], s["db"])
            cur = conn.cursor()
            try:
                for p in items:
                    cur.execute(f"UPDATE {p['table']} SET {p['col']}=%s WHERE {p['where_col']}=%s",
                                (p["new"], p["where_val"]))
                    logger.info(f"CLEANSED {p['table']}.{p['col']}: {p['old']!r} -> {p['new']!r} "
                                f"[{p['reason']}] rows={cur.rowcount}")
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                cur.close()
                conn.close()
    return plan, anomalies
