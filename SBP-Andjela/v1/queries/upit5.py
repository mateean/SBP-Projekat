# UPIT 5 — Profil rizicnih biznisa: sta razlikuje zatvorene od aktivnih?
# Uloga: Vlasnik biznisa / Analiticar

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

top_kategorije = [
    "Restaurants", "Shopping", "Food", "Home Services",
    "Beauty & Spas", "Health & Medical", "Local Services",
    "Automotive", "Nightlife", "Bars"
]

# prolaz A: opsti profil iz svih recenzija
print("Prolaz A: opsti agregati po biznisu")
review_agg_a = list(db.review.aggregate([
    {"$project": {
        "_id": 0,
        "business_id": 1,
        "stars": 1,
        "useful": 1,
        "godina": {"$toInt": {"$substr": ["$date", 0, 4]}}
    }},
    {"$group": {
        "_id": "$business_id",
        "stvarna_ocjena": {"$avg": "$stars"},
        "broj_recenzija": {"$sum": 1},
        "broj_1_2": {"$sum": {"$cond": [{"$lte": ["$stars", 2]}, 1, 0]}},
        "broj_5": {"$sum": {"$cond": [{"$eq": ["$stars", 5]}, 1, 0]}},
        "prosj_useful": {"$avg": "$useful"},
        "recent_avg": {"$avg": {"$cond": [{"$gte": ["$godina", 2020]}, "$stars", None]}},
        "recent_broj": {"$sum": {"$cond": [{"$gte": ["$godina", 2020]}, 1, 0]}},
        "older_avg": {"$avg": {"$cond": [{"$lt": ["$godina", 2020]}, "$stars", None]}},
        "older_broj": {"$sum": {"$cond": [{"$lt": ["$godina", 2020]}, 1, 0]}}
    }},
    {"$match": {"broj_recenzija": {"$gte": 20}}}
], allowDiskUse=True))
review_map_a = {r["_id"]: r for r in review_agg_a}
print(f"  → {len(review_map_a)} biznisa")

# prolaz B: drugi prolaz kroz 7m recenzija
print("Prolaz B")
review_agg_b = list(db.review.aggregate([
    {"$project": {
        "_id": 0,
        "business_id": 1,
        "stars": 1,
        "duzina_teksta": {"$strLenCP": {"$ifNull": ["$text", ""]}},
        "mjesec": {"$toInt": {"$substr": ["$date", 5, 2]}},
        "dan_u_sedmici_proxy": {"$mod": [{"$toInt": {"$substr": ["$date", 8, 2]}}, 7]}
    }},
    {"$group": {
        "_id": "$business_id",
        "prosj_duzina_recenzije": {"$avg": "$duzina_teksta"},
        "broj_dugacke_recenzije": {"$sum": {"$cond": [{"$gte": ["$duzina_teksta", 500]}, 1, 0]}},
        "broj_kratke_recenzije": {"$sum": {"$cond": [{"$lte": ["$duzina_teksta", 50]}, 1, 0]}},
        "broj_ljeto": {"$sum": {"$cond": [{"$in": ["$mjesec", [6, 7, 8]]}, 1, 0]}},
        "broj_zima": {"$sum": {"$cond": [{"$in": ["$mjesec", [12, 1, 2]]}, 1, 0]}},
        "broj_ljeto_lose": {"$sum": {"$cond": [{"$and": [{"$in": ["$mjesec", [6, 7, 8]]}, {"$lte": ["$stars", 2]}]}, 1, 0]}},
        "broj_zima_lose": {"$sum": {"$cond": [{"$and": [{"$in": ["$mjesec", [12, 1, 2]]}, {"$lte": ["$stars", 2]}]}, 1, 0]}},
        "broj_vikend_proxy": {"$sum": {"$cond": [{"$in": ["$dan_u_sedmici_proxy", [5, 6]]}, 1, 0]}}
    }}
], allowDiskUse=True))
review_map_b = {r["_id"]: r for r in review_agg_b}
print(f"  → {len(review_map_b)} biznisa sa sezonalnim podacima")

# dohvati biznise 
print("Dohvatam biznise...")
biznisi = list(db.business.find({
    "categories": {"$regex": "|".join(top_kategorije)},
    "review_count": {"$gte": 10}
}))
print(f"  → {len(biznisi)} biznisa")

