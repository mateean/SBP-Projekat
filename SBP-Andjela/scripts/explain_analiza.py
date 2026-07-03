#analiza performansi preko MongoDB-ovog explaina 

import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]


def agregiraj_metrike_iz_stages(plan):
    """Aggregate explain vraca metrike po fazi. Saberi sve"""
    total_time = 0
    total_docs = 0
    total_keys = 0
    n_returned = 0
    stages = set()

    def obradi(obj):
        nonlocal total_time, total_docs, total_keys, n_returned

        if isinstance(obj, dict):
            # Aggregate stage moze imati executionTimeMillisEstimate ili executionTimeMillis
            if "executionTimeMillis" in obj and isinstance(obj["executionTimeMillis"], (int, float)):
                total_time = max(total_time, obj["executionTimeMillis"])
            if "executionTimeMillisEstimate" in obj:
                total_time = max(total_time, obj["executionTimeMillisEstimate"])
            if "totalDocsExamined" in obj:
                total_docs = max(total_docs, obj["totalDocsExamined"])
            if "totalKeysExamined" in obj:
                total_keys = max(total_keys, obj["totalKeysExamined"])
            if "nReturned" in obj:
                n_returned = max(n_returned, obj["nReturned"])
            if "stage" in obj and isinstance(obj["stage"], str):
                stages.add(obj["stage"])

            for v in obj.values():
                obradi(v)
        elif isinstance(obj, list):
            for x in obj:
                obradi(x)

    obradi(plan)
    return {
        "executionTimeMillis": total_time,
        "totalDocsExamined": total_docs,
        "totalKeysExamined": total_keys,
        "nReturned": n_returned,
        "stages": sorted(stages),
        "koristio_indeks": "IXSCAN" in stages,
        "full_scan": "COLLSCAN" in stages
    }


def explain_aggregate(kolekcija, pipeline, naziv):
    """Pokreni explain na aggregate pipeline-u."""
    print(f"\n{'='*72}")
    print(f"  {naziv}")
    print('='*72)
    try:
        plan = db.command("explain", {
            "aggregate": kolekcija.name,
            "pipeline": pipeline,
            "cursor": {},
            "allowDiskUse": True
        }, verbosity="executionStats")
        m = agregiraj_metrike_iz_stages(plan)
        print(f"  executionTimeMillis:  {m['executionTimeMillis']} ms")
        print(f"  totalDocsExamined:    {m['totalDocsExamined']:,}")
        print(f"  totalKeysExamined:    {m['totalKeysExamined']:,}")
        print(f"  nReturned:            {m['nReturned']:,}")
        print(f"  stages:               {m['stages']}")
        if m["koristio_indeks"]:
            print(f"  → Koristio IXSCAN (indeks)")
        if m["full_scan"]:
            print(f"  → Koristio COLLSCAN (full scan)")
        return m
    except Exception as e:
        print(f"  GRESKA: {e}")
        return None


# Pipeline definicije
UPIT_1_PIPELINE = [
    {"$group": {"_id": "$business_id", "stvarna_ocjena": {"$avg": "$stars"}, "broj_recenzija": {"$sum": 1}, "prosj_useful": {"$avg": "$useful"}}},
    {"$match": {"broj_recenzija": {"$gte": 50}}},
    {"$lookup": {"from": "business", "localField": "_id", "foreignField": "business_id", "as": "biz"}},
    {"$unwind": "$biz"},
    {"$match": {"biz.is_open": 1, "biz.categories": {"$ne": None}}},
    {"$unwind": "$biz.categories"},
    {"$group": {"_id": {"city": "$biz.city", "category": "$biz.categories"}, "avg_group_stars": {"$avg": "$stvarna_ocjena"}, "total_in_group": {"$sum": 1}, "biznisi": {"$push": {"name": "$biz.name", "stvarna_ocjena": "$stvarna_ocjena", "broj_recenzija": "$broj_recenzija"}}}},
    {"$match": {"total_in_group": {"$gte": 5}}},
    {"$unwind": "$biznisi"},
    {"$project": {"_id": 0, "city": "$_id.city", "category": "$_id.category", "name": "$biznisi.name", "stvarna_ocjena": "$biznisi.stvarna_ocjena", "broj_recenzija": "$biznisi.broj_recenzija", "avg_group_stars": 1, "odstupanje": {"$subtract": ["$biznisi.stvarna_ocjena", "$avg_group_stars"]}}},
    {"$match": {"odstupanje": {"$gt": 0.3}}},
    {"$sort": {"odstupanje": -1, "broj_recenzija": -1}},
    {"$limit": 20}
]

