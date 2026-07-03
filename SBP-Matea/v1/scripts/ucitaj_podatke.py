# =============================================================================
# FAZA 1 — Inicijalna priprema skupa podataka
#
# Ucitava Yelp Open Dataset (JSON fajlovi) u lokalnu MongoDB bazu "yelp".
# Svaki JSON fajl ide u svoju kolekciju, bez ikakvih transformacija ni indeksa
# (to je sirova v1 sema). Na kraju se pravi i review_sample (nasumican uzorak).
#
# Podaci se preuzimaju sa:
#   https://www.kaggle.com/datasets/yelp-dataset/yelp-dataset
# i raspakuju u folder ./archive/ (pored ovog projekta), tako da postoje fajlovi:
#   archive/yelp_academic_dataset_business.json
#   archive/yelp_academic_dataset_review.json
#   archive/yelp_academic_dataset_user.json
#
# Pokretanje:
#   python3 v1/scripts/ucitaj_podatke.py
#
# Napomena: review fajl ima ~7 miliona linija (nekoliko GB) pa ucitavanje
# traje nekoliko minuta. Zato ubacujemo u batch-evima (insert_many).
# =============================================================================

import os
import json
import time
import random
from pymongo import MongoClient

# --- Podesavanja ---
MONGO_URI = "mongodb://localhost:27017"
DB_NAME = "yelp"
ARCHIVE_DIR = os.environ.get("YELP_ARCHIVE", "archive")   # folder sa JSON fajlovima
BATCH_SIZE = 5000                                          # koliko dokumenata po insert_many
VELICINA_UZORKA = 1_500_000                                # velicina review_sample kolekcije

# Mapiranje: JSON fajl -> ime kolekcije
FAJLOVI = {
    "yelp_academic_dataset_business.json": "business",
    "yelp_academic_dataset_user.json": "user",
    "yelp_academic_dataset_review.json": "review",
}


def ucitaj_fajl(db, putanja, kolekcija_ime):
    """Ucitava jedan JSON-lines fajl u datu kolekciju u batch-evima."""
    puna_putanja = os.path.join(ARCHIVE_DIR, putanja)
    if not os.path.exists(puna_putanja):
        print(f"  ! Fajl ne postoji: {puna_putanja} — preskacem.")
        return 0

    kol = db[kolekcija_ime]
    print(f"\nUcitavam '{putanja}' -> kolekcija '{kolekcija_ime}'")
    kol.drop()  # krecemo od nule da izbjegnemo duplikate pri ponovnom pokretanju

    start = time.time()
    batch = []
    ukupno = 0
    with open(puna_putanja, "r", encoding="utf-8") as f:
        for linija in f:
            linija = linija.strip()
            if not linija:
                continue
            batch.append(json.loads(linija))
            if len(batch) >= BATCH_SIZE:
                kol.insert_many(batch)
                ukupno += len(batch)
                batch = []
                if ukupno % 100000 == 0:
                    print(f"  ...ubaceno {ukupno:,} dokumenata")
        if batch:
            kol.insert_many(batch)
            ukupno += len(batch)

    print(f"  -> Gotovo: {ukupno:,} dokumenata za {time.time() - start:.1f}s")
    return ukupno


def napravi_review_sample(db, n=VELICINA_UZORKA):
    """
    Pravi review_sample: nasumican uzorak iz review kolekcije.
    Koristi se u Upitu 1 (v1) da bi se demonstrirao rad nad velikom kolekcijom
    bez cekanja od 2 minuta na svih 7M recenzija.
    """
    ukupno = db.review.estimated_document_count()
    if ukupno == 0:
        print("\n! Kolekcija review je prazna — preskacem review_sample.")
        return

    print(f"\nPravim review_sample ({n:,} od {ukupno:,} recenzija)...")
    db.review_sample.drop()
    start = time.time()

    # $sample je najbrzi nacin za nasumican uzorak na nivou baze
    pipeline = [{"$sample": {"size": min(n, ukupno)}}, {"$out": "review_sample"}]
    db.review.aggregate(pipeline, allowDiskUse=True)

    print(f"  -> review_sample ima {db.review_sample.count_documents({}):,} "
          f"dokumenata (za {time.time() - start:.1f}s)")


def main():
    client = MongoClient(MONGO_URI)
    db = client[DB_NAME]

    print("=" * 60)
    print("FAZA 1 — Ucitavanje Yelp dataset-a u MongoDB")
    print(f"  Baza: {DB_NAME}   |   Folder sa podacima: {ARCHIVE_DIR}/")
    print("=" * 60)

    ukupno_start = time.time()
    for fajl, kolekcija in FAJLOVI.items():
        ucitaj_fajl(db, fajl, kolekcija)

    napravi_review_sample(db)

    print("\n" + "=" * 60)
    print("Pregled kolekcija u bazi 'yelp':")
    for ime in ["business", "user", "review", "review_sample"]:
        try:
            broj = db[ime].estimated_document_count()
            print(f"  {ime:<16} {broj:>12,} dokumenata")
        except Exception:
            print(f"  {ime:<16} (nema)")
    print(f"\nSve gotovo za {time.time() - ukupno_start:.1f}s")
    print("=" * 60)


if __name__ == "__main__":
    main()
