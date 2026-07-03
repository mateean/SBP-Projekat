# FAZA 4 (deo 1) — Indeksiranje
# Kreira B-tree indekse nad kljucnim poljima. Svaki indeks ima objasnjenje
# za koji upit pomaze. Pokrenuti PRE v2 upita.
#
# Pokretanje:  python3 v2/create_indexes.py

import time
from pymongo import MongoClient, ASCENDING

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

print("Pravljenje indeksa za v2\n")


def kreiraj_indeks(kolekcija, polja, ime, opis):
    start = time.time()
    print(f"Kreiram indeks '{ime}' na {kolekcija.name}")
    print(f"  Polja: {polja}")
    print(f"  Svrha: {opis}")
    try:
        kolekcija.create_index(polja, name=ime)
        print(f"  -> Gotovo za {time.time() - start:.2f}s\n")
    except Exception as e:
        print(f"  -> Greska ili vec postoji: {e}\n")


# BUSINESS
kreiraj_indeks(db.business, [("business_id", ASCENDING)], "ix_business_id",
               "Ubrzava $lookup target iz review (Upit 1, 3, 4)")
kreiraj_indeks(db.business, [("is_open", ASCENDING), ("categories", ASCENDING)],
               "ix_open_cat", "Filter is_open + categories (Upit 3, 5)")

# USER (Upit 2 i 4)
kreiraj_indeks(db.user, [("review_count", ASCENDING)], "ix_u_review_count",
               "Filter na korisnike sa mnogo recenzija (Upit 2, 4)")
kreiraj_indeks(db.user, [("yelping_since", ASCENDING)], "ix_u_yelping_since",
               "Analiza duzine iskustva korisnika (Upit 2)")

# REVIEW (7M dokumenata - indeksi traju nekoliko minuta)
kreiraj_indeks(db.review, [("business_id", ASCENDING)], "ix_r_business_id",
               "Ubrzava $group / $lookup po business_id (Upit 1, 3, 4)")
kreiraj_indeks(db.review, [("user_id", ASCENDING)], "ix_r_user_id",
               "Grupisanje recenzija po korisniku (Upit 4)")


# PROVERA
print("\nSpisak svih indeksa nakon kreiranja\n")
for ime_kolekcije in ["business", "user", "review"]:
    print(f"{ime_kolekcije}:")
    for ix in db[ime_kolekcije].list_indexes():
        print(f"  - {ix['name']}: {dict(ix.get('key', {}))}")
    print()

print("Indeksi gotovi. Sada pokreni v2/restruktuiraj.py")