UPIT_2_V2_PIPELINE = [
    {"$match": {"is_open": 1, "categories": {"$regex": "Restaurants"}, "review_count": {"$gte": 10}, "attributes": {"$ne": None}, "r_broj_recenzija": {"$gte": 5}}},
    {"$project": {"_id": 0, "stvarna_ocjena": "$r_stvarna_ocjena", "broj_recenzija_uzorak": "$r_broj_recenzija", "wifi_kategorija": {"$cond": [{"$regexMatch": {"input": {"$ifNull": ["$attributes.WiFi", ""]}, "regex": "free", "options": "i"}}, "free", "other"]}, "price_range": "$attributes.RestaurantsPriceRange2"}},
    {"$facet": {
        "wifi_free": [{"$match": {"wifi_kategorija": "free"}}, {"$group": {"_id": None, "broj_biznisa": {"$sum": 1}, "prosj_ocjena": {"$avg": "$stvarna_ocjena"}}}],
        "po_price_range": [{"$match": {"price_range": {"$ne": None}}}, {"$group": {"_id": "$price_range", "broj_biznisa": {"$sum": 1}, "prosj_ocjena": {"$avg": "$stvarna_ocjena"}}}, {"$sort": {"_id": 1}}]
    }}
]

UPIT_3_V1_PIPELINE = [
    {"$project": {"_id": 0, "business_id": 1, "stars": 1, "godina": {"$toInt": {"$substr": ["$date", 0, 4]}}}},
    {"$group": {"_id": {"business_id": "$business_id", "godina": "$godina"}, "prosj_god": {"$avg": "$stars"}, "broj_god": {"$sum": 1}}},
    {"$group": {"_id": "$_id.business_id", "godisnji": {"$push": {"godina": "$_id.godina", "prosj": "$prosj_god", "broj": "$broj_god"}}, "ukupno_recenzija": {"$sum": "$broj_god"}}},
    {"$match": {"ukupno_recenzija": {"$gte": 100}}},
    {"$sort": {"ukupno_recenzija": -1}},
    {"$limit": 30}
]

UPIT_3_V2_PIPELINE = [
    {"$match": {"r_broj_recenzija": {"$gte": 100}, "r_recent_broj": {"$gte": 20}, "r_older_broj": {"$gte": 20}, "r_pad_u_recent": {"$gte": 0.5}}},
    {"$project": {"_id": 0, "name": 1, "city": 1, "is_open": 1, "ukupno_recenzija": "$r_broj_recenzija", "prosj_older": "$r_older_avg", "prosj_recent": "$r_recent_avg", "pad": "$r_pad_u_recent"}},
    {"$sort": {"pad": -1}},
    {"$limit": 30}
]

UPIT_4_V2_PIPELINE = [
    {"$match": {"is_open": 1, "city": "Philadelphia", "categories": {"$regex": "Restaurants"}, "attributes": {"$ne": None}, "r_broj_recenzija": {"$gte": 50}}},
    {"$project": {"_id": 0, "name": 1, "stvarna_ocjena": "$r_stvarna_ocjena", "broj_recenzija": "$r_broj_recenzija"}},
    {"$facet": {
        "TOP10": [{"$sort": {"stvarna_ocjena": -1, "broj_recenzija": -1}}, {"$limit": 10}, {"$group": {"_id": None, "prosj_ocjena": {"$avg": "$stvarna_ocjena"}}}],
        "DNO10": [{"$sort": {"stvarna_ocjena": 1, "broj_recenzija": 1}}, {"$limit": 10}, {"$group": {"_id": None, "prosj_ocjena": {"$avg": "$stvarna_ocjena"}}}]
    }}
]

