 #UPIT 1 — Gdje stojim u poredjenju sa konkurencijom?
#Za svaki biznis izračunava stvarnu prosječnu ocjenu iz recenzija, 
# zatim ga poredi sa prosjekom svih konkurenata u istom gradu i kategoriji. Biznisi koji su najmanje 0.3 zvjezdice 
# iznad grupnog prosjeka su vodeci svoje kategorije.

import time
from pymongo import MongoClient
import json

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

start = time.time()

pipeline = [
    # Faza 1: agregiraj recenzije po biznisu - stvarni prosjek i broj
    {"$group": {
        "_id": "$business_id",
        "stvarna_ocjena": {"$avg": "$stars"},
        "broj_recenzija": {"$sum": 1},
        "prosj_useful": {"$avg": "$useful"}
    }},
    {"$match": {"broj_recenzija": {"$gte": 50}}}, #filtrira biznise koji imaju najmanje 50 recenzija

    # Faza 2: spoji sa biznisom -glavno usko grlo bez indeksa, za svaki od stotina hiljada biznisa on mora proci cijelu biznis kolekciju
    {"$lookup": {
        "from": "business",
        "localField": "_id",
        "foreignField": "business_id",
        "as": "biz"
    }},
    {"$unwind": "$biz"},
    {"$match": {"biz.is_open": 1, "biz.categories": {"$ne": None}}},

    # Faza 3: rasporedi kategorije
    {"$unwind": "$biz.categories"}, #ovo je npr da neki biznis mozemo staviti u vise grupa, i italian i restaurant..

    # Faza 4: grupisi po {grad, kategorija} i racunaj prosjek grupe
    {"$group": {
        "_id": {"city": "$biz.city", "category": "$biz.categories"},
        "avg_group_stars": {"$avg": "$stvarna_ocjena"}, #pravi grupe npr "Italian restorani u Filadelfiji" i računa prosječnu ocjenu cijele grupe
        "avg_group_useful": {"$avg": "$prosj_useful"},
        "total_in_group": {"$sum": 1},
        "biznisi": {"$push": {
            "business_id": "$_id",
            "name": "$biz.name",
            "stvarna_ocjena": "$stvarna_ocjena",
            "broj_recenzija": "$broj_recenzija",
            "prosj_useful": "$prosj_useful"
        }}
    }},
    {"$match": {"total_in_group": {"$gte": 5}}},

    # Faza 5: rasporedi pojedinacne i racunaj odstupanje
    {"$unwind": "$biznisi"},
    {"$project": {
        "_id": 0,
        "city": "$_id.city",
        "category": "$_id.category",
        "name": "$biznisi.name",
        "stvarna_ocjena": "$biznisi.stvarna_ocjena",
        "broj_recenzija": "$biznisi.broj_recenzija",
        "avg_group_stars": 1,
        "odstupanje": {"$subtract": ["$biznisi.stvarna_ocjena", "$avg_group_stars"]}
    }},
    {"$match": {"odstupanje": {"$gt": 0.3}}},

    # Faza 6: sortiraj i ogranici
    {"$sort": {"odstupanje": -1, "broj_recenzija": -1}},
    {"$limit": 20}
]

result = list(db.review_sample.aggregate(pipeline, allowDiskUse=True))

trajanje = (time.time() - start) * 1000  # u milisekundama

print("Upit1 - poredjenje sa konkurencijom")
print(f"Trajanje: {trajanje:.0f} ms")
print(f"Broj rezultata: {len(result)}")
print("Prvih 5 rezultata:")
for r in result[:5]:
    print(json.dumps(r, indent=2, default=str))