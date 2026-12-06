import os
import logging
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

from matching import normalize, build_entities, rank_entities
from phase3_context import fetch_related_context

logger = logging.getLogger(__name__)

THRESHOLD = 0.75
AMBIGUITY_GAP = 0.03
MAX_SUBS = 1
CANDIDATE_LIMIT = 500
ALWAYS_FULL_SCAN = False
CLOSEST_SHOWN = 10

# One entry per original source database.
SOURCES = [
    dict(
        name="capture",
        host=os.getenv("CAPTURE_DB_HOST", "localhost"),
        db="vehicle_capture_db",
        table="vehicle_capture",
        plate_col="plate_number"
    ),
    dict(
        name="registration",
        host="localhost",
        db="registration_info_db",
        table="registration_info",
        plate_col="registration_number"
    ),
    dict(
        name="insurance",
        host=os.getenv("INSURANCE_DB_HOST", "localhost"),
        db="insurance_db",
        table="policy_records",
        plate_col="vehicle_registration"
    ),
    dict(
        name="incident",
        host=os.getenv("INCIDENT_DB_HOST", "localhost"),
        db="theft_shredding_db",
        table="vehicle_incidents",
        plate_col="vehicle_ref"
    ),
    dict(
        name="ministry",
        host="localhost",
        db="ministry_reporting_db",
        table="ministry_reports",
        plate_col="vehicle_number"
    ),
]

# OCR-confusable characters.
FOLD = {
    "O": "0", "D": "0", "Q": "0",
    "I": "1", "L": "1",
    "B": "8", "S": "5",
    "Z": "2", "G": "6",
    "C": "6", "A": "4",
    "T": "7", "V": "U",
    "N": "M", "F": "E"
}


def get_connection(host, database):
    logger.info(f"Connecting to {database} at {host}")

    if host == "localhost":
        password = os.getenv("LOCAL_DB_PASSWORD")

        if not password:
            raise ValueError("LOCAL_DB_PASSWORD is not set")

        return mysql.connector.connect(
            host=host,
            user="root",
            password=password,
            database=database
        )

    password = os.getenv("REMOTE_DB_PASSWORD")

    if not password:
        raise ValueError("REMOTE_DB_PASSWORD is not set")

    return mysql.connector.connect(
        host=host,
        user="integration_user",
        password=password,
        database=database
    )


# ------------------------------------------------------------------
# OCR FOLDING AND DATABASE SHORTLISTING
# ------------------------------------------------------------------

def fold(plate):
    return "".join(FOLD.get(c, c) for c in normalize(plate))


def _folded_sql(col):
    """Apply OCR folding to a stored vehicle number inside MySQL."""

    expr = (
        f"UPPER(REPLACE(REPLACE(REPLACE(`{col}`, ' ', ''), '-', ''), '.', ''))"
    )

    for a, b in FOLD.items():
        expr = f"REPLACE({expr}, '{a}', '{b}')"

    return expr


def candidate_clause(plate):
    """
    SQL condition that retrieves likely OCR-matching plates:

    1. Same length with at most MAX_SUBS substitutions.
    2. Adjacent characters swapped.
    3. One character missing in stored plate.
    4. One extra character in stored plate.
    """

    f = fold(plate)
    L = len(f)

    if L == 0:
        return None, []

    mism = " + ".join(
        f"(SUBSTRING(_f, {i + 1}, 1) <> %s)"
        for i in range(L)
    )

    conds = [
        f"(CHAR_LENGTH(_f) = %s AND ({mism}) <= {MAX_SUBS})"
    ]

    params = [L] + list(f)

    if L > 1:
        swaps = {
            f[:i] + f[i + 1] + f[i] + f[i + 2:]
            for i in range(L - 1)
        }

        dels = {
            f[:i] + f[i + 1:]
            for i in range(L)
        }

        both = sorted(swaps | dels)

        conds.append(
            f"_f IN ({', '.join(['%s'] * len(both))})"
        )

        params += both

    ins = sorted({
        f[:i] + "_" + f[i:]
        for i in range(L + 1)
    })

    conds.append(
        "(" + " OR ".join(["_f LIKE %s"] * len(ins)) + ")"
    )

    params += ins

    return " OR ".join(conds), params


