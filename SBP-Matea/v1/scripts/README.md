# v1/scripts — Faza 1: priprema podataka

## ucitaj_podatke.py

Ucitava Yelp Open Dataset u lokalnu MongoDB bazu `yelp`. Svaki JSON fajl ide u
svoju kolekciju (`business`, `user`, `review`), a na kraju se pravi i
`review_sample` (nasumican uzorak od 1.5M recenzija).

### Preduslovi
1. Pokrenut lokalni MongoDB server (`mongod`) na `localhost:27017`.
2. Instaliran `pymongo` (`pip install pymongo`).
3. Preuzet dataset sa Kaggle-a i raspakovan u folder `archive/` pored projekta:
   ```
   archive/yelp_academic_dataset_business.json
   archive/yelp_academic_dataset_review.json
   archive/yelp_academic_dataset_user.json
   ```
   Link: https://www.kaggle.com/datasets/yelp-dataset/yelp-dataset

### Pokretanje
```bash
python3 v1/scripts/ucitaj_podatke.py
```
Ako su ti JSON fajlovi na drugom mjestu, podesi putanju:
```bash
YELP_ARCHIVE=/putanja/do/foldera python3 v1/scripts/ucitaj_podatke.py
```

Ucitavanje review fajla traje nekoliko minuta (nekoliko GB, ~7M linija).
Skripta ubacuje u batch-evima (`insert_many`) radi brzine i pri ponovnom
pokretanju prvo obrise staru kolekciju (`drop`) da ne pravi duplikate.
