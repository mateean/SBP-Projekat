# UPIT 4 v2 — TOP 10 vs LOSIH 10 restorana po gradu 
# Pristup: dva paralelna $facet pipeline-a (jedan za TOP, jedan za DNO),
# unutar svakog: $sort + $limit + $group sa $avg za sve atribute.

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

veliki_gradovi = ["Philadelphia", "Tucson", "Tampa", "Indianapolis", "Nashville",
                  "New Orleans", "Reno", "Saint Louis", "Edmonton", "Santa Barbara"]

# Helper: project stage koji izvlaci sve atribute kao 0/1
def projekcija_atributa():
    return {
        "_id": 0,
        "city": 1,
        "name": 1,
        "stvarna_ocjena": "$r_stvarna_ocjena",
        "broj_recenzija": "$r_broj_recenzija",
        "wifi_free": {"$cond": [
            {"$regexMatch": {"input": {"$ifNull": ["$attributes.WiFi", ""]}, "regex": "free", "options": "i"}},
            1, 0
        ]},
        "ima_rezervacije": {"$cond": [{"$eq": ["$attributes.RestaurantsReservations", "True"]}, 1, 0]},
        "ima_delivery": {"$cond": [{"$eq": ["$attributes.RestaurantsDelivery", "True"]}, 1, 0]},
        "ima_takeout": {"$cond": [{"$eq": ["$attributes.RestaurantsTakeOut", "True"]}, 1, 0]},
        "outdoor": {"$cond": [{"$eq": ["$attributes.OutdoorSeating", "True"]}, 1, 0]},
        "dobar_za_grupe": {"$cond": [{"$eq": ["$attributes.RestaurantsGoodForGroups", "True"]}, 1, 0]},
        "dobar_za_djecu": {"$cond": [{"$eq": ["$attributes.GoodForKids", "True"]}, 1, 0]},
        "ima_tv": {"$cond": [{"$eq": ["$attributes.HasTV", "True"]}, 1, 0]},
        "price_range": {"$convert": {"input": "$attributes.RestaurantsPriceRange2", "to": "int", "onError": None, "onNull": None}}
    }

def group_stage(_id_kljuc="$city"):
    return {
        "_id": _id_kljuc,
        "prosj_ocjena": {"$avg": "$stvarna_ocjena"},
        "prosj_broj_recenzija": {"$avg": "$broj_recenzija"},
        "wifi_free_pct": {"$avg": "$wifi_free"},
        "ima_rezervacije_pct": {"$avg": "$ima_rezervacije"},
        "ima_delivery_pct": {"$avg": "$ima_delivery"},
        "ima_takeout_pct": {"$avg": "$ima_takeout"},
        "outdoor_pct": {"$avg": "$outdoor"},
        "dobar_za_grupe_pct": {"$avg": "$dobar_za_grupe"},
        "dobar_za_djecu_pct": {"$avg": "$dobar_za_djecu"},
        "ima_tv_pct": {"$avg": "$ima_tv"},
        "prosj_price_range": {"$avg": "$price_range"},
        "imena": {"$push": "$name"}
    }

# Za svaki grad pokrenemo zaseban pipeline koji daje TOP10 i LOSIH10 profil
rezultati = []

for grad in veliki_gradovi:
    pipeline = [
        # Filter za samo ovaj grad (KORISTI ix_be_city_cat)
        {"$match": {
            "is_open": 1,
            "city": grad,
            "categories": {"$regex": "Restaurants"},
            "attributes": {"$ne": None},
            "r_broj_recenzija": {"$gte": 50}
        }},
        {"$project": projekcija_atributa()},

        # $facet: TOP10 + LOSIH10 paralelno
        {"$facet": {
            "TOP10": [
                {"$sort": {"stvarna_ocjena": -1, "broj_recenzija": -1}},
                {"$limit": 10},
                {"$group": group_stage(None)}
            ],
            "DNO10": [
                {"$sort": {"stvarna_ocjena": 1, "broj_recenzija": 1}},
                {"$limit": 10},
                {"$group": group_stage(None)}
            ],
            "ukupno": [
                {"$count": "broj"}
            ]
        }}
    ]

    res = list(db.business_enriched.aggregate(pipeline, allowDiskUse=True))
    if not res:
        continue
    r = res[0]
    if not r["TOP10"] or not r["DNO10"]:
        continue

    ukupno_restorana = r["ukupno"][0]["broj"] if r["ukupno"] else 0
    if ukupno_restorana < 25:
        continue

    top = r["TOP10"][0]
    dno = r["DNO10"][0]

    # MongoDB vrati udjele kao 0-1, ja trebam procente
    def na_pct(prof):
        for kljuc in ["wifi_free_pct", "ima_rezervacije_pct", "ima_delivery_pct",
                      "ima_takeout_pct", "outdoor_pct", "dobar_za_grupe_pct",
                      "dobar_za_djecu_pct", "ima_tv_pct"]:
            if prof.get(kljuc) is not None:
                prof[kljuc] = round(prof[kljuc] * 100, 1)
        for kljuc in ["prosj_ocjena", "prosj_broj_recenzija", "prosj_price_range"]:
            if prof.get(kljuc) is not None:
                prof[kljuc] = round(prof[kljuc], 2)
        return prof

    rezultati.append({
        "grad": grad,
        "ukupno_restorana": ukupno_restorana,
        "TOP10": na_pct(top),
        "DNO10": na_pct(dno)
    })

trajanje = (time.time() - start) * 1000

print(f"UPIT 4 v2 — TOP10 vs LOSIH10 po gradu")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj gradova: {len(rezultati)}")
print(f"\nRezultati po gradu:")
for r in rezultati:
    print(json.dumps(r, indent=2, default=str))
    print("-" * 80)