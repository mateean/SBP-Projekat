# UPIT 4 — Sta moji najbolji i najgori konkurenti rade drugacije?
# Uloga: Vlasnik biznisa / Analiticar
# Pitanje: Za restorane u odabranim velikim gradovima, uporedi atribute i radno vrijeme
# TOP 10 (po stvarnoj ocjeni iz recenzija) vs LOSIH 10.

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

# Velike gradove biramo
veliki_gradovi = ["Philadelphia", "Tucson", "Tampa", "Indianapolis", "Nashville",
                  "New Orleans", "Reno", "Saint Louis", "Edmonton", "Santa Barbara"]

# KORAK 1: stvarna ocjena i broj recenzija po biznisu iz cijele review kolekcije
review_agg = list(db.review.aggregate([
    {"$group": {
        "_id": "$business_id",
        "stvarna_ocjena": {"$avg": "$stars"},
        "broj_recenzija": {"$sum": 1},
        "prosj_useful": {"$avg": "$useful"}
    }},
    {"$match": {"broj_recenzija": {"$gte": 50}}}  # samo biznisi sa dovoljno glasova
], allowDiskUse=True))
review_map = {r["_id"]: r for r in review_agg}
print(f"  → {len(review_map)} biznisa sa >=50 recenzija")

# KORAK 2: izvuci restorane iz odabranih gradova
restorani = list(db.business.find({
    "is_open": 1,
    "city": {"$in": veliki_gradovi},
    "categories": {"$regex": "Restaurants"},
    "attributes": {"$ne": None}
}))
print(f"  → {len(restorani)} restorana")

# KORAK 3: spoji i grupisi po gradu, sortiraj po stvarnoj ocjeni
def parse_bool(v):
    if v is None: return None
    if isinstance(v, bool): return v
    s = str(v).strip().lower()
    if s == "true": return True
    if s == "false": return False
    return None

def parse_wifi(v):
    if not v: return "unknown"
    s = str(v).lower()
    if "free" in s: return "free"
    if "paid" in s: return "paid"
    if "no" in s or "none" in s: return "no"
    return "unknown"

def hours_late_friday(h):
    """Da li biznis radi posle 22h petkom?"""
    if not h or not isinstance(h, dict): return None
    fri = h.get("Friday")
    if not fri or "-" not in fri: return None
    try:
        end = fri.split("-")[1].strip()
        hour = int(end.split(":")[0])
        return hour >= 22 or hour <= 6  # 22h, 23h, ili posle ponoci (0-6)
    except:
        return None

enriched_by_city = {}
for r in restorani:
    rs = review_map.get(r.get("business_id"))
    if not rs:
        continue
    attrs = r.get("attributes") or {}
    enriched_by_city.setdefault(r["city"], []).append({
        "name": r["name"],
        "stvarna_ocjena": rs["stvarna_ocjena"],
        "broj_recenzija": rs["broj_recenzija"],
        "prosj_useful": rs["prosj_useful"],
        "wifi": parse_wifi(attrs.get("WiFi")),
        "reservations": parse_bool(attrs.get("RestaurantsReservations")),
        "delivery": parse_bool(attrs.get("RestaurantsDelivery")),
        "takeout": parse_bool(attrs.get("RestaurantsTakeOut")),
        "outdoor": parse_bool(attrs.get("OutdoorSeating")),
        "good_for_groups": parse_bool(attrs.get("RestaurantsGoodForGroups")),
        "kids": parse_bool(attrs.get("GoodForKids")),
        "tv": parse_bool(attrs.get("HasTV")),
        "alcohol": attrs.get("Alcohol"),
        "price_range": attrs.get("RestaurantsPriceRange2"),
        "late_friday": hours_late_friday(r.get("hours"))
    })

# KORAK 4: za svaki grad uporedi TOP 10 vs DNO 10
def pct_true(lista, polje):
    """Procenat biznisa gdje je polje True."""
    relevantni = [x for x in lista if x[polje] is not None]
    if not relevantni: return None
    return round(sum(1 for x in relevantni if x[polje] is True) / len(relevantni) * 100, 1)

def pct_val(lista, polje, vrijednost):
    """Procenat biznisa gdje polje ima tacno tu vrijednost."""
    relevantni = [x for x in lista if x[polje] is not None]
    if not relevantni: return None
    return round(sum(1 for x in relevantni if x[polje] == vrijednost) / len(relevantni) * 100, 1)

def prosj_polje(lista, polje):
    rel = [x for x in lista if x[polje] is not None]
    if not rel: return None
    try:
        return round(sum(float(x[polje]) for x in rel) / len(rel), 2)
    except:
        return None

rezultati_po_gradu = []
for grad, lista in enriched_by_city.items():
    if len(lista) < 25:  # treba dovoljno restorana da TOP 10 vs DNO 10 ima smisla
        continue
    lista.sort(key=lambda x: x["stvarna_ocjena"], reverse=True)
    top10 = lista[:10]
    dno10 = lista[-10:]

    def profil(grupa):
        return {
            "prosj_ocjena": round(sum(x["stvarna_ocjena"] for x in grupa) / 10, 2),
            "prosj_broj_recenzija": round(sum(x["broj_recenzija"] for x in grupa) / 10, 1),
            "wifi_free_pct": pct_val(grupa, "wifi", "free"),
            "ima_rezervacije_pct": pct_true(grupa, "reservations"),
            "ima_delivery_pct": pct_true(grupa, "delivery"),
            "ima_takeout_pct": pct_true(grupa, "takeout"),
            "outdoor_pct": pct_true(grupa, "outdoor"),
            "dobar_za_grupe_pct": pct_true(grupa, "good_for_groups"),
            "dobar_za_djecu_pct": pct_true(grupa, "kids"),
            "ima_tv_pct": pct_true(grupa, "tv"),
            "radi_kasno_petak_pct": pct_true(grupa, "late_friday"),
            "prosj_price_range": prosj_polje(grupa, "price_range")
        }

    rezultati_po_gradu.append({
        "grad": grad,
        "ukupno_restorana": len(lista),
        "TOP10": profil(top10),
        "DNO10": profil(dno10),
        "top10_imena": [x["name"] for x in top10],
        "dno10_imena": [x["name"] for x in dno10]
    })

trajanje = (time.time() - start) * 1000

print(f"\nUpit4- TOP 10 vs LOSIH 10 restorana po gradu")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj analiziranih gradova: {len(rezultati_po_gradu)}")
print(f"\nRezultati po gradu:\n")
for r in rezultati_po_gradu:
    print(json.dumps(r, indent=2, default=str))
    print("-" * 80)