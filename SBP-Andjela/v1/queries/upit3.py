# UPIT 3 — Trajektorija zadovoljstva kupaca kroz vrijeme
# Uloga: Vlasnik biznisa / Analiticar
# Pitanje: Koji biznisi su znacajno pali na ocjeni u zadnje 2 godine
# u odnosu na svoju istoriju? 

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

# Pristup: prolazimo kroz svih 7M recenzija, grupisemo po (business_id, godina),
# pa onda po business_id i racunamo prosjeke za "recent" (2020-2022) vs "older" (sve do 2019).
# Definicija pada: prosjek u recent < prosjek u older - 0.5 zvjezdica.

pipeline = [
    # Faza 1: izdvoji godinu iz date polja 
    {"$project": {
        "_id": 0,
        "business_id": 1,
        "stars": 1,
        "godina": {"$toInt": {"$substr": ["$date", 0, 4]}}
    }},

    # Faza 2: grupisi po {business_id, godina}
    {"$group": {
        "_id": {"business_id": "$business_id", "godina": "$godina"},
        "prosj_god": {"$avg": "$stars"},
        "broj_god": {"$sum": 1}
    }},

    # Faza 3: grupisi po business_id, sakupi godine u niz
    {"$group": {
        "_id": "$_id.business_id",
        "godisnji": {"$push": {
            "godina": "$_id.godina",
            "prosj": "$prosj_god",
            "broj": "$broj_god"
        }},
        "ukupno_recenzija": {"$sum": "$broj_god"}
    }},
    {"$match": {"ukupno_recenzija": {"$gte": 100}}},

    # Faza 4: izracunaj prosjek za recent (2020-2022) vs older (do 2019)
    {"$project": {
        "_id": 1,
        "ukupno_recenzija": 1,
        "recent": {"$filter": {
            "input": "$godisnji",
            "as": "g",
            "cond": {"$gte": ["$$g.godina", 2020]}
        }},
        "older": {"$filter": {
            "input": "$godisnji",
            "as": "g",
            "cond": {"$lt": ["$$g.godina", 2020]}
        }}
    }},

    # Faza 5: aritmetika nad nizovima
    {"$project": {
        "_id": 1,
        "ukupno_recenzija": 1,
        "broj_recent": {"$sum": "$recent.broj"},
        "broj_older": {"$sum": "$older.broj"},
        "prosj_recent": {
            "$cond": [
                {"$gt": [{"$sum": "$recent.broj"}, 0]},
                {"$divide": [
                    {"$sum": {"$map": {"input": "$recent", "as": "g",
                        "in": {"$multiply": ["$$g.prosj", "$$g.broj"]}}}},
                    {"$sum": "$recent.broj"}
                ]},
                None
            ]
        },
        "prosj_older": {
            "$cond": [
                {"$gt": [{"$sum": "$older.broj"}, 0]},
                {"$divide": [
                    {"$sum": {"$map": {"input": "$older", "as": "g",
                        "in": {"$multiply": ["$$g.prosj", "$$g.broj"]}}}},
                    {"$sum": "$older.broj"}
                ]},
                None
            ]
        }
    }},

    # Faza 6: izracunaj pad i filtriraj samo one koji su zaista pali
    {"$match": {
        "prosj_recent": {"$ne": None},
        "prosj_older": {"$ne": None},
        "broj_recent": {"$gte": 20},
        "broj_older": {"$gte": 20}
    }},
    {"$project": {
        "_id": 1,
        "ukupno_recenzija": 1,
        "broj_recent": 1,
        "broj_older": 1,
        "prosj_recent": 1,
        "prosj_older": 1,
        "pad": {"$subtract": ["$prosj_older", "$prosj_recent"]}
    }},
    {"$match": {"pad": {"$gte": 0.5}}},

    # Faza 7: sortiraj po najvecem padu i ogranici
    {"$sort": {"pad": -1}},
    {"$limit": 30}
]

review_results = list(db.review.aggregate(pipeline, allowDiskUse=True))

# spoji sa business kolekcijom da dobijes ime/grad/kategoriju
biz_ids = [r["_id"] for r in review_results]
biz_map = {}
for b in db.business.find({"business_id": {"$in": biz_ids}}, {"_id": 0, "business_id": 1, "name": 1, "city": 1, "categories": 1, "is_open": 1}):
    biz_map[b["business_id"]] = b

# Spoji
final = []
for r in review_results:
    b = biz_map.get(r["_id"])
    if not b:
        continue
    final.append({
        "name": b["name"],
        "city": b["city"],
        "categories": b["categories"],
        "is_open": b["is_open"],
        "ukupno_recenzija": r["ukupno_recenzija"],
        "broj_older": r["broj_older"],
        "broj_recent": r["broj_recent"],
        "prosj_older": round(r["prosj_older"], 3),
        "prosj_recent": round(r["prosj_recent"], 3),
        "pad": round(r["pad"], 3)
    })

trajanje = (time.time() - start) * 1000

print(f"Upit3- Trajektorija zadovoljstva kupaca")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj biznisa u padu: {len(final)}")
print(f"\nTop 10 biznisa sa najvecim padom ocjene:")
for r in final[:10]:
    print(json.dumps(r, indent=2, default=str))