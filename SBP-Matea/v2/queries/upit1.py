# UPIT 1 (v2, optimizovan) — Top 3 po gradu i kategoriji.
# Koristi business_enriched: stvarna prosecna ocena (r_stvarna_ocena) i broj recenzija
# (r_broj_recenzija) su vec izracunati -> nema $lookup ni prolaska kroz recenzije.
# Indeks ix_be_open_cat ubrzava pocetni $match.

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

pipeline = [
    {"$match": {
        "is_open": 1,
        "categories": {"$ne": None},
        "r_broj_recenzija": {"$gte": 5}
    }},
    {"$project": {
        "_id": 0,
        "city": 1,
        "name": 1,
        "ocena": "$r_stvarna_ocena",
        "broj_recenzija": "$r_broj_recenzija",
        "kategorije": {"$split": ["$categories", ", "]}
    }},
    {"$unwind": "$kategorije"},
    {"$sort": {
        "city": 1,
        "kategorije": 1,
        "ocena": -1,
        "broj_recenzija": -1,
        "name": 1
    }},
    {"$group": {
        "_id": {"city": "$city", "kategorija": "$kategorije"},
        "broj_biznisa": {"$sum": 1},
        "top_biznisi": {"$push": {
            "name": "$name",
            "ocena": {"$round": ["$ocena", 2]},
            "broj_recenzija": "$broj_recenzija"
        }}
    }},
    {"$match": {"broj_biznisa": {"$gte": 3}}},
    {"$project": {
        "_id": 0,
        "grad": "$_id.city",
        "kategorija": "$_id.kategorija",
        "broj_biznisa": 1,
        "top3": {"$slice": ["$top_biznisi", 3]}
    }},
    {"$sort": {"grad": 1, "kategorija": 1}}
]

result = list(db.business_enriched.aggregate(pipeline, allowDiskUse=True))

trajanje = (time.time() - start) * 1000

print("=== UPIT 1 (v2) — Top 3 po gradu i kategoriji ===")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj grupa: {len(result)}")
print("Prvih 5 grupa:")
for r in result[:5]:
    print(json.dumps(r, indent=2, default=str, ensure_ascii=False))