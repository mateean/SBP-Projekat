# UPIT 3 (v1, neoptimizovan) — Beauty & Spas biznisi cija se prosecna ocena
# najvise popravila u 2021. godini u odnosu na celokupnu istoriju.
# Krece od business, pa radi $lookup u review bez indeksa na business_id -> sporo.

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

CILJNA_GODINA = "2021"

start = time.time()

pipeline = [
    {"$match": {
        "categories": {"$regex": "Beauty & Spas", "$options": "i"},
        "is_open": 1,
        "review_count": {"$gte": 20}
    }},
    {"$lookup": {
        "from": "review",
        "let": {"biz_id": "$business_id"},
        "pipeline": [
            {"$match": {"$expr": {"$eq": ["$business_id", "$$biz_id"]}}},
            {"$project": {"stars": 1, "date": 1}}
        ],
        "as": "sve_recenzije"
    }},
    {"$project": {
        "name": 1,
        "city": 1,
        "istorijski_prosek": "$stars",
        "prosek_ciljne_godine": {
            "$avg": {
                "$map": {
                    "input": {
                        "$filter": {
                            "input": "$sve_recenzije",
                            "cond": {"$eq": [{"$substr": ["$$this.date", 0, 4]}, CILJNA_GODINA]}
                        }
                    },
                    "as": "r",
                    "in": "$$r.stars"
                }
            }
        }
    }},
    {"$match": {"prosek_ciljne_godine": {"$ne": None}}},
    {"$project": {
        "name": 1,
        "city": 1,
        "istorijski_prosek": 1,
        "prosek_ciljne_godine": 1,
        "razlika_u_oceni": {"$subtract": ["$prosek_ciljne_godine", "$istorijski_prosek"]}
    }},
    {"$sort": {"razlika_u_oceni": -1}},
    {"$limit": 20}
]

result = list(db.business.aggregate(pipeline, allowDiskUse=True))

trajanje = (time.time() - start) * 1000

print(f"=== UPIT 3 (v1) — Beauty & Spa poboljsanje u {CILJNA_GODINA}. ===")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj rezultata: {len(result)}")
for r in result[:5]:
    print(json.dumps(r, indent=2, default=str, ensure_ascii=False))