def fetch_candidates(plates):
    """
    Fetch only shortlisted records from the five original databases.
    """

    plates = [
        p for p in dict.fromkeys(normalize(x) for x in plates) if p
    ]

    tables = {
        s["name"]: []
        for s in SOURCES
    }

    for s in SOURCES:

        clauses = []
        params = []

        for p in plates:
            c, pr = candidate_clause(p)

            if c:
                clauses.append(f"({c})")
                params += pr

        if not clauses:
            continue

        sql = (
            f"SELECT * FROM "
            f"(SELECT t.*, {_folded_sql(s['plate_col'])} AS _f "
            f"FROM {s['table']} t) x "
            f"WHERE {' OR '.join(clauses)} "
            f"LIMIT {CANDIDATE_LIMIT}"
        )

        conn = get_connection(s["host"], s["db"])

        try:
            cur = conn.cursor(dictionary=True)

            try:
                cur.execute(sql, params)
                rows = cur.fetchall()

            finally:
                cur.close()

        finally:
            conn.close()

        for r in rows:
            r.pop("_f", None)

        tables[s["name"]] = rows

        logger.info(
            f"Shortlist from {s['name']}: "
            f"{len(rows)} row(s) near {plates}"
        )

    return tables, {
        k: len(v)
        for k, v in tables.items()
    }


def load_all():
    """
    Load complete tables.
    Used only for fallback scoring and cleansing.
    """

    tables = {}

    for s in SOURCES:

        conn = get_connection(s["host"], s["db"])

        try:
            cur = conn.cursor(dictionary=True)

            try:
                cur.execute(f"SELECT * FROM {s['table']}")
                tables[s["name"]] = cur.fetchall()

            finally:
                cur.close()

        finally:
            conn.close()

        logger.info(
            f"Loaded {len(tables[s['name']])} rows from {s['name']}"
        )

    return tables


# ------------------------------------------------------------------
# ENTITY CONTEXT
# ------------------------------------------------------------------

def _ctx(source, row):

    if source != "capture":
        return {}

    return {
        "make": row.get("vehicle_make"),
        "model": row.get("vehicle_model"),
        "color": row.get("vehicle_color")
    }


def flatten(tables):

    plate_col = {
        s["name"]: s["plate_col"]
        for s in SOURCES
    }

    rows = []

    for name, data in tables.items():

        for r in data:

            p = normalize(r.get(plate_col[name]))

            if p:
                rows.append({
                    "plate": p,
                    "source": name,
                    "row": r,
                    "ctx": _ctx(name, r)
                })

    return rows


def _summary(ranked, n=None):

    out = []

    for m in ranked[:n]:

        e = m["entity"]

        out.append({
            "plate": e["canonical"],
            "registered": e["registered"],
            "plate_score": round(m["plate_score"] * 100, 1),
            "ctx_score": (
                None
                if m["ctx_score"] is None
                else round(m["ctx_score"] * 100, 1)
            ),
            "score": round(m["score"] * 100, 1),
            "sources": sorted({
                x["source"]
                for x in e["members"]
            })
        })

    return out


def _full_scan(q, context):

    """Compare the searched plate against all records."""

    tables = load_all()

    entities = build_entities(flatten(tables))

    return (
        {k: len(v) for k, v in tables.items()},
        rank_entities(q, entities, context, 0.0)
    )


# ------------------------------------------------------------------
# PHASE 3: FK-BASED CONTEXT DISCOVERY
# ------------------------------------------------------------------

def discover_phase3_context(members, canonical_plate):
    """
    Retrieve additional records through FK-PK relationships
    from the five expanded Phase 3 database copies.

    Original federated matching remains unchanged.
    """

    try:

        context = fetch_related_context(
            members,
            SOURCES,
            get_connection
        )

        total_related = sum(
            item["total_related_records"]
            for item in context.values()
        )

        logger.info(
            "Phase 3 FK context discovery successful for %s: "
            "%d related records",
            canonical_plate,
            total_related
        )

        return context, "SUCCESS"

    except Exception as e:

        logger.exception(
            "Phase 3 context discovery failed for %s",
            canonical_plate
        )

        # Existing vehicle search must continue even if
        # an expanded Phase 3 database is temporarily unavailable.

        return {}, f"FAILED: {e}"


# ------------------------------------------------------------------
# MAIN FEDERATED VEHICLE SEARCH
# ------------------------------------------------------------------

