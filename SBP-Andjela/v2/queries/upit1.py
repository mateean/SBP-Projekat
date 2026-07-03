# UPIT 1 v2 — Benchmark biznisa (OPTIMIZOVAN sa indeksima)
# Uloga: Vlasnik biznisa / Analiticar
# Optimizacije u odnosu na v1:
#   1. Indeks ix_rs_business_id ubrzava $group po business_id u review_sample
#   2. Indeks ix_business_id ubrzava $lookup ka business kolekciji
#   3. Indeks ix_open_cat ubrzava $match na is_open + categories

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

pipeline = [
    # Faza 1: agregiraj recenzije po biznisu (KORISTI ix_rs_business_id)
    {"$group": {
        "_id": "$business_id",
        "stvarna_ocjena": {"$avg": "$stars"},
        "broj_recenzija": {"$sum": 1},
        "prosj_useful": {"$avg": "$useful"}
    }},
    {"$match": {"broj_recenzija": {"$gte": 50}}},

    # Faza 2: SPOJI sa business (KORISTI ix_business_id - dramatican ubrzaj)
    {"$lookup": {
        "from": "business",
        "localField": "_id",
        "foreignField": "business_id",
        "as": "biz"
    }},
    {"$unwind": "$biz"},
    {"$match": {"biz.is_open": 1, "biz.categories": {"$ne": None}}},

    # Faza 3: rasporedi kategorije
    {"$unwind": "$biz.categories"},

    # Faza 4: grupisi po {grad, kategorija}
    {"$group": {
        "_id": {"city": "$biz.city", "category": "$biz.categories"},
        "avg_group_stars": {"$avg": "$stvarna_ocjena"},
        "avg_group_useful": {"$avg": "$prosj_useful"},
        "total_in_group": {"$sum": 1},
        "biznisi": {"$push": {
            "business_id": "$_id",
            "name": "$biz.name",
            "stvarna_ocjena": "$stvarna_ocjena",
            "broj_recenzija": "$broj_recenzija",
            "prosj_useful": "$prosj_useful"
        }}
    }},
    {"$match": {"total_in_group": {"$gte": 5}}},

    # Faza 5: rasporedi pojedinacne i racunaj odstupanje
    {"$unwind": "$biznisi"},
    {"$project": {
        "_id": 0,
        "city": "$_id.city",
        "category": "$_id.category",
        "name": "$biznisi.name",
        "stvarna_ocjena": "$biznisi.stvarna_ocjena",
        "broj_recenzija": "$biznisi.broj_recenzija",
        "avg_group_stars": 1,
        "odstupanje": {"$subtract": ["$biznisi.stvarna_ocjena", "$avg_group_stars"]}
    }},
    {"$match": {"odstupanje": {"$gt": 0.3}}},

    # Faza 6: sortiraj i ogranici
    {"$sort": {"odstupanje": -1, "broj_recenzija": -1}},
    {"$limit": 20}
]

result = list(db.review_sample.aggregate(pipeline, allowDiskUse=True))

trajanje = (time.time() - start) * 1000

print(f"UPIT 1 v2 — Benchmark biznisa (optimizovano) ")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj rezultata: {len(result)}")
print(f"\nPrvih 5 rezultata:")
for r in result[:5]:
    print(json.dumps(r, indent=2, default=str))
