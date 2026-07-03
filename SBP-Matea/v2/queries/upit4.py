# UPIT 4 (v2, optimizovan) — Korisnici koji su posetili vise od 10 gradova;
# za svakog naci grad koji su prosecno NAJVISE ocenili (omiljena destinacija).
# Optimizacija: indeksi ix_u_review_count, ix_r_user_id, ix_be_business_id
# ubrzavaju filter korisnika, lookup recenzija i lookup biznisa.

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

# filter korisnika via indeks ix_u_review_count (IXSCAN)
aktivni = list(db.user.find(
    {"review_count": {"$gte": 10000}, "useful": {"$gte": 15000}},
    {"user_id": 1, "name": 1, "_id": 0}
))
user_ids = [u["user_id"] for u in aktivni]
user_imena = {u["user_id"]: u["name"] for u in aktivni}

pipeline = [
    {"$match": {"user_id": {"$in": user_ids}}},
    {"$lookup": {
        "from": "business_enriched",
        "localField": "business_id",
        "foreignField": "business_id",
        "as": "biz"
    }},
    {"$unwind": "$biz"},
    {"$group": {
        "_id": {"user_id": "$user_id", "city": "$biz.city"},
        "prosecna_ocena_grada": {"$avg": "$stars"},
        "broj_recenzija": {"$sum": 1}
    }},
    {"$sort": {"_id.user_id": 1, "prosecna_ocena_grada": -1, "broj_recenzija": -1}},
    {"$group": {
        "_id": "$_id.user_id",
        "gradovi": {"$push": {
            "grad": "$_id.city",
            "prosecna_ocena_grada": "$prosecna_ocena_grada",
            "broj_recenzija": "$broj_recenzija"
        }},
        "broj_gradova": {"$sum": 1},
        "omiljeni_grad": {"$first": "$_id.city"},
        "najbolja_ocena": {"$first": "$prosecna_ocena_grada"}
    }},
    {"$match": {"broj_gradova": {"$gt": 10}}},
    {"$project": {
        "_id": 0,
        "user_id": "$_id",
        "broj_gradova": 1,
        "omiljeni_grad": 1,
        "najbolja_ocena": {"$round": ["$najbolja_ocena", 2]},
        "gradovi": 1
    }},
    {"$sort": {"broj_gradova": -1, "najbolja_ocena": -1}}
]

result = list(db.review.aggregate(pipeline, allowDiskUse=True))

trajanje = (time.time() - start) * 1000

print("=== UPIT 4 (v2) — Korisnici u >10 gradova i omiljena destinacija ===")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj korisnika: {len(result)}")
for r in result[:5]:
    print(json.dumps({
        "ime_korisnika": user_imena.get(r.get("user_id", ""), r.get("user_id", "")),
        "broj_gradova": r["broj_gradova"],
        "omiljeni_grad": r["omiljeni_grad"],
        "najbolja_ocena": r["najbolja_ocena"]
    }, indent=2, default=str, ensure_ascii=False))