def get_vehicle_data(vehicle_number, context=None, threshold=THRESHOLD):
    """
    Search for a possibly noisy vehicle registration number.

    Workflow:

    1. OCR normalization.
    2. Shortlist search across five original databases.
    3. Fuzzy entity matching.
    4. Canonical plate resolution.
    5. Ambiguity detection.
    6. Full-scan fallback when required.
    7. Phase 3 FK-based context discovery.
    """

    q = normalize(vehicle_number)

    logger.info(
        f"Integration started for: {vehicle_number} ctx={context}"
    )

    full_scan = ALWAYS_FULL_SCAN

    # --------------------------------------------------------------
    # ROUND 1: SHORTLIST SEARCH
    # --------------------------------------------------------------

    if full_scan:

        counts, all_ranked = _full_scan(q, context)
        entities = None

    else:

        tables, counts = fetch_candidates([q])

        entities = build_entities(flatten(tables))

        all_ranked = rank_entities(
            q,
            entities,
            context,
            0.0
        )

        ranked = [
            m for m in all_ranked
            if m["score"] >= threshold
        ]

        # ----------------------------------------------------------
        # ROUND 2: RE-QUERY WITH CANONICAL PLATE
        # ----------------------------------------------------------

        if (
            ranked
            and ranked[0]["entity"]["canonical"] != q
        ):

            tables, counts = fetch_candidates([
                q,
                ranked[0]["entity"]["canonical"]
            ])

            entities = build_entities(flatten(tables))

            all_ranked = rank_entities(
                q,
                entities,
                context,
                0.0
            )

        # ----------------------------------------------------------
        # FALLBACK: FULL TABLE SCORING
        # ----------------------------------------------------------

        elif not ranked:

            logger.info(
                "No shortlist match: falling back to full-table scoring"
            )

            full_scan = True

            counts, all_ranked = _full_scan(q, context)

    # --------------------------------------------------------------
    # FINAL RANKING
    # --------------------------------------------------------------

    ranked = [
        m for m in all_ranked
        if m["score"] >= threshold
    ]

    logger.info(
        f"Rows fetched from databases: {counts} "
        f"(full scan: {full_scan})"
    )

    # --------------------------------------------------------------
    # INITIAL RESULT
    # --------------------------------------------------------------

    result = {
        "vehicle_number": q,

        "capture": None,
        "registration": None,
        "insurance": None,
        "incident": None,
        "ministry": None,

        "matches": [],
        "resolved_plate": None,
        "noisy_variants": [],
        "ambiguous": False,
        "members": [],

        "fetched": counts,
        "full_scan": full_scan,
        "closest": _summary(all_ranked, CLOSEST_SHOWN),

        # Phase 3 fields
        "phase3_context": {},
        "phase3_context_status": "NOT_FETCHED"
    }

    # --------------------------------------------------------------
    # NO MATCH FOUND
    # --------------------------------------------------------------

    if not ranked:

        logger.warning("No approximate match found")

        return result

    # --------------------------------------------------------------
    # AMBIGUITY DETECTION
    # --------------------------------------------------------------

    result["ambiguous"] = (
        len(ranked) > 1
        and (
            ranked[0]["score"] - ranked[1]["score"]
            < AMBIGUITY_GAP
        )
    )

    result["matches"] = _summary(ranked)

    # --------------------------------------------------------------
    # CANONICAL ENTITY RESOLUTION
    # --------------------------------------------------------------

    best = ranked[0]["entity"]

    result["resolved_plate"] = best["canonical"]

    # Preserve existing source-wise primary record selection.
    for src in {
        x["source"]
        for x in best["members"]
    }:

        members = [
            x for x in best["members"]
            if x["source"] == src
        ]

        if src == "ministry":

            members.sort(
                key=lambda x: str(
                    x["row"].get("report_date")
                ),
                reverse=True
            )

        result[src] = members[0]["row"]

    # Preserve all matched parent records.
    # This is important because one vehicle may have multiple
    # capture or incident records.

    result["members"] = [
        dict(
            x,
            noisy=(x["plate"] != best["canonical"])
        )
        for x in best["members"]
    ]

    result["noisy_variants"] = [
        {
            "source": x["source"],
            "recorded": x["plate"]
        }
        for x in best["members"]
        if x["plate"] != best["canonical"]
    ]

    result["vehicle_number"] = best["canonical"]

    # --------------------------------------------------------------
    # PHASE 3 INTEGRATION
    # --------------------------------------------------------------

    phase3_context, phase3_status = discover_phase3_context(
        result["members"],
        best["canonical"]
    )

    result["phase3_context"] = phase3_context
    result["phase3_context_status"] = phase3_status

    # --------------------------------------------------------------
    # LOGGING AND RETURN
    # --------------------------------------------------------------

    logger.info(
        f"Resolved {vehicle_number} -> {best['canonical']} "
        f"(score {ranked[0]['score']:.2f}, "
        f"variants {result['noisy_variants']})"
    )

    return result
