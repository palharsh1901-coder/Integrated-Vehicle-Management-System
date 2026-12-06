"""
matching.py  -  Phase 2: approximate plate matching + entity resolution
------------------------------------------------------------------------
Pure Python (no extra libraries). Combines:
  1. Weighted Damerau-Levenshtein  (OCR-aware edit distance)
  2. Jaro-Winkler                  (prefix-friendly: state/RTO code is usually read right)
  3. Plate-grammar correction      (first 2 chars = letters, last 4 = digits)
  4. Context score                 (make / model / color) for tie-breaking & cleansing
"""
import re
from collections import Counter

# ------------------------------------------------------------------
# 1. OCR confusion table: these substitutions are CHEAP (OCR makes them often)
# ------------------------------------------------------------------
_CONFUSABLE = [
    ("0", "O"), ("0", "D"), ("0", "Q"), ("1", "I"), ("1", "L"),
    ("8", "B"), ("5", "S"), ("2", "Z"), ("6", "G"), ("4", "A"),
    ("7", "T"), ("U", "V"), ("M", "N"), ("E", "F"), ("C", "G"),
]
CONFUSION = {frozenset(p): 0.25 for p in _CONFUSABLE}

TO_DIGIT = {"O": "0", "D": "0", "Q": "0", "I": "1", "L": "1", "B": "8",
            "S": "5", "Z": "2", "G": "6", "A": "4", "T": "7"}
TO_ALPHA = {"0": "O", "1": "I", "8": "B", "5": "S", "2": "Z", "6": "G",
            "4": "A", "7": "T"}

# Final score = PLATE_W * plate_similarity + CONTEXT_W * context_similarity
PLATE_W, CONTEXT_W = 0.75, 0.25


def normalize(plate):
    """Upper-case, drop spaces / hyphens / dots."""
    return re.sub(r"[^A-Z0-9]", "", str(plate or "").upper())


def _sub_cost(a, b):
    return 0.0 if a == b else CONFUSION.get(frozenset((a, b)), 1.0)


# ------------------------------------------------------------------
# 2. Algorithms
# ------------------------------------------------------------------
def weighted_dl_distance(a, b):
    """Damerau-Levenshtein; OCR-confusable substitutions cost 0.25, transposition 0.8."""
    la, lb = len(a), len(b)
    d = [[0.0] * (lb + 1) for _ in range(la + 1)]
    for i in range(la + 1):
        d[i][0] = float(i)
    for j in range(lb + 1):
        d[0][j] = float(j)
    for i in range(1, la + 1):
        for j in range(1, lb + 1):
            d[i][j] = min(
                d[i - 1][j] + 1.0,                                   # delete
                d[i][j - 1] + 1.0,                                   # insert
                d[i - 1][j - 1] + _sub_cost(a[i - 1], b[j - 1]),     # substitute
            )
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 0.8)        # transpose
    return d[la][lb]


def wdl_similarity(a, b):
    m = max(len(a), len(b))
    return 0.0 if m == 0 else max(0.0, 1.0 - weighted_dl_distance(a, b) / m)


