# Restruktuiranje seme za v2 — materijalizovana kolekcija business_enriched
#
# Cilj: za svaki biznis predhodno izracunati sve sto upiti 2, 3, 4, 5 traze:
#   - osnovne agregate ocjena/recenzija
#   - polarizaciju (broj 1*, 2*, ..., 5*)
#   - godisnje agregate (bucketing pattern)
#   - sezonalne agregate
#   - prosjek useful/funny/cool
#
# Pattern: Computed Pattern + Embedded Pattern
# Ovim se 7M dokumenata svodi na 150K i upiti postaju obicni find/aggregate.

import time
from pymongo import MongoClient, ASCENDING

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

ukupno_start = time.time()

# KORAK 1: izracunaj kompleksne agregate iz review kolekcije
print("KORAK 1: agregacija review kolekcije (7M dokumenata)...")
print("  Ovo ce potrajati 1-3 minuta. Sacekaj.")
start = time.time()

review_pipeline = [
    {"$project": {
        "_id": 0,
        "business_id": 1,
        "stars": 1,
        "useful": 1,
        "funny": 1,
        "cool": 1,
        "duzina_teksta": {"$strLenCP": {"$ifNull": ["$text", ""]}},
        "godina": {"$toInt": {"$substr": ["$date", 0, 4]}},
        "mjesec": {"$toInt": {"$substr": ["$date", 5, 2]}}
    }},
    # Prvo grupisanje: po (business_id, godina) — za bucketing
    {"$group": {
        "_id": {"business_id": "$business_id", "godina": "$godina"},
        "stars": {"$push": "$stars"},
        "mjeseci": {"$push": "$mjesec"},
        "useful": {"$avg": "$useful"},
        "funny": {"$avg": "$funny"},
        "cool": {"$avg": "$cool"},
        "duzine": {"$push": "$duzina_teksta"}
    }},
    # Drugo grupisanje: sklopi sve godine u jedan dokument po biznisu
    {"$group": {
        "_id": "$_id.business_id",
        "godisnji": {"$push": {
            "godina": "$_id.godina",
            "prosj": {"$avg": "$stars"},
            "broj": {"$size": "$stars"}
        }},
        "ukupno_stars": {"$push": "$stars"},
        "ukupno_mjeseci": {"$push": "$mjeseci"},
        "ukupno_useful": {"$avg": "$useful"},
        "ukupno_funny": {"$avg": "$funny"},
        "ukupno_cool": {"$avg": "$cool"},
        "ukupno_duzine": {"$push": "$duzine"}
    }},
    # Treci korak: izracunaj agregate na nivou biznisa
    {"$project": {
        "_id": 1,
        "godisnji": 1,
        "prosj_useful": "$ukupno_useful",
        "prosj_funny": "$ukupno_funny",
        "prosj_cool": "$ukupno_cool",
        "sve_zvjezdice": {"$reduce": {
            "input": "$ukupno_stars",
            "initialValue": [],
            "in": {"$concatArrays": ["$$value", "$$this"]}
        }},
        "sve_duzine": {"$reduce": {
            "input": "$ukupno_duzine",
            "initialValue": [],
            "in": {"$concatArrays": ["$$value", "$$this"]}
        }}
    }},
    {"$project": {
        "_id": 1,
        "godisnji": 1,
        "prosj_useful": 1,
        "prosj_funny": 1,
        "prosj_cool": 1,
        "broj_recenzija": {"$size": "$sve_zvjezdice"},
        "stvarna_ocjena": {"$avg": "$sve_zvjezdice"},
        "broj_1": {"$size": {"$filter": {"input": "$sve_zvjezdice", "as": "s", "cond": {"$eq": ["$$s", 1]}}}},
        "broj_2": {"$size": {"$filter": {"input": "$sve_zvjezdice", "as": "s", "cond": {"$eq": ["$$s", 2]}}}},
        "broj_3": {"$size": {"$filter": {"input": "$sve_zvjezdice", "as": "s", "cond": {"$eq": ["$$s", 3]}}}},
        "broj_4": {"$size": {"$filter": {"input": "$sve_zvjezdice", "as": "s", "cond": {"$eq": ["$$s", 4]}}}},
        "broj_5": {"$size": {"$filter": {"input": "$sve_zvjezdice", "as": "s", "cond": {"$eq": ["$$s", 5]}}}},
        "prosj_duzina_recenzije": {"$avg": "$sve_duzine"}
    }}
]

