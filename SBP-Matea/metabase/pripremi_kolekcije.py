# FAZA 7 — Priprema kolekcija za Metabase vizualizaciju.
# Za svaki upit pravi pojednostavljenu kolekciju (ravni podaci) koju Metabase lako crta.
# Pokretanje:  python3 metabase/pripremi_kolekcije.py

from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

# UPIT 1 — broj biznisa po kategoriji (top 15 kategorija)
print("Upit 1...")
db.viz_upit1.drop()
db.business_enriched.aggregate([
    {"$match": {"is_open": 1, "categories": {"$ne": None}, "r_broj_recenzija": {"$gte": 5}}},
    {"$project": {"kategorije": {"$split": ["$categories", ", "]}}},
    {"$unwind": "$kategorije"},
    {"$group": {"_id": "$kategorije", "broj_biznisa": {"$sum": 1}}},
    {"$sort": {"broj_biznisa": -1}},
    {"$limit": 15},
    {"$project": {"_id": 0, "kategorija": "$_id", "broj_biznisa": 1}},
    {"$out": "viz_upit1"}
], allowDiskUse=True)

# UPIT 2 — najbolji mesec po gradu (top 20)
print("Upit 2...")
db.viz_upit2.drop()
db.business_enriched.aggregate([
    {"$match": {"r_broj_recenzija": {"$gte": 5}, "r_mesecni.0": {"$exists": True}}},
    {"$unwind": "$r_mesecni"},
    {"$group": {
        "_id": {"grad": "$city", "mesec": "$r_mesecni.mesec"},
        "suma": {"$sum": {"$multiply": ["$r_mesecni.prosj", "$r_mesecni.broj"]}},
        "broj": {"$sum": "$r_mesecni.broj"}
    }},
    {"$match": {"broj": {"$gte": 50}}},
    {"$project": {"grad": "$_id.grad", "mesec": "$_id.mesec",
                  "prosecna_ocena": {"$round": [{"$divide": ["$suma", "$broj"]}, 3]}}},
    {"$sort": {"grad": 1, "prosecna_ocena": -1}},
    {"$group": {"_id": "$grad", "najbolji_mesec": {"$first": "$mesec"},
                "najbolja_ocena": {"$first": "$prosecna_ocena"}}},
    {"$sort": {"najbolja_ocena": -1}},
    {"$limit": 20},
    {"$project": {"_id": 0, "grad": "$_id", "najbolji_mesec": 1, "najbolja_ocena": 1}},
    {"$out": "viz_upit2"}
], allowDiskUse=True)

# UPIT 3 — Beauty & Spa poboljsanje (top 20)
print("Upit 3...")
db.viz_upit3.drop()
CILJNA = 2021
db.business_enriched.aggregate([
    {"$match": {"is_open": 1, "categories": {"$regex": "Beauty & Spas", "$options": "i"},
                "r_broj_recenzija": {"$gte": 20}, "r_godisnji.0": {"$exists": True}}},
    {"$project": {"name": 1, "city": 1, "ist": "$r_stvarna_ocena",
                  "z": {"$arrayElemAt": [{"$filter": {"input": "$r_godisnji", "as": "g",
                        "cond": {"$eq": ["$$g.godina", CILJNA]}}}, 0]}}},
    {"$match": {"z": {"$ne": None}}},
    {"$project": {"_id": 0, "name": 1, "city": 1,
                  "razlika": {"$round": [{"$subtract": ["$z.prosj", "$ist"]}, 3]}}},
    {"$sort": {"razlika": -1}},
    {"$limit": 20},
    {"$out": "viz_upit3"}
], allowDiskUse=True)

# UPIT 4 — omiljeni grad korisnika
print("Upit 4...")
db.viz_upit4.drop()
aktivni = [u["user_id"] for u in db.user.find(
    {"review_count": {"$gte": 10000}, "useful": {"$gte": 15000}}, {"user_id": 1})]
db.review.aggregate([
    {"$match": {"user_id": {"$in": aktivni}}},
    {"$lookup": {"from": "business_enriched", "localField": "business_id",
                 "foreignField": "business_id", "as": "biz"}},
    {"$unwind": "$biz"},
    {"$group": {"_id": {"u": "$user_id", "c": "$biz.city"},
                "ocena": {"$avg": "$stars"}, "broj": {"$sum": 1}}},
    {"$sort": {"_id.u": 1, "ocena": -1}},
    {"$group": {"_id": "$_id.u", "omiljeni_grad": {"$first": "$_id.c"},
                "ocena": {"$first": "$ocena"}, "broj_gradova": {"$sum": 1}}},
    {"$match": {"broj_gradova": {"$gt": 10}}},
    {"$project": {"_id": 0, "user_id": "$_id", "omiljeni_grad": 1,
                  "najbolja_ocena": {"$round": ["$ocena", 2]}, "broj_gradova": 1}},
    {"$out": "viz_upit4"}
], allowDiskUse=True)

# UPIT 5 — nocni izlazak: broj biznisa po gradu i danu (top 30)
print("Upit 5...")
db.viz_upit5.drop()
db.business_enriched.aggregate([
    {"$match": {"is_open": 1, "hours": {"$ne": None}, "categories": {"$ne": None},
                "r_broj_recenzija": {"$gte": 20}}},
    {"$project": {"city": 1, "dani": {"$objectToArray": "$hours"}}},
    {"$unwind": "$dani"},
    {"$match": {"dani.v": {"$regex": "-23:0$|-(0|1|2|3):0$"}}},
    {"$group": {"_id": {"grad": "$city", "dan": "$dani.k"}, "broj_biznisa": {"$sum": 1}}},
    {"$sort": {"broj_biznisa": -1}},
    {"$limit": 30},
    {"$project": {"_id": 0, "grad": "$_id.grad", "dan": "$_id.dan", "broj_biznisa": 1}},
    {"$out": "viz_upit5"}
], allowDiskUse=True)

print("\nGotovo! Napravljene kolekcije: viz_upit1 .. viz_upit5")
for i in range(1, 6):
    print(f"  viz_upit{i}: {db[f'viz_upit{i}'].count_documents({})} redova")