def jaro(a, b):
    if a == b:
        return 1.0
    la, lb = len(a), len(b)
    if not la or not lb:
        return 0.0
    rng = max(max(la, lb) // 2 - 1, 0)
    ma, mb = [False] * la, [False] * lb
    matches = 0
    for i in range(la):
        for j in range(max(0, i - rng), min(lb, i + rng + 1)):
            if not mb[j] and a[i] == b[j]:
                ma[i] = mb[j] = True
                matches += 1
                break
    if not matches:
        return 0.0
    t, k = 0, 0
    for i in range(la):
        if ma[i]:
            while not mb[k]:
                k += 1
            if a[i] != b[k]:
                t += 1
            k += 1
    t /= 2
    return (matches / la + matches / lb + (matches - t) / matches) / 3


def jaro_winkler(a, b, p=0.1):
    j = jaro(a, b)
    prefix = 0
    for x, y in zip(a[:4], b[:4]):
        if x != y:
            break
        prefix += 1
    return j + prefix * p * (1 - j)


def pattern_fix(plate):
    """
    Indian plate grammar: 2 letters (state) + middle (RTO / series) + 4 digits.
    Middle part is NOT forced (Delhi has RTO like '8C'). Only the fixed ends are corrected.
    """
    p = normalize(plate)
    if not 8 <= len(p) <= 11:
        return p
    chars = list(p)
    for i in (0, 1):
        chars[i] = TO_ALPHA.get(chars[i], chars[i])
    for i in range(len(p) - 4, len(p)):
        chars[i] = TO_DIGIT.get(chars[i], chars[i])
    return "".join(chars)


def plate_similarity(a, b):
    """Best of raw and grammar-corrected comparison; 0.65 weighted-DL + 0.35 Jaro-Winkler."""
    a, b = normalize(a), normalize(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0

    def base(x, y):
        return 0.65 * wdl_similarity(x, y) + 0.35 * jaro_winkler(x, y)

    return max(base(a, b), base(pattern_fix(a), b), base(a, pattern_fix(b)))


# ------------------------------------------------------------------
# 3. Context (make / model / color)
# ------------------------------------------------------------------
def _text_sim(a, b):
    a, b = str(a).strip().lower(), str(b).strip().lower()
    return 1.0 if a == b else jaro_winkler(a, b)


def context_similarity(c1, c2):
    """Average similarity over fields present on BOTH sides. None if nothing to compare."""
    if not c1 or not c2:
        return None
    scores = [_text_sim(c1[k], c2[k]) for k in ("make", "model", "color")
              if c1.get(k) and c2.get(k)]
    return sum(scores) / len(scores) if scores else None


def combine(plate_sim, ctx_sim):
    if ctx_sim is None:
        return plate_sim
    return PLATE_W * plate_sim + CONTEXT_W * ctx_sim


# ------------------------------------------------------------------
# 4. Entity resolution: group noisy records under a canonical plate
# ------------------------------------------------------------------
def build_entities(rows, authority="registration", threshold=0.80):
    """
    rows: [{"plate": str, "source": str, "row": dict, "ctx": {make,model,color}}]
    The authority source (registration) defines real vehicles. Every other
    record is attached to the best authority plate (exact first, then fuzzy +
    context). Records near no authority plate form their own 'unregistered' entity.
    """
    entities = {}                       # canonical plate -> entity
    for r in rows:
        if r["source"] == authority:
            entities.setdefault(r["plate"], {"canonical": r["plate"], "members": [],
                                             "ctx": {}, "registered": True})
    pending = []
    for r in rows:                      # pass 1: exact matches
        if r["plate"] in entities:
            entities[r["plate"]]["members"].append(r)
        else:
            pending.append(r)
    for e in entities.values():         # context profile of each real vehicle
        for m in e["members"]:
            if m["ctx"] and any(m["ctx"].values()):
                e["ctx"] = m["ctx"]
                break
    unreg = []
    for r in pending:                   # pass 2: fuzzy attach
        best, best_s = None, 0.0
        for e in entities.values():
            s = combine(plate_similarity(r["plate"], e["canonical"]),
                        context_similarity(r["ctx"], e["ctx"]))
            if s > best_s:
                best, best_s = e, s
        if best is not None and best_s >= threshold:
            best["members"].append(r)
            continue
        for e in unreg:
            if plate_similarity(r["plate"], e["canonical"]) >= 0.9:
                e["members"].append(r)
                break
        else:
            unreg.append({"canonical": r["plate"], "members": [r], "ctx": r["ctx"] or {},
                          "registered": False})
    for e in unreg:                     # majority vote for unregistered group
        e["canonical"] = Counter(m["plate"] for m in e["members"]).most_common(1)[0][0]
    return list(entities.values()) + unreg


def rank_entities(query, entities, query_ctx=None, threshold=0.75):
    """Rank entities against a (noisy) query plate. Works both directions (symmetric)."""
    out = []
    q = normalize(query)
    for e in entities:
        variants = {e["canonical"]} | {m["plate"] for m in e["members"]}
        p_sim = max(plate_similarity(q, v) for v in variants)
        c_sim = context_similarity(query_ctx, e["ctx"])
        score = combine(p_sim, c_sim)
        if score >= threshold:
            out.append({"entity": e, "plate_score": p_sim, "ctx_score": c_sim, "score": score})
    out.sort(key=lambda x: x["score"], reverse=True)
    return out