review_agg = {}
count = 0
for doc in db.review.aggregate(review_pipeline, allowDiskUse=True):
    review_agg[doc["_id"]] = doc
    count += 1
    if count % 10000 == 0:
        print(f"  ...obradjeno {count} biznisa")

print(f"  → Gotovo za {time.time()-start:.1f}s — {len(review_agg)} biznisa sa agregatima\n")

# KORAK 2: drugi prolaz za sezonalne agregate (Upit 5)
print("KORAK 2: sezonalni agregati (ljeto vs zima)...")
start = time.time()
sez_pipeline = [
    {"$project": {
        "_id": 0,
        "business_id": 1,
        "stars": 1,
        "mjesec": {"$toInt": {"$substr": ["$date", 5, 2]}}
    }},
    {"$group": {
        "_id": "$business_id",
        "broj_ljeto": {"$sum": {"$cond": [{"$in": ["$mjesec", [6, 7, 8]]}, 1, 0]}},
        "broj_zima": {"$sum": {"$cond": [{"$in": ["$mjesec", [12, 1, 2]]}, 1, 0]}},
        "broj_ljeto_lose": {"$sum": {"$cond": [
            {"$and": [{"$in": ["$mjesec", [6, 7, 8]]}, {"$lte": ["$stars", 2]}]}, 1, 0]}},
        "broj_zima_lose": {"$sum": {"$cond": [
            {"$and": [{"$in": ["$mjesec", [12, 1, 2]]}, {"$lte": ["$stars", 2]}]}, 1, 0]}}
    }}
]
sezonalni = {doc["_id"]: doc for doc in db.review.aggregate(sez_pipeline, allowDiskUse=True)}
print(f"  → Gotovo za {time.time()-start:.1f}s\n")

# KORAK 3: trend recent vs older (za Upit 3 i 5)
print("KORAK 3: recent (2020+) vs older agregati...")
start = time.time()
trend_pipeline = [
    {"$project": {
        "_id": 0,
        "business_id": 1,
        "stars": 1,
        "godina": {"$toInt": {"$substr": ["$date", 0, 4]}}
    }},
    {"$group": {
        "_id": "$business_id",
        "recent_avg": {"$avg": {"$cond": [{"$gte": ["$godina", 2020]}, "$stars", None]}},
        "recent_broj": {"$sum": {"$cond": [{"$gte": ["$godina", 2020]}, 1, 0]}},
        "older_avg": {"$avg": {"$cond": [{"$lt": ["$godina", 2020]}, "$stars", None]}},
        "older_broj": {"$sum": {"$cond": [{"$lt": ["$godina", 2020]}, 1, 0]}}
    }}
]
trend = {doc["_id"]: doc for doc in db.review.aggregate(trend_pipeline, allowDiskUse=True)}
print(f"  → Gotovo za {time.time()-start:.1f}s\n")

#KORAK 4: napravi business_enriched kolekciju 
print("KORAK 4: pravljenje business_enriched kolekcije...")
start = time.time()
db.business_enriched.drop()

