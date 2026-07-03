# UPIT 2 (v1, neoptimizovan) — U kom mesecu je najbolje posetiti odredjeni grad.
# Za svaki grad i mesec racuna prosecnu ocenu recenzija; izdvaja mesec sa najboljom
# ocenom (turisticka sezona zadovoljstva).
# Krece od review (7M), parsira mesec iz datuma, grupise po (grad, mesec) -> sporo.

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

pipeline = [
    {"$project": {
        "_id": 0,
        "business_id": 1,
        "stars": 1,
        "mesec": {"$toInt": {"$substr": ["$date", 5, 2]}}
    }},
    # spoji grad biznisa (bez indeksa = sporo)
    {"$lookup": {
        "from": "business",
        "localField": "business_id",
        "foreignField": "business_id",
        "as": "biz"
    }},
    {"$unwind": "$biz"},
    {"$group": {
        "_id": {"grad": "$biz.city", "mesec": "$mesec"},
        "prosecna_ocena": {"$avg": "$stars"},
        "broj_recenzija": {"$sum": 1}
    }},
    {"$match": {"broj_recenzija": {"$gte": 50}}},
    # poredaj tako da najbolji mesec bude prvi u svakom gradu
    {"$sort": {"_id.grad": 1, "prosecna_ocena": -1}},
    {"$group": {
        "_id": "$_id.grad",
        "meseci": {"$push": {
            "mesec": "$_id.mesec",
            "prosecna_ocena": {"$round": ["$prosecna_ocena", 3]},
            "broj_recenzija": "$broj_recenzija"
        }},
        "najbolji_mesec": {"$first": "$_id.mesec"},
        "najbolja_ocena": {"$first": "$prosecna_ocena"}
    }},
    {"$project": {
        "_id": 0,
        "grad": "$_id",
        "najbolji_mesec": 1,
        "najbolja_ocena": {"$round": ["$najbolja_ocena", 3]},
        "meseci": 1
    }},
    {"$sort": {"najbolja_ocena": -1}},
    {"$limit": 20}
]

result = list(db.review.aggregate(pipeline, allowDiskUse=True))

trajanje = (time.time() - start) * 1000

print("=== UPIT 2 (v1) — Najbolji mesec za posetu po gradu ===")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj gradova: {len(result)}")
for r in result[:10]:
    print(json.dumps({
        "grad": r["grad"],
        "najbolji_mesec": r["najbolji_mesec"],
        "najbolja_ocena": r["najbolja_ocena"]
    }, indent=2, default=str, ensure_ascii=False))