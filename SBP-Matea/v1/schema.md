# v1 — Inicijalna (sirova) sema

Inicijalna sema prati strukturu originalnog Yelp Open Dataset-a. Tri JSON fajla su
ucitana svaki u svoju kolekciju, bez transformacija i bez indeksa (osim default `_id`).

## Pregled kolekcija

| Kolekcija | Broj dokumenata (okvirno) | Izvor |
|---|---:|---|
| `business` | ~150 346 | `yelp_academic_dataset_business.json` |
| `user` | ~1 987 897 | `yelp_academic_dataset_user.json` |
| `review` | ~6 990 280 | `yelp_academic_dataset_review.json` |

## Kolekcija: business

```json
{
  "business_id": "Pns2l4eNsfO8kk83dixA6A",
  "name": "Abby Rappoport, LAC, CMQ",
  "city": "Santa Barbara",
  "state": "CA",
  "stars": 5.0,
  "review_count": 7,
  "is_open": 0,
  "attributes": { "BusinessAcceptsCreditCards": "True" },
  "categories": "Doctors, Traditional Chinese Medicine",
  "hours": { "Monday": "10:00-15:00", "Tuesday": "10:00-15:00" }
}
```

Bitna polja: `business_id` (kljuc, NEMA indeksa u v1), `city`, `categories`,
`stars`, `review_count`, `is_open`, `hours` (ugnezdjeni dokument radnog vremena).

## Kolekcija: review

```json
{
  "review_id": "KU_O5udG6zpxOg-VcAEodg",
  "user_id": "mh_-eMZ6K5RLWhZyISBhwA",
  "business_id": "XQfwVwDr-v0ZS3_CbbE5Xw",
  "stars": 3.0,
  "useful": 0, "funny": 0, "cool": 0,
  "text": "...",
  "date": "2018-07-07 22:09:11"
}
```

Bitna polja: `business_id` (referenca, NEMA indeksa u v1), `stars`, `date`
(string koji parsiramo za godinu i mesec).

## Kolekcija: user

```json
{
  "user_id": "qVc8ODYU5SZjKXVBgXdI7w",
  "name": "Walker",
  "review_count": 585,
  "yelping_since": "2007-01-25 16:47:26",
  "useful": 7217, "funny": 1259, "cool": 5994,
  "elite": "2007,2008,2009",
  "friends": "id1, id2, id3",
  "fans": 267,
  "average_stars": 3.91
}
```

**Vazno:** `elite` i `friends` su STRINGOVI odvojeni zarezom (ne nizovi!). Zato se
broj Elite godina i broj prijatelja racunaju preko `$split`, a ne `$size` nad nizom.

## Veze
business.business_id  <——  review.business_id  ——>  user.user_id
(1)                        (N)                     (1)

Tipicno spajanje u v1 upitima je `$lookup` po `business_id`. Posto nema indeksa,
MongoDB radi COLLSCAN — pun prolaz kroz kolekciju za svaki dokument.

## Nedostaci v1 seme za analitiku

- Svaki analiticki upit prolazi kroz milione recenzija (`$group` po `business_id`).
- `$lookup` bez indeksa = full collection scan.
- Isti agregat (stvarna prosecna ocena, mesecni/godisnji prosek) se racuna iznova u svakom upitu.
- Vreme izvrsavanja: od 7 sekundi (Upit 5) do 14 minuta (Upit 2).

Ove nedostatke resava v2 (vidi `v2/schema.md`).