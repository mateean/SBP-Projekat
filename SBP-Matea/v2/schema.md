# v2 — Restrukturirana sema (indeksi + business_enriched)

Druga sema je dobijena primenom cetiri MongoDB tehnike optimizacije nad sirovom
v1 semom. Logika upita ostaje ista; menja se struktura podataka iza njih.

## Pregled tehnika

| Tehnika | Sta radi | Primer u v2 |
|---|---|---|
| **Indeksiranje** | B-tree nad kljucnim poljima | `ix_r_business_id`, `ix_be_open_cat` |
| **Computed Pattern** | Predracunati agregati u dokumentu | `r_stvarna_ocena`, `r_broj_recenzija` |
| **Bucketing (Embedded)** | Pred-grupisani nizovi | `r_godisnji`, `r_mesecni` |
| **Denormalizacija** | Podaci iz 2 kolekcije u 1 | `business_enriched` |

## Nova kolekcija: business_enriched

Ista kardinalnost kao `business` (~150K dokumenata), ali svaki dokument nosi i
originalna business polja i predracunate agregate iz `review` kolekcije.

```json
{
  "business_id": "...",
  "name": "...", "city": "...", "categories": "...",
  "stars": 4.0, "review_count": 162, "is_open": 1, "hours": { ... },

  "r_stvarna_ocena": 4.685,      // stvarni prosek iz recenzija
  "r_broj_recenzija": 162,        // stvarni broj recenzija
  "r_broj_5": 132,                // broj 5-zvezdica
  "r_broj_1": 5,                  // broj 1-zvezdica
  "r_udio_5": 0.815,              // udeo petica

  "r_godisnji": [                 // BUCKETING: godisnji agregati (Upit 3)
    { "godina": 2019, "prosj": 4.68, "broj": 28 },
    { "godina": 2020, "prosj": 4.72, "broj": 31 },
    { "godina": 2021, "prosj": 4.69, "broj": 25 }
  ],

  "r_mesecni": [                  // BUCKETING: mesecni agregati (Upit 2)
    { "mesec": 1, "prosj": 4.71, "broj": 12 },
    { "mesec": 6, "prosj": 4.65, "broj": 18 }
  ]
}
```

Sva polja koja pocinju sa `r_` racuna skripta `v2/restruktuiraj.py`. Trajanje: ~3-4 min.

## Indeksi

### Na originalnim kolekcijama (`v2/create_indexes.py`)

| Indeks | Kolekcija | Polja | Svrha |
|---|---|---|---|
| `ix_business_id` | business | business_id | $lookup target (Upit 1, 3, 4) |
| `ix_open_cat` | business | is_open, categories | filter (Upit 3, 5) |
| `ix_u_review_count` | user | review_count | filter korisnika (Upit 4) |
| `ix_u_yelping_since` | user | yelping_since | analiza iskustva korisnika |
| `ix_r_business_id` | review | business_id | $group / $lookup (Upit 1, 3, 4) |
| `ix_r_user_id` | review | user_id | grupisanje po korisniku (Upit 4) |

### Na business_enriched (`v2/restruktuiraj.py`)

| Indeks | Polja | Svrha |
|---|---|---|
| `ix_be_business_id` | business_id | $lookup (Upit 4) |
| `ix_be_open_cat` | is_open, categories | filter (Upit 1, 5) |
| `ix_be_city_cat` | city, categories | filter po gradu |
| `ix_be_broj_rec` | r_broj_recenzija | filter aktivnosti (Upit 1, 3, 5) |
| `ix_be_ocena` | r_stvarna_ocena | sortiranje po oceni |

## Koji upit koristi koju tehniku

| Upit | Tehnika optimizacije |
|---|---|
| 1 — Top 3 po gradu i kategoriji | Computed (`r_stvarna_ocena`) + indeks `ix_be_open_cat`; eliminisan $lookup nad recenzijama |
| 2 — Sezona posete po gradu | Bucketing (`r_mesecni`) — mesecni agregati vec izracunati; eliminisan $lookup nad 7M recenzija |
| 3 — Beauty & Spa poboljsanje | Bucketing (`r_godisnji`) + Computed; eliminisan $lookup nad 7M recenzija |
| 4 — Omiljena destinacija | $lookup na `business_enriched` uz `ix_be_business_id` + `ix_r_user_id` |
| 5 — Nocni izlazak | Computed (`r_stvarna_ocena`) + `ix_be_open_cat`; filter `r_broj_recenzija` smanjuje skup pre $unwind |

## Trade-offs

**Dobitak:** visestruko brzi upiti (do ~400x), drasticno manji broj pregledanih
dokumenata, kraci i citljiviji pipeline.

**Cena:** veca redundancija (agregati se cuvaju duplo), veci dokumenti, potreba za
ponovnim racunanjem `business_enriched` ako se `review` menja, jednokratni trosak
pravljenja seme (~3-4 min). Za analitiku (citanje >> pisanje) — isplativo.

**Granica optimizacije:** Upit 5 radi nad malom `business` kolekcijom (150K), pa
indeksiranje donosi ogranicen efekat (~1.5x) jer je usko grlo dvostruki $unwind,
racunica koju indeksi ne ubrzavaju.