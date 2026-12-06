"""Offline demo (no database). Run: python test_matching.py"""
from matching import *

reg = ["DL8CAF1234", "DL8CAF1235", "MH12AB3456", "KA01MN7890"]
cap = [("DL8CAF1234", {"make": "Maruti", "model": "Swift", "color": "White"}),
       ("DL8CAF1235", {"make": "Hyundai", "model": "i20", "color": "Red"})]
rows = [{"plate": p, "source": "registration", "row": {}, "ctx": {}} for p in reg]
rows += [{"plate": p, "source": "capture", "row": {}, "ctx": c} for p, c in cap]
rows += [{"plate": "DL8CAFI234", "source": "insurance", "row": {}, "ctx": {}},      # 1 -> I
         {"plate": "MHI2AB3456", "source": "incident", "row": {}, "ctx": {}},       # 1 -> I
         {"plate": "KA01NM7890", "source": "ministry", "row": {}, "ctx": {}}]       # transposition
ents = build_entities(rows)
for e in ents:
    print(e["canonical"], [m["plate"] + "@" + m["source"] for m in e["members"]])

print()
for q, c in [("DL8CAFI234", None), ("DL8CAF123A", None), ("DL8CAF1239", {"color": "Red", "model": "i20"}),
             ("MH12A83456", None), ("ZZ99ZZ9999", None)]:
    r = rank_entities(q, ents, c)
    print(q, "->", [(x["entity"]["canonical"], round(x["score"], 3)) for x in r[:3]])
