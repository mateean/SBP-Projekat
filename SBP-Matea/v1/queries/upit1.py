# UPIT 1 (v1, neoptimizovan) — Top 3 po gradu i kategoriji
# Krece od review (7M dokumenata), pa spaja na business bez indeksa

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

pipeline = [
    # stvarna prosecna ocena iz recenzija po biznisu
    {"$group": {
        "_id": "$business_id",
        "stvarna_ocena": {"$avg": "$stars"},
        "broj_recenzija": {"$sum": 1}
    }},
    # spoji podatke o biznisu — bez indeksa = sporo
    {"$lookup": {
        "from": "business",
        "localField": "_id",
        "foreignField": "business_id",
        "as": "biz"
    }},
    {"$unwind": "$biz"},
    {"$match": {
        "biz.is_open": 1,
        "biz.categories": {"$ne": None}
    }},
    {"$addFields": {
        "categories_niz": {"$split": ["$biz.categories", ", "]}
    }},
    {"$unwind": "$categories_niz"},
    {"$group": {
        "_id": {"city": "$biz.city", "kategorija": "$categories_niz"},
        "topBiznisi": {
            "$push": {
                "name": "$biz.name",
                "stars": "$stvarna_ocena",
                "review_count": "$broj_recenzija"
            }
        },
        "brojBiznisa": {"$sum": 1},
        "prosecnaOcena": {"$avg": "$stvarna_ocena"}
    }},
    {"$match": {"brojBiznisa": {"$gte": 5}}},
    {"$project": {
        "_id": 0,
        "grad": "$_id.city",
        "kategorija": "$_id.kategorija",
        "brojBiznisa": 1,
        "prosecnaOcena": {"$round": ["$prosecnaOcena", 2]},
        "top3": {"$slice": ["$topBiznisi", 3]}
    }},
    {"$sort": {"grad": 1, "kategorija": 1}}
]

result = list(db.review.aggregate(pipeline, allowDiskUse=True))

trajanje = (time.time() - start) * 1000

print("=== UPIT 1 (v1) — Top 3 po gradu i kategoriji ===")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj grupa: {len(result)}")
for r in result[:3]:
    print(json.dumps(r, indent=2, default=str, ensure_ascii=False))