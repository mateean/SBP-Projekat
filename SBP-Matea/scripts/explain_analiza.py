# FAZA 3 + 6 — Analiza performansi preko MongoDB explain("executionStats").
# Pokretanje:  python3 scripts/explain_analiza.py

from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

CILJNA_GODINA = 2021


def agregiraj_metrike(plan):
    total_time = total_docs = total_keys = n_returned = 0
    stages = set()

    def obradi(obj):
        nonlocal total_time, total_docs, total_keys, n_returned
        if isinstance(obj, dict):
            if isinstance(obj.get("executionTimeMillis"), (int, float)):
                total_time = max(total_time, obj["executionTimeMillis"])
            if "executionTimeMillisEstimate" in obj:
                total_time = max(total_time, obj["executionTimeMillisEstimate"])
            if "totalDocsExamined" in obj:
                total_docs = max(total_docs, obj["totalDocsExamined"])
            if "totalKeysExamined" in obj:
                total_keys = max(total_keys, obj["totalKeysExamined"])
            if "nReturned" in obj:
                n_returned = max(n_returned, obj["nReturned"])
            if isinstance(obj.get("stage"), str):
                stages.add(obj["stage"])
            for v in obj.values():
                obradi(v)
        elif isinstance(obj, list):
            for x in obj:
                obradi(x)

    obradi(plan)
    return {
        "vreme_ms": total_time, "docs": total_docs, "keys": total_keys,
        "nReturned": n_returned, "stages": sorted(stages),
        "IXSCAN": "IXSCAN" in stages, "COLLSCAN": "COLLSCAN" in stages
    }


def explain(kolekcija, pipeline, naziv):
    print(f"\n{'='*72}\n  {naziv}\n{'='*72}")
    try:
        plan = db.command("explain", {
            "aggregate": kolekcija, "pipeline": pipeline,
            "cursor": {}, "allowDiskUse": True
        }, verbosity="executionStats")
        m = agregiraj_metrike(plan)
        print(f"  vreme (ms):         {m['vreme_ms']}")
        print(f"  docs pregledano:    {m['docs']:,}")
        print(f"  keys pregledano:    {m['keys']:,}")
        print(f"  nReturned:          {m['nReturned']:,}")
        print(f"  faze:               {m['stages']}")
        print(f"  IXSCAN: {m['IXSCAN']}   COLLSCAN: {m['COLLSCAN']}")
        return m
    except Exception as e:
        print(f"  GRESKA: {e}")
        return None


# === UPIT 1 ===
U1_V1 = [
    {"$project": {"business_id": 1, "stars": 1,
                  "mesec": {"$toInt": {"$substr": ["$date", 5, 2]}}}},
    {"$lookup": {"from": "business", "localField": "business_id",
                 "foreignField": "business_id", "as": "b"}},
    {"$unwind": "$b"},
    {"$group": {"_id": {"grad": "$b.city", "mesec": "$mesec"},
                "prosek": {"$avg": "$stars"}, "broj": {"$sum": 1}}},
]
U1_V2 = [
    {"$match": {"is_open": 1, "categories": {"$ne": None}, "r_broj_recenzija": {"$gte": 5}}},
    {"$project": {"city": 1, "name": 1,
                  "kat": {"$split": ["$categories", ", "]}, "o": "$r_stvarna_ocena"}},
    {"$unwind": "$kat"},
]

# === UPIT 2 ===
U2_V1 = [
    {"$project": {"business_id": 1, "stars": 1,
                  "mesec": {"$toInt": {"$substr": ["$date", 5, 2]}}}},
    {"$lookup": {"from": "business", "localField": "business_id",
                 "foreignField": "business_id", "as": "b"}},
    {"$unwind": "$b"},
    {"$group": {"_id": {"grad": "$b.city", "mesec": "$mesec"},
                "prosek": {"$avg": "$stars"}, "broj": {"$sum": 1}}},
]
U2_V2 = [
    {"$match": {"r_broj_recenzija": {"$gte": 5}, "r_mesecni.0": {"$exists": True}}},
    {"$unwind": "$r_mesecni"},
    {"$group": {"_id": {"grad": "$city", "mesec": "$r_mesecni.mesec"},
                "suma": {"$sum": {"$multiply": ["$r_mesecni.prosj", "$r_mesecni.broj"]}},
                "broj": {"$sum": "$r_mesecni.broj"}}},
]

# === UPIT 3 ===
U3_V1 = [
    {"$match": {"categories": {"$regex": "Beauty & Spas", "$options": "i"},
                "is_open": 1, "review_count": {"$gte": 20}}},
    {"$lookup": {"from": "review", "let": {"bid": "$business_id"},
                 "pipeline": [{"$match": {"$expr": {"$eq": ["$business_id", "$$bid"]}}},
                               {"$project": {"stars": 1, "date": 1}}],
                 "as": "rec"}},
    {"$unwind": "$rec"},
]
U3_V2 = [
    {"$match": {"is_open": 1, "categories": {"$regex": "Beauty & Spas", "$options": "i"},
                "r_broj_recenzija": {"$gte": 20}, "r_godisnji.0": {"$exists": True}}},
    {"$project": {"name": 1, "city": 1,
                  "z": {"$arrayElemAt": [{"$filter": {
                      "input": "$r_godisnji", "as": "g",
                      "cond": {"$eq": ["$$g.godina", CILJNA_GODINA]}}}, 0]}}},
    {"$match": {"z": {"$ne": None}}},
]

