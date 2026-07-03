# UPIT 2 v2 — Uticaj atributa na ocjenu i broj recenzija 
# Optimizacije:
#   1. Polazi od business_enriched (r_* polja vec izracunata)
#   2. Indeks ix_be_open_cat ubrzava filter
#   3. $facet za paralelne agregate (SA i BEZ atributa)

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

pipeline = [
    # Faza 1: samo aktivni restorani sa stvarnim agregatima (KORISTI ix_be_open_cat)
    {"$match": {
        "is_open": 1,
        "categories": {"$regex": "Restaurants"},
        "review_count": {"$gte": 10},
        "attributes": {"$ne": None},
        "r_broj_recenzija": {"$gte": 5}
    }},

    # Faza 2: izvuci atribute koje analiziramo i racunaj udio_1 (ostalo je vec u r_*)
    {"$project": {
        "_id": 0,
        "stvarna_ocjena": "$r_stvarna_ocjena",
        "broj_recenzija_uzorak": "$r_broj_recenzija",
        "prosj_useful": "$r_prosj_useful",
        "udio_5": "$r_udio_5",
        "udio_1": {"$cond": [
            {"$gt": ["$r_broj_recenzija", 0]},
            {"$divide": ["$r_broj_1", "$r_broj_recenzija"]},
            0
        ]},
        # Klasifikuj atribute u zasebna polja za grupisanje
        "wifi_kategorija": {"$cond": [
            {"$regexMatch": {"input": {"$ifNull": ["$attributes.WiFi", ""]}, "regex": "free", "options": "i"}},
            "free",
            {"$cond": [
                {"$regexMatch": {"input": {"$ifNull": ["$attributes.WiFi", ""]}, "regex": "no|none", "options": "i"}},
                "no",
                "other"
            ]}
        ]},
        "reservations": "$attributes.RestaurantsReservations",
        "delivery": "$attributes.RestaurantsDelivery",
        "price_range": "$attributes.RestaurantsPriceRange2"
    }},

    # Faza 3: $facet — paralelne agregate za sve dimenzije odjednom
    {"$facet": {
        "wifi_free": [
            {"$match": {"wifi_kategorija": "free"}},
            {"$group": {
                "_id": None,
                "broj_biznisa": {"$sum": 1},
                "prosj_ocjena": {"$avg": "$stvarna_ocjena"},
                "prosj_broj_recenzija": {"$avg": "$broj_recenzija_uzorak"},
                "prosj_udio_5": {"$avg": "$udio_5"},
                "prosj_udio_1": {"$avg": "$udio_1"},
                "prosj_useful": {"$avg": "$prosj_useful"}
            }}
        ],
        "wifi_no": [
            {"$match": {"wifi_kategorija": "no"}},
            {"$group": {
                "_id": None,
                "broj_biznisa": {"$sum": 1},
                "prosj_ocjena": {"$avg": "$stvarna_ocjena"},
                "prosj_broj_recenzija": {"$avg": "$broj_recenzija_uzorak"},
                "prosj_udio_5": {"$avg": "$udio_5"},
                "prosj_udio_1": {"$avg": "$udio_1"},
                "prosj_useful": {"$avg": "$prosj_useful"}
            }}
        ],
        "reservations_yes": [
            {"$match": {"reservations": "True"}},
            {"$group": {
                "_id": None,
                "broj_biznisa": {"$sum": 1},
                "prosj_ocjena": {"$avg": "$stvarna_ocjena"},
                "prosj_broj_recenzija": {"$avg": "$broj_recenzija_uzorak"},
                "prosj_udio_5": {"$avg": "$udio_5"},
                "prosj_udio_1": {"$avg": "$udio_1"},
                "prosj_useful": {"$avg": "$prosj_useful"}
            }}
        ],
        "reservations_no": [
            {"$match": {"reservations": "False"}},
            {"$group": {
                "_id": None,
                "broj_biznisa": {"$sum": 1},
                "prosj_ocjena": {"$avg": "$stvarna_ocjena"},
                "prosj_broj_recenzija": {"$avg": "$broj_recenzija_uzorak"},
                "prosj_udio_5": {"$avg": "$udio_5"},
                "prosj_udio_1": {"$avg": "$udio_1"},
                "prosj_useful": {"$avg": "$prosj_useful"}
            }}
        ],
        "delivery_yes": [
            {"$match": {"delivery": "True"}},
            {"$group": {
                "_id": None,
                "broj_biznisa": {"$sum": 1},
                "prosj_ocjena": {"$avg": "$stvarna_ocjena"},
                "prosj_broj_recenzija": {"$avg": "$broj_recenzija_uzorak"},
                "prosj_udio_5": {"$avg": "$udio_5"},
                "prosj_udio_1": {"$avg": "$udio_1"},
                "prosj_useful": {"$avg": "$prosj_useful"}
            }}
        ],
        "delivery_no": [
            {"$match": {"delivery": "False"}},
            {"$group": {
                "_id": None,
                "broj_biznisa": {"$sum": 1},
                "prosj_ocjena": {"$avg": "$stvarna_ocjena"},
                "prosj_broj_recenzija": {"$avg": "$broj_recenzija_uzorak"},
                "prosj_udio_5": {"$avg": "$udio_5"},
                "prosj_udio_1": {"$avg": "$udio_1"},
                "prosj_useful": {"$avg": "$prosj_useful"}
            }}
        ],
        "po_price_range": [
            {"$match": {"price_range": {"$ne": None}}},
            {"$group": {
                "_id": "$price_range",
                "broj_biznisa": {"$sum": 1},
                "prosj_ocjena": {"$avg": "$stvarna_ocjena"},
                "prosj_broj_recenzija": {"$avg": "$broj_recenzija_uzorak"},
                "prosj_udio_5": {"$avg": "$udio_5"},
                "prosj_udio_1": {"$avg": "$udio_1"},
                "prosj_useful": {"$avg": "$prosj_useful"}
            }},
            {"$sort": {"_id": 1}}
        ]
    }}
]

result = list(db.business_enriched.aggregate(pipeline, allowDiskUse=True))

trajanje = (time.time() - start) * 1000

print(f"UPIT 2 v2 — Uticaj atributa")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"\nRezultati:")
print(json.dumps(result[0], indent=2, default=str))