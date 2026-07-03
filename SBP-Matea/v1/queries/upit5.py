# UPIT 5 (v1, neoptimizovan) — Preporuke za nocni izlazak.
# Za otvorene biznise koji rade do kasno (zatvaraju izmedju 23h i 4h ujutru),
# po gradu i danu naci koje su kategorije najpopularnije (najvise biznisa),
# i top 3 mesta u svakoj.
#
# v1: dvostruki $unwind (dani radnog vremena x kategorije) multiplicira broj
# redova, radi nad citavom business kolekcijom bez ikakvih indeksa.

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

pipeline = [
    {"$match": {
        "is_open": 1,
        "hours": {"$ne": None},
        "categories": {"$ne": None}
    }},
    {"$project": {
        "_id": 0,
        "city": 1,
        "name": 1,
        "ocena": "$stars",
        "kategorije": {"$split": ["$categories", ", "]},
        "dani": {"$objectToArray": "$hours"}
    }},
    {"$unwind": "$dani"},
    # zatvaraju izmedju 23:00 i 04:00 (radi do kasno = nocni izlazak)
    {"$match": {"dani.v": {"$regex": "-23:0$|-(0|1|2|3):0$"}}},
    {"$unwind": "$kategorije"},
    {"$sort": {"city": 1, "dani.k": 1, "kategorije": 1, "ocena": -1, "name": 1}},
    # broj biznisa i top 3 po (grad, dan, kategorija)
    {"$group": {
        "_id": {"city": "$city", "dan": "$dani.k", "kategorija": "$kategorije"},
        "broj_biznisa": {"$sum": 1},
        "prosecna_ocena": {"$avg": "$ocena"},
        "biznisi": {"$push": {"name": "$name", "ocena": "$ocena"}}
    }},
    # unutar (grad, dan) poredaj kategorije po popularnosti (broj biznisa)
    {"$sort": {"_id.city": 1, "_id.dan": 1, "broj_biznisa": -1, "prosecna_ocena": -1}},
    {"$group": {
        "_id": {"city": "$_id.city", "dan": "$_id.dan"},
        "kategorije": {"$push": {
            "kategorija": "$_id.kategorija",
            "broj_biznisa": "$broj_biznisa",
            "prosecna_ocena": {"$round": ["$prosecna_ocena", 2]},
            "top_biznisi": {"$slice": ["$biznisi", 3]}
        }}
    }},
    {"$project": {
        "_id": 0,
        "grad": "$_id.city",
        "dan": "$_id.dan",
        "top3_kategorije": {"$slice": ["$kategorije", 3]}
    }},
    {"$sort": {"grad": 1, "dan": 1}}
]

result = list(db.business.aggregate(pipeline, allowDiskUse=True))

trajanje = (time.time() - start) * 1000

print("=== UPIT 5 (v1) — Preporuke za nocni izlazak ===")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj grupa (grad+dan): {len(result)}")
print("Prvih 10 grupa:")
for r in result[:10]:
    print(json.dumps(r, indent=2, default=str, ensure_ascii=False))