UPIT_5_V2_PIPELINE = [
    {"$match": {"categories": {"$regex": "Restaurants|Shopping|Food"}, "review_count": {"$gte": 10}, "r_broj_recenzija": {"$gte": 20}}},
    {"$project": {"_id": 0, "is_open": 1, "kategorija": "Restaurants", "r_stvarna_ocjena": 1, "r_broj_recenzija": 1}},
    {"$group": {"_id": {"kategorija": "$kategorija", "is_open": "$is_open"}, "broj_biznisa": {"$sum": 1}, "prosj_ocjena": {"$avg": "$r_stvarna_ocjena"}}},
    {"$sort": {"_id.kategorija": 1}}
]


# POKRENI EXPLAIN ANALIZU
print("\n" + "#"*72)
print("# EXPLAIN ANALIZA — MongoDB executionStats za svaki upit")
print("#"*72)

explain_aggregate(db.review_sample, UPIT_1_PIPELINE,
    "UPIT 1 — Benchmark biznisa (review_sample, $group + $lookup)")

explain_aggregate(db.business_enriched, UPIT_2_V2_PIPELINE,
    "UPIT 2 v2 — Uticaj atributa (business_enriched, $facet)")

explain_aggregate(db.review, UPIT_3_V1_PIPELINE,
    "UPIT 3 v1 — Trajektorija (review, dvostruki $group)")

explain_aggregate(db.business_enriched, UPIT_3_V2_PIPELINE,
    "UPIT 3 v2 — Trajektorija (business_enriched, bucketing)")

explain_aggregate(db.business_enriched, UPIT_4_V2_PIPELINE,
    "UPIT 4 v2 — TOP10/DNO10 Philadelphia ($facet)")

explain_aggregate(db.business_enriched, UPIT_5_V2_PIPELINE,
    "UPIT 5 v2 — Profil rizicnih (business_enriched)")



print(f"\n{'#'*72}")
print("# demonstracija efekta indeksa")
print("# Isti find() upit: jednom BEZ indeksa, jednom SA indeksom")
print('#'*72)

neki_biz = db.review.find_one({}, {"business_id": 1})
trazi_id = neki_biz["business_id"]
print(f"\nTrazimo: db.review.find({{business_id: '{trazi_id}'}})")

print(f"\n--- BEZ indeksa (hint $natural, full COLLSCAN) ---")
try:
    plan_no_idx = db.command("explain", {
        "find": "review",
        "filter": {"business_id": trazi_id},
        "hint": {"$natural": 1}
    }, verbosity="executionStats")
    m_no = agregiraj_metrike_iz_stages(plan_no_idx)
    print(f"  executionTimeMillis:  {m_no['executionTimeMillis']} ms")
    print(f"  totalDocsExamined:    {m_no['totalDocsExamined']:,}")
    print(f"  nReturned:            {m_no['nReturned']:,}")
    print(f"  stages:               {m_no['stages']}")
    print(f"  → Pregledao SVE dokumente (COLLSCAN)")
except Exception as e:
    print(f"  GRESKA: {e}")
    m_no = None

print(f"\n--- SA indeksom ix_r_business_id (IXSCAN) ---")
try:
    plan_idx = db.command("explain", {
        "find": "review",
        "filter": {"business_id": trazi_id}
    }, verbosity="executionStats")
    m_idx = agregiraj_metrike_iz_stages(plan_idx)
    print(f"  executionTimeMillis:  {m_idx['executionTimeMillis']} ms")
    print(f"  totalDocsExamined:    {m_idx['totalDocsExamined']}")
    print(f"  totalKeysExamined:    {m_idx['totalKeysExamined']}")
    print(f"  nReturned:            {m_idx['nReturned']}")
    print(f"  stages:               {m_idx['stages']}")
    print(f"  → Pregledao samo {m_idx['totalDocsExamined']} dokumenata (IXSCAN)")
except Exception as e:
    print(f"  GRESKA: {e}")
    m_idx = None

if m_no and m_idx and m_no["executionTimeMillis"] > 0 and m_idx["executionTimeMillis"] >= 0:
    t_no = m_no["executionTimeMillis"]
    t_idx = max(1, m_idx["executionTimeMillis"])
    print(f"\n>>> Indeks ubrzava find() pribl. {t_no/t_idx:.0f}x")
    print(f">>> Bez indeksa: pregledao {m_no['totalDocsExamined']:,} dok")
    print(f">>> Sa indeksom: pregledao {m_idx['totalDocsExamined']} dok")

print(f"\n{'#'*72}")
print("# Analiza gotova")
print('#'*72)