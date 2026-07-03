# UPIT 2 (v2, optimizovan) — U kom mesecu je najbolje posetiti odredjeni grad.
# Koristi business_enriched i r_mesecni (Bucketing): mesecni agregati su vec
# izracunati po biznisu, pa nema prolaska kroz 7M recenzija ni $lookup-a.

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

pipeline = [
    {"$match": {
        "r_broj_recenzija": {"$gte": 5},
        "r_mesecni.0": {"$exists": True}
    }},
    # razbij mesecne agregate po biznisu
    {"$unwind": "$r_mesecni"},
    # saberi po (grad, mesec) preko svih biznisa u gradu
    {"$group": {
        "_id": {"grad": "$city", "mesec": "$r_mesecni.mesec"},
        # ponderisana suma ocena (prosek * broj) i ukupan broj recenzija
        "suma": {"$sum": {"$multiply": ["$r_mesecni.prosj", "$r_mesecni.broj"]}},
        "broj_recenzija": {"$sum": "$r_mesecni.broj"}
    }},
    {"$match": {"broj_recenzija": {"$gte": 50}}},
    {"$project": {
        "grad": "$_id.grad",
        "mesec": "$_id.mesec",
        "prosecna_ocena": {"$divide": ["$suma", "$broj_recenzija"]},
        "broj_recenzija": 1
    }},
    {"$sort": {"grad": 1, "prosecna_ocena": -1}},
    {"$group": {
        "_id": "$grad",
        "meseci": {"$push": {
            "mesec": "$mesec",
            "prosecna_ocena": {"$round": ["$prosecna_ocena", 3]},
            "broj_recenzija": "$broj_recenzija"
        }},
        "najbolji_mesec": {"$first": "$mesec"},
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

result = list(db.business_enriched.aggregate(pipeline, allowDiskUse=True))

trajanje = (time.time() - start) * 1000

print("=== UPIT 2 (v2) — Najbolji mesec za posetu po gradu ===")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj gradova: {len(result)}")
for r in result[:10]:
    print(json.dumps({
        "grad": r["grad"],
        "najbolji_mesec": r["najbolji_mesec"],
        "najbolja_ocena": r["najbolja_ocena"]
    }, indent=2, default=str, ensure_ascii=False))