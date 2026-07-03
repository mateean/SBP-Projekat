# UPIT 5 (v2, optimizovan) — Preporuke za nocni izlazak.
# Optimizacija: indeks ix_be_open_cat filtrira otvorene biznise sa kategorijama,
# a filter na r_broj_recenzija >= 20 smanjuje skup PRE skupog dvostrukog $unwind.

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

pipeline = [
    {"$match": {
        "is_open": 1,
        "hours": {"$ne": None},
        "categories": {"$ne": None},
        "r_broj_recenzija": {"$gte": 20}
    }},
    {"$project": {
        "_id": 0,
        "city": 1,
        "name": 1,
        "ocena": "$r_stvarna_ocena",
        "kategorije": {"$split": ["$categories", ", "]},
        "dani": {"$objectToArray": "$hours"}
    }},
    {"$unwind": "$dani"},
    {"$match": {"dani.v": {"$regex": "-23:0$|-(0|1|2|3):0$"}}},
    {"$unwind": "$kategorije"},
    {"$sort": {"city": 1, "dani.k": 1, "kategorije": 1, "ocena": -1, "name": 1}},
    {"$group": {
        "_id": {"city": "$city", "dan": "$dani.k", "kategorija": "$kategorije"},
        "broj_biznisa": {"$sum": 1},
        "prosecna_ocena": {"$avg": "$ocena"},
        "biznisi": {"$push": {"name": "$name", "ocena": {"$round": ["$ocena", 2]}}}
    }},
    {"$sort": {"_id.city": 1, "_id.dan": 1, "broj_biznisa": -1, "prosecna_ocena": -1}},
    {"$group": {
        "_id": {"city": "$_id.city", "dan": "$_id.dan"},
        "kategorije": {"$push": {
            "kategorija": "$_id.kategorija",
            "broj_biznisa": "$broj_biznisa",
            "prosecna_ocena": {"$round": ["$prosecna_ocena", 2]},
            "top_biznisi": {"$slice": ["$biznisi", 3]}
        }}
    }},
    {"$project": {
        "_id": 0,
        "grad": "$_id.city",
        "dan": "$_id.dan",
        "top3_kategorije": {"$slice": ["$kategorije", 3]}
    }},
    {"$sort": {"grad": 1, "dan": 1}}
]

result = list(db.business_enriched.aggregate(pipeline, allowDiskUse=True))

trajanje = (time.time() - start) * 1000

print("=== UPIT 5 (v2) — Preporuke za nocni izlazak ===")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj grupa (grad+dan): {len(result)}")
print("Prvih 10 grupa:")
for r in result[:10]:
    print(json.dumps(r, indent=2, default=str, ensure_ascii=False))