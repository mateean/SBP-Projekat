# UPIT 2 — Uticaj atributa biznisa na ocjenu i broj recenzija
# Uloga: Vlasnik biznisa / Analiticar
# Pitanje: Da li mi se isplati uvesti WiFi, rezervacije, delivery?
#Upit analizira koliko različiti atributi restorana (WiFi, rezervacije, dostava, 
# cjenovni razred) utiču na prosječnu ocjenu i popularnost biznisa, tako što grupiše 
# restorane po tim atributima i poredi metrike svake grupe.


import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

# KORAK 1: agregacija recenzija po biznisu- pipeline
review_agg = list(db.review.aggregate([
    {"$group": {
        "_id": "$business_id",
        "stvarna_ocjena": {"$avg": "$stars"},
        "broj_recenzija_uzorak": {"$sum": 1},
        "prosj_useful": {"$avg": "$useful"},
        "prosj_funny": {"$avg": "$funny"},
        "prosj_cool": {"$avg": "$cool"},
        "min_stars": {"$min": "$stars"},
        "max_stars": {"$max": "$stars"},
        "broj_5": {"$sum": {"$cond": [{"$eq": ["$stars", 5]}, 1, 0]}},
        "broj_1": {"$sum": {"$cond": [{"$eq": ["$stars", 1]}, 1, 0]}}
    }},
    {"$match": {"broj_recenzija_uzorak": {"$gte": 5}}},
    {"$project": {
        "_id": 1,
        "stvarna_ocjena": 1,
        "broj_recenzija_uzorak": 1,
        "prosj_useful": 1,
        "udio_5": {"$divide": ["$broj_5", "$broj_recenzija_uzorak"]},
        "udio_1": {"$divide": ["$broj_1", "$broj_recenzija_uzorak"]}
    }}
], allowDiskUse=True))
review_map = {r["_id"]: r for r in review_agg}
print(f"  → {len(review_map)} biznisa sa recenzijama")

# KORAK 2: dohvati restorane sa atributima
print("Dohvatam restorane.")
restorani = list(db.business.find({
    "is_open": 1,
    "categories": {"$regex": "Restaurants"},
    "review_count": {"$gte": 10},
    "attributes": {"$ne": None}
}))
print(f"  → {len(restorani)} restorana")

# KORAK 3: spoji i pripremi za grupisanje
enriched = []
for r in restorani:
    rs = review_map.get(r.get("business_id"))
    if not rs:
        continue
    attrs = r.get("attributes") or {}
    enriched.append({
        "stvarna_ocjena": rs["stvarna_ocjena"],
        "broj_recenzija_uzorak": rs["broj_recenzija_uzorak"],
        "prosj_useful": rs["prosj_useful"],
        "udio_5": rs["udio_5"],
        "udio_1": rs["udio_1"],
        "wifi": (attrs.get("WiFi") or "").lower(),
        "reservations": attrs.get("RestaurantsReservations"),
        "delivery": attrs.get("RestaurantsDelivery"),
        "price_range": attrs.get("RestaurantsPriceRange2")
    })

# KORAK 4: agregati po grupama
def agreg(lista):
    if not lista:
        return None
    n = len(lista)
    return {
        "broj_biznisa": n,
        "prosj_ocjena": round(sum(x["stvarna_ocjena"] for x in lista) / n, 3),
        "prosj_broj_recenzija": round(sum(x["broj_recenzija_uzorak"] for x in lista) / n, 1),
        "prosj_udio_5": round(sum(x["udio_5"] for x in lista) / n, 3),
        "prosj_udio_1": round(sum(x["udio_1"] for x in lista) / n, 3),
        "prosj_useful": round(sum(x["prosj_useful"] for x in lista) / n, 3)
    }

rezultat = {
    "wifi_free": agreg([x for x in enriched if "free" in x["wifi"]]),
    "wifi_no": agreg([x for x in enriched if "no" in x["wifi"] or x["wifi"] == ""]),
    "reservations_yes": agreg([x for x in enriched if x["reservations"] == "True"]),
    "reservations_no": agreg([x for x in enriched if x["reservations"] == "False"]),
    "delivery_yes": agreg([x for x in enriched if x["delivery"] == "True"]),
    "delivery_no": agreg([x for x in enriched if x["delivery"] == "False"]),
}

price_groups = {}
for x in enriched:
    pr = x.get("price_range")
    if pr is None:
        continue
    price_groups.setdefault(pr, []).append(x)
rezultat["po_price_range"] = {pr: agreg(lista) for pr, lista in sorted(price_groups.items())}

trajanje = (time.time() - start) * 1000

print(f"\nUpit 2 — Uticaj atributa na uspjeh biznisa")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"\nRezultati:")
print(json.dumps(rezultat, indent=2, default=str))