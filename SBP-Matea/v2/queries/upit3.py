# UPIT 3 (v2, optimizovan) — Beauty & Spa: najvece poboljsanje u ciljnoj godini.
# Koristi business_enriched i Bucketing Pattern: godisnji agregati su vec u nizu
# r_godisnji = [{godina, prosj, broj}, ...], a istorijski prosek je r_stvarna_ocena.
# Nema prolaska kroz 7M recenzija ni $lookup-a -> pipeline pada na par faza.

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

CILJNA_GODINA = 2021
MIN_RECENZIJA_UKUPNO = 20
MIN_RECENZIJA_CILJNA_GODINA = 3

start = time.time()

pipeline = [
    {"$match": {
        "is_open": 1,
        "categories": {"$regex": "Beauty & Spas", "$options": "i"},
        "r_broj_recenzija": {"$gte": MIN_RECENZIJA_UKUPNO},
        "r_godisnji.0": {"$exists": True}
    }},
    {"$project": {
        "_id": 0,
        "name": 1,
        "city": 1,
        "categories": 1,
        "istorijski_prosek": "$r_stvarna_ocena",
        "ukupno_recenzija": "$r_broj_recenzija",
        "ciljni_zapis": {"$arrayElemAt": [{"$filter": {
            "input": "$r_godisnji",
            "as": "g",
            "cond": {"$eq": ["$$g.godina", CILJNA_GODINA]}
        }}, 0]}
    }},
    {"$match": {"ciljni_zapis": {"$ne": None}}},
    {"$match": {"ciljni_zapis.broj": {"$gte": MIN_RECENZIJA_CILJNA_GODINA}}},
    {"$project": {
        "name": 1,
        "city": 1,
        "categories": 1,
        "istorijski_prosek": {"$round": ["$istorijski_prosek", 3]},
        "ciljna_godina": CILJNA_GODINA,
        "prosek_ciljne_godine": {"$round": ["$ciljni_zapis.prosj", 3]},
        "broj_recenzija_ciljne_godine": "$ciljni_zapis.broj",
        "ukupno_recenzija": 1,
        "razlika_u_oceni": {"$round": [
            {"$subtract": ["$ciljni_zapis.prosj", "$istorijski_prosek"]}, 3]}
    }},
    {"$sort": {"razlika_u_oceni": -1, "broj_recenzija_ciljne_godine": -1}},
    {"$limit": 20}
]

result = list(db.business_enriched.aggregate(pipeline, allowDiskUse=True))

trajanje = (time.time() - start) * 1000

print(f"=== UPIT 3 (v2) — Beauty & Spa poboljsanje u {CILJNA_GODINA}. ===")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj rezultata: {len(result)}")
if not result:
    print(f"  ! Nema rezultata za {CILJNA_GODINA}.")
print("Prvih 10 rezultata:")
for r in result[:10]:
    print(json.dumps(r, indent=2, default=str, ensure_ascii=False))