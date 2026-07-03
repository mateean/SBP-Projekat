# UPIT 3 v2 — Trajektorija zadovoljstva kupaca (OPTIMIZOVANO)
# Optimizacije:
#   1. Bucketing pattern: r_godisnji niz u business_enriched (vec ima sve godine)
#   2. r_recent_avg, r_older_avg, r_pad_u_recent predhodno izracunati
#   3. Indeks ix_be_broj_rec ubrzava filter na broj recenzija
# Eliminisan dvostruki $group nad 7M recenzija!

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()


pipeline = [
    # Filtriranje koristi indeks ix_be_broj_rec
    {"$match": {
        "r_broj_recenzija": {"$gte": 100},
        "r_recent_broj": {"$gte": 20},
        "r_older_broj": {"$gte": 20},
        "r_recent_avg": {"$ne": None},
        "r_older_avg": {"$ne": None},
        "r_pad_u_recent": {"$gte": 0.5}
    }},
    {"$project": {
        "_id": 0,
        "name": 1,
        "city": 1,
        "categories": 1,
        "is_open": 1,
        "ukupno_recenzija": "$r_broj_recenzija",
        "broj_older": "$r_older_broj",
        "broj_recent": "$r_recent_broj",
        "prosj_older": {"$round": ["$r_older_avg", 3]},
        "prosj_recent": {"$round": ["$r_recent_avg", 3]},
        "pad": {"$round": ["$r_pad_u_recent", 3]}
    }},
    {"$sort": {"pad": -1}},
    {"$limit": 30}
]

result = list(db.business_enriched.aggregate(pipeline))

trajanje = (time.time() - start) * 1000

print(f"UPIT 3 v2 — Trajektorija zadovoljstva ")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj biznisa u padu: {len(result)}")
print(f"\nTop 10 biznisa sa najvecim padom ocjene:")
for r in result[:10]:
    print(json.dumps(r, indent=2, default=str))