batch = []
ubaceno = 0
for b in db.business.find({}):
    bid = b["business_id"]
    ra = review_agg.get(bid)
    sa = sezonalni.get(bid)
    ta = trend.get(bid)

    # Pripoji izracunate agregate ako postoje
    if ra:
        b["r_stvarna_ocjena"] = ra["stvarna_ocjena"]
        b["r_broj_recenzija"] = ra["broj_recenzija"]
        b["r_prosj_useful"] = ra["prosj_useful"]
        b["r_prosj_funny"] = ra["prosj_funny"]
        b["r_prosj_cool"] = ra["prosj_cool"]
        b["r_prosj_duzina"] = ra["prosj_duzina_recenzije"]
        b["r_broj_1"] = ra["broj_1"]
        b["r_broj_2"] = ra["broj_2"]
        b["r_broj_3"] = ra["broj_3"]
        b["r_broj_4"] = ra["broj_4"]
        b["r_broj_5"] = ra["broj_5"]
        b["r_godisnji"] = ra["godisnji"]
        # Izracunaj udjele i polarizaciju
        n = ra["broj_recenzija"]
        if n > 0:
            b["r_udio_1_2"] = (ra["broj_1"] + ra["broj_2"]) / n
            b["r_udio_3_4"] = (ra["broj_3"] + ra["broj_4"]) / n
            b["r_udio_5"] = ra["broj_5"] / n
            b["r_indeks_polarizacije"] = b["r_udio_5"] + b["r_udio_1_2"]
    if sa:
        b["r_broj_ljeto"] = sa["broj_ljeto"]
        b["r_broj_zima"] = sa["broj_zima"]
        b["r_broj_ljeto_lose"] = sa["broj_ljeto_lose"]
        b["r_broj_zima_lose"] = sa["broj_zima_lose"]
        if sa["broj_ljeto"] > 0:
            b["r_udio_lose_ljeto"] = sa["broj_ljeto_lose"] / sa["broj_ljeto"]
        if sa["broj_zima"] > 0:
            b["r_udio_lose_zima"] = sa["broj_zima_lose"] / sa["broj_zima"]
    if ta:
        b["r_recent_avg"] = ta["recent_avg"]
        b["r_recent_broj"] = ta["recent_broj"]
        b["r_older_avg"] = ta["older_avg"]
        b["r_older_broj"] = ta["older_broj"]
        if ta["recent_avg"] is not None and ta["older_avg"] is not None:
            b["r_pad_u_recent"] = ta["older_avg"] - ta["recent_avg"]

    # broj atributa (za Upit 5)
    if isinstance(b.get("attributes"), dict):
        b["r_broj_atributa"] = len(b["attributes"])
    else:
        b["r_broj_atributa"] = 0

    batch.append(b)
    if len(batch) >= 1000:
        db.business_enriched.insert_many(batch)
        ubaceno += len(batch)
        batch = []
        if ubaceno % 10000 == 0:
            print(f"  ...ubaceno {ubaceno} biznisa")

if batch:
    db.business_enriched.insert_many(batch)
    ubaceno += len(batch)

print(f"  → Gotovo za {time.time()-start:.1f}s — ubaceno {ubaceno} biznisa\n")

#KORAK 5: indeksi na novu kolekciju 
print("KORAK 5: indeksi na business_enriched...")
start = time.time()
db.business_enriched.create_index([("business_id", ASCENDING)], name="ix_be_business_id")
db.business_enriched.create_index([("is_open", ASCENDING), ("categories", ASCENDING)], name="ix_be_open_cat")
db.business_enriched.create_index([("city", ASCENDING), ("categories", ASCENDING)], name="ix_be_city_cat")
db.business_enriched.create_index([("r_broj_recenzija", ASCENDING)], name="ix_be_broj_rec")
db.business_enriched.create_index([("r_stvarna_ocjena", ASCENDING)], name="ix_be_ocjena")
print(f"  → Gotovo za {time.time()-start:.1f}s\n")

print(f" Restruktuiranje gotovo za ukupno {time.time()-ukupno_start:.1f}s ")
print(f"\nNova kolekcija business_enriched ima {db.business_enriched.count_documents({})} dokumenata")
print("\nSadrzi sva original polja iz business + nova r_* polja:")
print("  r_stvarna_ocjena, r_broj_recenzija, r_prosj_useful, r_prosj_funny, r_prosj_cool")
print("  r_broj_1, r_broj_2, r_broj_3, r_broj_4, r_broj_5")
print("  r_udio_1_2, r_udio_3_4, r_udio_5, r_indeks_polarizacije")
print("  r_godisnji (niz {godina, prosj, broj} po biznisu)")
print("  r_broj_ljeto, r_broj_zima, r_broj_ljeto_lose, r_broj_zima_lose")
print("  r_udio_lose_ljeto, r_udio_lose_zima")
print("  r_recent_avg, r_recent_broj, r_older_avg, r_older_broj, r_pad_u_recent")
print("  r_broj_atributa, r_prosj_duzina")