# === UPIT 4 ===
U4_V1 = [
    {"$match": {"review_count": {"$gte": 10000}, "useful": {"$gte": 15000}}},
    {"$lookup": {"from": "review", "let": {"uid": "$user_id"},
                 "pipeline": [{"$match": {"$expr": {"$eq": ["$user_id", "$$uid"]}}},
                               {"$project": {"business_id": 1, "stars": 1}}],
                 "as": "rec"}},
    {"$unwind": "$rec"},
]
U4_V2 = [
    {"$match": {"user_id": {"$in": [u["user_id"] for u in db.user.find(
        {"review_count": {"$gte": 10000}, "useful": {"$gte": 15000}},
        {"user_id": 1, "_id": 0})]}}},
    {"$lookup": {"from": "business_enriched", "localField": "business_id",
                 "foreignField": "business_id", "as": "b"}},
    {"$unwind": "$b"},
]

# === UPIT 5 ===
U5_V1 = [
    {"$match": {"is_open": 1, "hours": {"$ne": None}, "categories": {"$ne": None}}},
    {"$project": {"city": 1, "name": 1,
                  "kat": {"$split": ["$categories", ", "]},
                  "d": {"$objectToArray": "$hours"}}},
    {"$unwind": "$d"},
    {"$match": {"d.v": {"$regex": "-23:0$|-(0|1|2|3):0$"}}},
    {"$unwind": "$kat"},
]
U5_V2 = [
    {"$match": {"is_open": 1, "hours": {"$ne": None},
                "categories": {"$ne": None}, "r_broj_recenzija": {"$gte": 20}}},
    {"$project": {"city": 1, "name": 1,
                  "kat": {"$split": ["$categories", ", "]},
                  "d": {"$objectToArray": "$hours"}}},
    {"$unwind": "$d"},
    {"$match": {"d.v": {"$regex": "-23:0$|-(0|1|2|3):0$"}}},
    {"$unwind": "$kat"},
]

# === POKRETANJE ===
print("\n" + "#"*72)
print("# EXPLAIN ANALIZA — v1 (sirova) vs v2 (optimizovano)")
print("#"*72)

explain("review", U1_V1, "UPIT 1 v1 — review $group + $lookup business (bez indeksa)")
explain("business_enriched", U1_V2, "UPIT 1 v2 — business_enriched (predracunato)")

explain("review", U2_V1, "UPIT 2 v1 — review $lookup business za mesecnu analizu")
explain("business_enriched", U2_V2, "UPIT 2 v2 — business_enriched bucketing (r_mesecni)")

explain("business", U3_V1, "UPIT 3 v1 — business $lookup review (bez indeksa)")
explain("business_enriched", U3_V2, "UPIT 3 v2 — business_enriched bucketing (r_godisnji)")

explain("user", U4_V1, "UPIT 4 v1 — user $lookup review $lookup business (bez indeksa)")
explain("review", U4_V2, "UPIT 4 v2 — review $lookup business_enriched (ix_be_business_id)")

explain("business", U5_V1, "UPIT 5 v1 — business dvostruki $unwind (bez indeksa)")
explain("business_enriched", U5_V2, "UPIT 5 v2 — business_enriched (ix_be_open_cat)")

# === DEMONSTRACIJA INDEKSA ===
print(f"\n{'#'*72}\n# DEMONSTRACIJA EFEKTA INDEKSA\n{'#'*72}")
neki = db.review.find_one({}, {"business_id": 1})
if neki:
    bid = neki["business_id"]
    try:
        p_no = db.command("explain", {"find": "review",
                                       "filter": {"business_id": bid},
                                       "hint": {"$natural": 1}},
                          verbosity="executionStats")
        m_no = agregiraj_metrike(p_no)
        print(f"\nBEZ indeksa (COLLSCAN): {m_no['vreme_ms']} ms, "
              f"pregledano {m_no['docs']:,} dok")
    except Exception as e:
        m_no = None
        print(f"  BEZ indeksa greska: {e}")
    try:
        p_ix = db.command("explain", {"find": "review",
                                       "filter": {"business_id": bid}},
                          verbosity="executionStats")
        m_ix = agregiraj_metrike(p_ix)
        print(f"SA indeksom (IXSCAN):   {m_ix['vreme_ms']} ms, "
              f"pregledano {m_ix['docs']:,} dok")
        if m_no and m_ix and m_ix["vreme_ms"] > 0:
            print(f">>> Ubrzanje pribl. {m_no['vreme_ms']/max(1,m_ix['vreme_ms']):.0f}x")
    except Exception as e:
        print(f"  SA indeksom greska: {e}")

print(f"\n{'#'*72}\n# Analiza gotova\n{'#'*72}")