def glavna_kategorija(cats_str):
    if not cats_str: return None
    cats = [c.strip() for c in cats_str.split(",")]
    for k in top_kategorije:
        if k in cats:
            return k
    return None

grupe = {}
for b in biznisi:
    ra = review_map_a.get(b.get("business_id"))
    rb = review_map_b.get(b.get("business_id"))
    if not ra:
        continue
    kat = glavna_kategorija(b.get("categories"))
    if not kat:
        continue
    attrs = b.get("attributes") or {}

    udio_1_2 = ra["broj_1_2"] / ra["broj_recenzija"] if ra["broj_recenzija"] > 0 else 0
    udio_5 = ra["broj_5"] / ra["broj_recenzija"] if ra["broj_recenzija"] > 0 else 0
    pad = None
    if ra.get("older_avg") and ra.get("recent_avg") and ra["recent_broj"] >= 5 and ra["older_broj"] >= 5:
        pad = ra["older_avg"] - ra["recent_avg"]

    udio_lose_ljeto = (rb["broj_ljeto_lose"] / rb["broj_ljeto"]) if rb and rb.get("broj_ljeto", 0) > 0 else None
    udio_lose_zima = (rb["broj_zima_lose"] / rb["broj_zima"]) if rb and rb.get("broj_zima", 0) > 0 else None

    grupe.setdefault((kat, b.get("is_open", 0)), []).append({
        "stvarna_ocjena": ra["stvarna_ocjena"],
        "broj_recenzija": ra["broj_recenzija"],
        "udio_1_2": udio_1_2,
        "udio_5": udio_5,
        "pad_u_recent": pad,
        "prosj_useful": ra["prosj_useful"],
        "prosj_duzina_recenzije": rb.get("prosj_duzina_recenzije") if rb else None,
        "udio_lose_ljeto": udio_lose_ljeto,
        "udio_lose_zima": udio_lose_zima,
        "broj_atributa": len(attrs) if isinstance(attrs, dict) else 0
    })

def profil(lista):
    n = len(lista)
    if n == 0: return None

    def avg(polje, filter_none=True):
        vals = [x[polje] for x in lista if x[polje] is not None]
        return round(sum(vals) / len(vals), 3) if vals else None

    return {
        "broj_biznisa": n,
        "prosj_ocjena": avg("stvarna_ocjena"),
        "prosj_broj_recenzija": round(avg("broj_recenzija"), 1),
        "prosj_udio_1_2": avg("udio_1_2"),
        "prosj_udio_5": avg("udio_5"),
        "prosj_pad_recent": avg("pad_u_recent"),
        "prosj_useful": avg("prosj_useful"),
        "prosj_duzina_recenzije": round(avg("prosj_duzina_recenzije"), 1) if avg("prosj_duzina_recenzije") else None,
        "udio_lose_ljeto": avg("udio_lose_ljeto"),
        "udio_lose_zima": avg("udio_lose_zima"),
        "prosj_broj_atributa": round(avg("broj_atributa"), 1)
    }

rezultati = []
for kat in top_kategorije:
    aktivni = grupe.get((kat, 1), [])
    zatvoreni = grupe.get((kat, 0), [])
    if len(aktivni) < 30 or len(zatvoreni) < 30:
        continue

    a_prof = profil(aktivni)
    z_prof = profil(zatvoreni)

    razlika = {
        "razlika_ocjena": round(a_prof["prosj_ocjena"] - z_prof["prosj_ocjena"], 3),
        "razlika_udio_1_2": round(a_prof["prosj_udio_1_2"] - z_prof["prosj_udio_1_2"], 3),
        "razlika_udio_5": round(a_prof["prosj_udio_5"] - z_prof["prosj_udio_5"], 3),
        "stopa_zatvaranja_pct": round(len(zatvoreni) / (len(aktivni) + len(zatvoreni)) * 100, 1)
    }

    rezultati.append({
        "kategorija": kat,
        "AKTIVNI": a_prof,
        "ZATVORENI": z_prof,
        "RAZLIKA": razlika
    })

rezultati.sort(key=lambda x: x["RAZLIKA"]["stopa_zatvaranja_pct"], reverse=True)

trajanje = (time.time() - start) * 1000

print(f"\nUpit5 — Profil rizicnih biznisa")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj analiziranih kategorija: {len(rezultati)}")
print(f"\nRezultati (sortirani po stopi zatvaranja):\n")
for r in rezultati:
    print(json.dumps(r, indent=2, default=str))
    print("-" * 80)