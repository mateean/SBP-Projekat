# UPIT 4 (v1, neoptimizovan) — Korisnici koji su posetili vise od 10 gradova;
# za svakog naci grad koji su prosecno NAJVISE ocenili (omiljena destinacija).
# Usko grlo: dvostruki $lookup (user->review->business) bez indeksa.

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

pipeline = [
    {"$match": {
        "review_count": {"$gte": 10000},
        "useful": {"$gte": 15000}
    }},
    {"$lookup": {
        "from": "review",
        "let": {"uid": "$user_id"},
        "pipeline": [
            {"$match": {"$expr": {"$eq": ["$user_id", "$$uid"]}}},
            {"$project": {"business_id": 1, "stars": 1}}
        ],
        "as": "korisnikove_recenzije"
    }},
    {"$unwind": "$korisnikove_recenzije"},
    {"$lookup": {
        "from": "business",
        "let": {"bid": "$korisnikove_recenzije.business_id"},
        "pipeline": [
            {"$match": {"$expr": {"$eq": ["$business_id", "$$bid"]}}},
            {"$project": {"city": 1}}
        ],
        "as": "podaci_o_biznisu"
    }},
    {"$unwind": "$podaci_o_biznisu"},
    {"$group": {
        "_id": {"user_id": "$user_id", "name": "$name", "city": "$podaci_o_biznisu.city"},
        "prosecna_ocena_grada": {"$avg": "$korisnikove_recenzije.stars"},
        "broj_recenzija": {"$sum": 1}
    }},
    {"$sort": {"_id.user_id": 1, "prosecna_ocena_grada": -1, "broj_recenzija": -1}},
    {"$group": {
        "_id": {"user_id": "$_id.user_id", "name": "$_id.name"},
        "gradovi": {"$push": {
            "grad": "$_id.city",
            "prosecna_ocena_grada": {"$round": ["$prosecna_ocena_grada", 2]},
            "broj_recenzija": "$broj_recenzija"
        }},
        "broj_gradova": {"$sum": 1},
        "omiljeni_grad": {"$first": "$_id.city"},
        "najbolja_ocena": {"$first": "$prosecna_ocena_grada"}
    }},
    {"$match": {"broj_gradova": {"$gt": 10}}},
    {"$project": {
        "_id": 0,
        "ime_korisnika": "$_id.name",
        "broj_gradova": 1,
        "omiljeni_grad": 1,
        "najbolja_ocena": {"$round": ["$najbolja_ocena", 2]},
        "gradovi": 1
    }},
    {"$sort": {"broj_gradova": -1, "najbolja_ocena": -1}}
]

result = list(db.user.aggregate(pipeline, allowDiskUse=True))

trajanje = (time.time() - start) * 1000

print("=== UPIT 4 (v1) — Korisnici u >10 gradova i omiljena destinacija ===")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj korisnika: {len(result)}")
for r in result[:5]:
    print(json.dumps({
        "ime_korisnika": r["ime_korisnika"],
        "broj_gradova": r["broj_gradova"],
        "omiljeni_grad": r["omiljeni_grad"],
        "najbolja_ocena": r["najbolja_ocena"]
    }, indent=2, default=str, ensure_ascii=False))