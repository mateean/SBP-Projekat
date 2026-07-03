# v1 — Inicijalna šema (sirova)

Inicijalna šema baze prati strukturu originalnog Yelp Open Dataset-a. Tri JSON fajla su učitana svako u svoju MongoDB kolekciju, bez ikakvih transformacija ili indeksa (osim default `_id`).

## Pregled kolekcija

| Kolekcija | Broj dokumenata | Izvor |
|---|---:|---|
| `business` | 150 346 | `yelp_academic_dataset_business.json` |
| `user` | 1 987 897 | `yelp_academic_dataset_user.json` |
| `review` | 6 990 280 | `yelp_academic_dataset_review.json` |
| `review_sample` | 1 500 000 | nasumični uzorak iz `review` |

## Kolekcija: business

Sadrži podatke o biznisima registrovanim na Yelp-u. Struktura jednog dokumenta:

```json
{
  "_id": ObjectId("..."),
  "business_id": "Pns2l4eNsfO8kk83dixA6A",
  "name": "Abby Rappoport, LAC, CMQ",
  "address": "1616 Chapala St, Ste 2",
  "city": "Santa Barbara",
  "state": "CA",
  "postal_code": "93101",
  "latitude": 34.4266787,
  "longitude": -119.7111968,
  "stars": 5.0,
  "review_count": 7,
  "is_open": 0,
  "attributes": {
    "ByAppointmentOnly": "True",
    "BusinessAcceptsCreditCards": "True"
  },
  "categories": "Doctors, Traditional Chinese Medicine, ...",
  "hours": {
    "Monday": "10:00-15:00",
    "Tuesday": "10:00-15:00"
  }
}
```

**Bitna polja za naše upite:**
- `business_id` — primarni ključ (NEMA indeksa u v1)
- `city`, `state`, `categories` — koriste se za grupisanje
- `stars`, `review_count` — statički agregati od Yelp-a
- `is_open` — da li biznis trenutno radi (1) ili je zatvoren (0)
- `attributes` — ugniježdeni dokument sa opcijama (WiFi, parking, rezervacije, itd.)
- `hours` — ugniježdeni dokument sa radnim vremenom po danima

## Kolekcija: review

Sadrži pojedinačne recenzije. Najveća kolekcija u skupu podataka.

```json
{
  "_id": ObjectId("..."),
  "review_id": "KU_O5udG6zpxOg-VcAEodg",
  "user_id": "mh_-eMZ6K5RLWhZyISBhwA",
  "business_id": "XQfwVwDr-v0ZS3_CbbE5Xw",
  "stars": 3.0,
  "useful": 0,
  "funny": 0,
  "cool": 0,
  "text": "If you decide to eat here, just be aware...",
  "date": "2018-07-07 22:09:11"
}
```

**Bitna polja:**
- `business_id` — referenca na business kolekciju (NEMA indeksa u v1)
- `stars` — ocjena 1-5
- `useful`, `funny`, `cool` — koliko drugih korisnika je glasalo za recenziju
- `date` — string datum koji se parsira za godišnju/sezonalnu analizu
- `text` — slobodan tekst recenzije

## Kolekcija: user

Sadrži profile korisnika koji su pisali recenzije.

```json
{
  "_id": ObjectId("..."),
  "user_id": "qVc8ODYU5SZjKXVBgXdI7w",
  "name": "Walker",
  "review_count": 585,
  "yelping_since": "2007-01-25 16:47:26",
  "useful": 7217,
  "funny": 1259,
  "cool": 5994,
  "elite": "2007",
  "fans": 267,
  "average_stars": 3.91
}
```

*Napomena: u upitima vlasnika biznisa user kolekcija nije korištena, ali je učitana radi kompletnosti dataset-a.*

## Veze između kolekcija (relacije)
business.business_id  ←——  review.business_id  ——→  user.user_id

(1)                       (N)                        (1)

Tipično spajanje u v1 upitima je `$lookup` između `business` i `review` po `business_id` polju — pošto nema indeksa, MongoDB radi COLLSCAN za svaki dokument.

## Karakteristike v1 šeme

**Prednosti:**
- Niska redundancija — svaki podatak postoji samo na jednom mjestu
- Lako ažuriranje — promjena u jednoj recenziji utiče samo na njen dokument
- Vjerno odražava izvorni Yelp dataset

**Nedostaci za analitičke upite:**
- Svaki analitički upit zahtijeva prolazak kroz milione recenzija (`$group` po `business_id`)
- `$lookup` između kolekcija bez indeksa = full collection scan
- Računanje istog agregata se ponavlja u svakom upitu (npr. stvarna prosječna ocjena iz recenzija)
- Vrijeme izvršavanja upita: 30 sekundi do 2 minuta

Ove nedostatke rješava v2 verzija šeme (vidi `v2/schema.md`).