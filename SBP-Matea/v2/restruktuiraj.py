# FAZA 4 (deo 2) — Restrukturiranje seme (materijalizovana kolekcija business_enriched)
# Computed + Bucketing + Denormalizacija.
# Ukljucuje i mesecne agregate (r_mesecni) za Upit 2 - sezona posete.
#
# Pokretanje (nakon create_indexes.py):  python3 v2/restruktuiraj.py

import time
from pymongo import MongoClient, ASCENDING

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

ukupno_start = time.time()

# === KORAK 1: godisnji agregati po biznisu ===
print("KORAK 1: agregacija review kolekcije (7M dokumenata)...")
start = time.time()

review_pipeline = [
    {"$project": {
        "_id": 0, "business_id": 1, "stars": 1,
        "godina": {"$toInt": {"$substr": ["$date", 0, 4]}}
    }},
    {"$group": {
        "_id": {"business_id": "$business_id", "godina": "$godina"},
        "prosj_god": {"$avg": "$stars"},
        "broj_god": {"$sum": 1},
        "stars": {"$push": "$stars"}
    }},
    {"$group": {
        "_id": "$_id.business_id",
        "godisnji": {"$push": {
            "godina": "$_id.godina",
            "prosj": {"$round": ["$prosj_god", 3]},
            "broj": "$broj_god"
        }},
        "sve_zvezdice": {"$push": "$stars"},
        "ukupno_recenzija": {"$sum": "$broj_god"},
        "suma_ocena": {"$sum": {"$multiply": ["$prosj_god", "$broj_god"]}}
    }},
    {"$project": {
        "_id": 1, "godisnji": 1,
        "broj_recenzija": "$ukupno_recenzija",
        "stvarna_ocena": {"$cond": [
            {"$gt": ["$ukupno_recenzija", 0]},
            {"$divide": ["$suma_ocena", "$ukupno_recenzija"]},
            None
        ]},
        "ravne_zvezdice": {"$reduce": {
            "input": "$sve_zvezdice", "initialValue": [],
            "in": {"$concatArrays": ["$$value", "$$this"]}
        }}
    }},
    {"$project": {
        "_id": 1, "godisnji": 1, "broj_recenzija": 1, "stvarna_ocena": 1,
        "broj_5": {"$size": {"$filter": {"input": "$ravne_zvezdice", "as": "s", "cond": {"$eq": ["$$s", 5]}}}},
        "broj_1": {"$size": {"$filter": {"input": "$ravne_zvezdice", "as": "s", "cond": {"$eq": ["$$s", 1]}}}}
    }}
]

review_agg = {}
count = 0
for doc in db.review.aggregate(review_pipeline, allowDiskUse=True):
    review_agg[doc["_id"]] = doc
    count += 1
    if count % 20000 == 0:
        print(f"  ...obradeno {count} biznisa")
print(f"  -> Gotovo za {time.time()-start:.1f}s — {len(review_agg)} biznisa\n")

# === KORAK 1b: mesecni agregati po biznisu (za Upit 2 - sezona posete) ===
print("KORAK 1b: mesecni agregati (7M dokumenata)...")
start = time.time()

mesec_pipeline = [
    {"$project": {
        "_id": 0, "business_id": 1, "stars": 1,
        "mesec": {"$toInt": {"$substr": ["$date", 5, 2]}}
    }},
    {"$group": {
        "_id": {"business_id": "$business_id", "mesec": "$mesec"},
        "prosj_mesec": {"$avg": "$stars"},
        "broj_mesec": {"$sum": 1}
    }},
    {"$group": {
        "_id": "$_id.business_id",
        "mesecni": {"$push": {
            "mesec": "$_id.mesec",
            "prosj": {"$round": ["$prosj_mesec", 3]},
            "broj": "$broj_mesec"
        }}
    }}
]

mesec_agg = {}
for doc in db.review.aggregate(mesec_pipeline, allowDiskUse=True):
    mesec_agg[doc["_id"]] = doc["mesecni"]
print(f"  -> Gotovo za {time.time()-start:.1f}s — {len(mesec_agg)} biznisa\n")

# === KORAK 2: napravi business_enriched ===
print("KORAK 2: pravljenje business_enriched kolekcije...")
start = time.time()
db.business_enriched.drop()

batch = []
ubaceno = 0
for b in db.business.find({}):
    bid = b["business_id"]
    ra = review_agg.get(bid)
    if ra:
        b["r_stvarna_ocena"] = ra["stvarna_ocena"]
        b["r_broj_recenzija"] = ra["broj_recenzija"]
        b["r_godisnji"] = ra["godisnji"]
        b["r_broj_5"] = ra["broj_5"]
        b["r_broj_1"] = ra["broj_1"]
        n = ra["broj_recenzija"]
        if n and n > 0:
            b["r_udio_5"] = round(ra["broj_5"] / n, 3)
    else:
        b["r_stvarna_ocena"] = b.get("stars")
        b["r_broj_recenzija"] = 0
        b["r_godisnji"] = []

    b["r_mesecni"] = mesec_agg.get(bid, [])

    batch.append(b)
    if len(batch) >= 1000:
        db.business_enriched.insert_many(batch)
        ubaceno += len(batch)
        batch = []
        if ubaceno % 20000 == 0:
            print(f"  ...ubaceno {ubaceno} biznisa")
if batch:
    db.business_enriched.insert_many(batch)
    ubaceno += len(batch)
print(f"  -> Gotovo za {time.time()-start:.1f}s — ubaceno {ubaceno} biznisa\n")

# === KORAK 3: indeksi na business_enriched ===
print("KORAK 3: indeksi na business_enriched...")
start = time.time()
db.business_enriched.create_index([("business_id", ASCENDING)], name="ix_be_business_id")
db.business_enriched.create_index([("is_open", ASCENDING), ("categories", ASCENDING)], name="ix_be_open_cat")
db.business_enriched.create_index([("city", ASCENDING), ("categories", ASCENDING)], name="ix_be_city_cat")
db.business_enriched.create_index([("r_broj_recenzija", ASCENDING)], name="ix_be_broj_rec")
db.business_enriched.create_index([("r_stvarna_ocena", ASCENDING)], name="ix_be_ocena")
print(f"  -> Gotovo za {time.time()-start:.1f}s\n")

print(f"=== Restrukturiranje gotovo za ukupno {time.time()-ukupno_start:.1f}s ===")
print(f"business_enriched: {db.business_enriched.count_documents({})} dokumenata")
print("Nova r_* polja: r_stvarna_ocena, r_broj_recenzija, r_godisnji, r_mesecni, r_broj_5, r_broj_1, r_udio_5")