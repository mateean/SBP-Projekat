# Projekat iz predmeta SBP — Analiza Yelp Open Dataset-a

**Autor:** Matea

**Tema:** Analiza biznisa, korisnika i recenzija sa Yelp-a (MongoDB),
sa fokusom na optimizaciju performansi analitickih upita.

**Skup podataka:** [Yelp Open Dataset (Kaggle)](https://www.kaggle.com/datasets/yelp-dataset/yelp-dataset)
— kolekcije `business` (~150K), `user` (~2M), `review` (~7M).

## Pitanja (upiti)

1. Za svaki grad i kategoriju biznisa pronaci **top 3 najbolje ocenjena mesta** — vodic za turiste.
2. **U kom mesecu je najbolje posetiti odredjeni grad** — kada su recenzije najbolje ocenjene (turisticka sezona zadovoljstva).
3. **Beauty & Spa** biznisi cija se prosecna ocena **najvise popravila** u 2021. godini u odnosu na celokupnu istoriju.
4. Korisnici koji su bili u **vise od 10 razlicitih gradova** — koji grad su prosecno najvise ocenili (omiljena destinacija).
5. **Preporuke za nocni izlazak** — za otvorene biznise koji rade do kasno, po gradu i danu najpopularnije kategorije.

## Rezultati optimizacije

| Upit | v1 | v2 | Ubrzanje |
|------|-----|-----|----------|
| 1 — Top 3 po gradu i kategoriji | 67546 ms | 3455 ms | ~20x |
| 2 — Sezona posete po gradu | 863633 ms | 2142 ms | ~403x |
| 3 — Beauty & Spa poboljsanje | 138197 ms | 977 ms | ~141x |
| 4 — Omiljena destinacija | 301084 ms | 394 ms | ~764x |
| 5 — Nocni izlazak | 7450 ms | 5062 ms | ~1.5x |

## Tehnike optimizacije (Faza 4)

1. **Indeksiranje** — B-tree indeksi na kljucnim poljima (`business_id`, `is_open+categories`, `user_id`, `review_count` itd.)
2. **Computed Pattern** — `r_stvarna_ocena`, `r_broj_recenzija` predracunati u `business_enriched`
3. **Bucketing Pattern** — `r_godisnji` i `r_mesecni` — godisnji i mesecni agregati ugnezdjeni u dokument
4. **Denormalizacija** — `business` + agregati iz `review` spojeni u `business_enriched`

## Alati

- **MongoDB Community Server** — lokalno na `localhost:27017`
- **Python 3** + `pymongo`, `matplotlib`
- **MongoDB Compass** — pregled kolekcija i testiranje
- **Metabase** — vizualizacija (Faza 7)

## Pokretanje

```bash
# 1. Ucitaj podatke
python3 v1/scripts/ucitaj_podatke.py

# 2. V1 upiti (sirova sema)
python3 v1/queries/upit1.py
python3 v1/queries/upit2.py
python3 v1/queries/upit3.py
python3 v1/queries/upit4.py
python3 v1/queries/upit5.py

# 3. Optimizacija
python3 v2/create_indexes.py
python3 v2/restruktuiraj.py

# 4. V2 upiti (optimizovano)
python3 v2/queries/upit1.py
python3 v2/queries/upit2.py
python3 v2/queries/upit3.py
python3 v2/queries/upit4.py
python3 v2/queries/upit5.py

# 5. Analiza i grafici
python3 scripts/explain_analiza.py
python3 scripts/grafici.py

# 6. Metabase vizualizacija
python3 metabase/pripremi_kolekcije.py
```