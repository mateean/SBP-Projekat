# Skripta za kreiranje indeksa za v2

import time
from pymongo import MongoClient, ASCENDING

client = MongoClient("mongodb://localhost:27017")
db = client["yelp"]

print("Pravljenje indeksa za v2 \n")

def kreiraj_indeks(kolekcija, polja, ime, opis):
    start = time.time()
    print(f"Kreiram indeks '{ime}' na {kolekcija.name}")
    print(f"  Polja: {polja}")
    print(f"  Svrha: {opis}")
    try:
        kolekcija.create_index(polja, name=ime)
        print(f"  → Gotovo za {time.time() - start:.2f}s\n")
    except Exception as e:
        print(f"  → Greska ili vec postoji: {e}\n")

# Indeksi na BIZNIS kolekciji

# Glavni indeks: business_id (potreban za $lookup target u svim upitima)
kreiraj_indeks(db.business, [("business_id", ASCENDING)], "ix_business_id",
               "Ubrzava $lookup iz review/review_sample (Upit 1, 3, 4, 5)")

# Kombinovani: is_open + categories (za filter u Upitu 1, 2, 4, 5)
kreiraj_indeks(db.business, [("is_open", ASCENDING), ("categories", ASCENDING)],
               "ix_open_cat", "Ubrzava $match na is_open+categories (Upit 1, 2, 4, 5)")

# city + categories (za grupisanje po gradu i kategoriji - Upit 1, 4)
kreiraj_indeks(db.business, [("city", ASCENDING), ("categories", ASCENDING)],
               "ix_city_cat", "Ubrzava grupisanje/filter po gradu i kategoriji (Upit 1, 4)")

# review_count za filtere (Upit 1, 2)
kreiraj_indeks(db.business, [("review_count", ASCENDING)], "ix_review_count",
               "Ubrzava filter na review_count >= X (Upit 1, 2)")

# Indeksi na REVIEW kolekciji
# review je 7M dokumenata - indeksi traju nekoliko minuta

# Glavni: business_id za $group (svi upiti koji koriste review)
kreiraj_indeks(db.review, [("business_id", ASCENDING)], "ix_r_business_id",
               "Ubrzava $group po business_id (Upit 2, 3, 4, 5)")

# Kombinovani business_id + stars za upite koji racunaju ocjene
kreiraj_indeks(db.review, [("business_id", ASCENDING), ("stars", ASCENDING)],
               "ix_r_biz_stars", "Ubrzava agregate po biznisu sa filterom na stars")

# Indeks na date (za Upit 3 i 5 koji koriste godinu)
kreiraj_indeks(db.review, [("business_id", ASCENDING), ("date", ASCENDING)],
               "ix_r_biz_date", "Ubrzava analizu trenda po vremenu (Upit 3, 5)")

# Indeksi na review_sample(upit1)
kreiraj_indeks(db.review_sample, [("business_id", ASCENDING)], "ix_rs_business_id",
               "Ubrzava $group i $lookup u Upitu 1")

#Provjera
print("\nSpisak svih indeksa \n")
for ime_kolekcije in ["business", "review", "review_sample"]:
    print(f"{ime_kolekcije}:")
    for ix in db[ime_kolekcije].list_indexes():
        kljucevi = dict(ix.get("key", {}))
        print(f"  - {ix['name']}: {kljucevi}")
    print()
