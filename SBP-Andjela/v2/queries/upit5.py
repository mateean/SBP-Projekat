# UPIT 5 v2 — Profil rizicnih biznisa 
# Sva polja vec izracunata u business_enriched, samo treba grupisati i racunati prosjeke.

import time
import json
from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

top_kategorije = [
    "Restaurants", "Shopping", "Food", "Home Services",
    "Beauty & Spas", "Health & Medical", "Local Services",
    "Automotive", "Nightlife", "Bars"
]

pipeline = [
    # Faza 1: filter (KORISTI ix_be_broj_rec)
    {"$match": {
        "categories": {"$regex": "|".join(top_kategorije)},
        "review_count": {"$gte": 10},
        "r_broj_recenzija": {"$gte": 20}
    }},

    # Faza 2: pripoji glavnu kategoriju (prvu iz top_kategorija koja matchuje)
    {"$project": {
        "_id": 0,
        "is_open": 1,
        "kategorija": {"$let": {
            "vars": {
                "cats": {"$map": {
                    "input": {"$split": [{"$ifNull": ["$categories", ""]}, ", "]},
                    "as": "c",
                    "in": "$$c"
                }}
            },
            "in": {"$arrayElemAt": [
                {"$filter": {
                    "input": top_kategorije,
                    "as": "k",
                    "cond": {"$in": ["$$k", "$$cats"]}
                }},
                0
            ]}
        }},
        "r_stvarna_ocjena": 1,
        "r_broj_recenzija": 1,
        "r_udio_1_2": {"$ifNull": ["$r_udio_1_2", 0]},
        "r_udio_5": {"$ifNull": ["$r_udio_5", 0]},
        "r_pad_u_recent": 1,
        "r_prosj_useful": 1,
        "r_prosj_duzina": 1,
        "r_udio_lose_ljeto": 1,
        "r_udio_lose_zima": 1,
        "r_broj_atributa": {"$ifNull": ["$r_broj_atributa", 0]}
    }},
    # samo oni koji imaju neku top kategoriju
    {"$match": {"kategorija": {"$ne": None}}},

    # Faza 3: grupisi po (kategorija, is_open)
    {"$group": {
        "_id": {"kategorija": "$kategorija", "is_open": "$is_open"},
        "broj_biznisa": {"$sum": 1},
        "prosj_ocjena": {"$avg": "$r_stvarna_ocjena"},
        "prosj_broj_recenzija": {"$avg": "$r_broj_recenzija"},
        "prosj_udio_1_2": {"$avg": "$r_udio_1_2"},
        "prosj_udio_5": {"$avg": "$r_udio_5"},
        "prosj_pad_recent": {"$avg": "$r_pad_u_recent"},
        "prosj_useful": {"$avg": "$r_prosj_useful"},
        "prosj_duzina_recenzije": {"$avg": "$r_prosj_duzina"},
        "udio_lose_ljeto": {"$avg": "$r_udio_lose_ljeto"},
        "udio_lose_zima": {"$avg": "$r_udio_lose_zima"},
        "prosj_broj_atributa": {"$avg": "$r_broj_atributa"}
    }},

    # Faza 4: grupisi opet po kategoriji - razdvoj aktivni od zatvoreni
    {"$group": {
        "_id": "$_id.kategorija",
        "grupe": {"$push": {
            "is_open": "$_id.is_open",
            "broj_biznisa": "$broj_biznisa",
            "prosj_ocjena": "$prosj_ocjena",
            "prosj_broj_recenzija": "$prosj_broj_recenzija",
            "prosj_udio_1_2": "$prosj_udio_1_2",
            "prosj_udio_5": "$prosj_udio_5",
            "prosj_pad_recent": "$prosj_pad_recent",
            "prosj_useful": "$prosj_useful",
            "prosj_duzina_recenzije": "$prosj_duzina_recenzije",
            "udio_lose_ljeto": "$udio_lose_ljeto",
            "udio_lose_zima": "$udio_lose_zima",
            "prosj_broj_atributa": "$prosj_broj_atributa"
        }}
    }},

    # Faza 5: izvuci aktivni i zatvoreni odvojeno
    {"$project": {
        "_id": 0,
        "kategorija": "$_id",
        "AKTIVNI": {"$arrayElemAt": [
            {"$filter": {"input": "$grupe", "as": "g", "cond": {"$eq": ["$$g.is_open", 1]}}},
            0
        ]},
        "ZATVORENI": {"$arrayElemAt": [
            {"$filter": {"input": "$grupe", "as": "g", "cond": {"$eq": ["$$g.is_open", 0]}}},
            0
        ]}
    }},

    # Faza 6: filtriraj samo kategorije gdje imamo minimum 30 aktivnih i 30 zatvorenih
    {"$match": {
        "AKTIVNI.broj_biznisa": {"$gte": 30},
        "ZATVORENI.broj_biznisa": {"$gte": 30}
    }},

    # Faza 7: izracunaj razlike i stopu zatvaranja
    {"$project": {
        "kategorija": 1,
        "AKTIVNI": 1,
        "ZATVORENI": 1,
        "RAZLIKA": {
            "razlika_ocjena": {"$subtract": ["$AKTIVNI.prosj_ocjena", "$ZATVORENI.prosj_ocjena"]},
            "razlika_udio_1_2": {"$subtract": ["$AKTIVNI.prosj_udio_1_2", "$ZATVORENI.prosj_udio_1_2"]},
            "razlika_udio_5": {"$subtract": ["$AKTIVNI.prosj_udio_5", "$ZATVORENI.prosj_udio_5"]},
            "stopa_zatvaranja_pct": {"$multiply": [
                {"$divide": ["$ZATVORENI.broj_biznisa", {"$add": ["$AKTIVNI.broj_biznisa", "$ZATVORENI.broj_biznisa"]}]},
                100
            ]}
        }
    }},

    # Faza 8: sortiraj po stopi zatvaranja (najrizicnije prve)
    {"$sort": {"RAZLIKA.stopa_zatvaranja_pct": -1}}
]

result = list(db.business_enriched.aggregate(pipeline, allowDiskUse=True))

trajanje = (time.time() - start) * 1000

print(f"UPIT 5 v2 — Profil rizicnih biznisa")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj analiziranih kategorija: {len(result)}")
print(f"\nRezultati (sortirani po stopi zatvaranja):\n")
for r in result:
    print(json.dumps(r, indent=2, default=str))
    print("-" * 80)