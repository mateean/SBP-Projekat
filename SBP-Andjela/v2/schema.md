# v2 — Restrukturirana šema (sa indeksima)

Druga verzija šeme dobijena je primjenom **četiri MongoDB design pattern-a** nad sirovom v1 šemom, sa ciljem ubrzanja analitičkih upita. Logika upita ostaje ista; mijenja se struktura podataka koja stoji iza.

## Pregled tehnika optimizacije

| Tehnika | Šta radi | Primjer u v2 |
|---|---|---|
| **Indeksiranje** | B-tree strukture nad ključnim poljima | `ix_r_business_id`, `ix_be_city_cat`, itd. |
| **Computed Pattern** | Predračunati agregati u dokumentu | `r_stvarna_ocjena`, `r_broj_recenzija` |
| **Embedded Pattern (Bucketing)** | Ugniježdeni nizovi sa pred-grupisanim podacima | `r_godisnji: [{godina, prosj, broj}, ...]` |
| **Denormalizacija** | Podaci iz dvije kolekcije spojeni u jednu | `business_enriched` |

## Nova kolekcija: business_enriched

Glavna inovacija v2 šeme je nova kolekcija `business_enriched` sa **150 346 dokumenata** (isto kao `business`), ali svaki dokument sadrži **i originalna business polja i predračunate agregate iz review kolekcije**.

### Struktura jednog dokumenta

```json
{
  "_id": ObjectId("..."),

  // ORIGINALNA BUSINESS POLJA (kao u v1) 
  "business_id": "Pns2l4eNsfO8kk83dixA6A",
  "name": "Abby Rappoport, LAC, CMQ",
  "city": "Santa Barbara",
  "state": "CA",
  "categories": "Doctors, Traditional Chinese Medicine, ...",
  "stars": 5.0,
  "review_count": 7,
  "is_open": 0,
  "attributes": { ... },
  "hours": { ... },

  //  COMPUTED PATTERN — predračunati osnovni agregati 
  "r_stvarna_ocjena": 4.685,           // prosjek iz svih recenzija
  "r_broj_recenzija": 162,             // stvarni broj recenzija
  "r_prosj_useful": 1.024,             // prosječan useful score
  "r_prosj_funny": 0.452,
  "r_prosj_cool": 0.681,
  "r_prosj_duzina": 504.4,             // prosječna dužina teksta recenzije

  // COMPUTED PATTERN — polarizacija 
  "r_broj_1": 5,                       // broj 1-zvjezdičnih recenzija
  "r_broj_2": 3,
  "r_broj_3": 4,
  "r_broj_4": 18,
  "r_broj_5": 132,
  "r_udio_1_2": 0.049,
  "r_udio_3_4": 0.136,
  "r_udio_5": 0.815,
  "r_indeks_polarizacije": 0.864,

  // BUCKETING PATTERN — godišnji agregati kao ugniježdeni niz 
  "r_godisnji": [
    { "godina": 2017, "prosj": 4.71, "broj": 21 },
    { "godina": 2018, "prosj": 4.65, "broj": 34 },
    { "godina": 2019, "prosj": 4.68, "broj": 28 },
    { "godina": 2020, "prosj": 4.72, "broj": 31 },
    { "godina": 2021, "prosj": 4.69, "broj": 25 },
    { "godina": 2022, "prosj": 4.71, "broj": 23 }
  ],

  // COMPUTED PATTERN — sezonalni agregati 
  "r_broj_ljeto": 45,                  // recenzije u jun/jul/avgust
  "r_broj_zima": 38,                   // recenzije u dec/jan/feb
  "r_broj_ljeto_lose": 2,              // od ljetnih, koliko je 1-2★
  "r_broj_zima_lose": 1,
  "r_udio_lose_ljeto": 0.044,
  "r_udio_lose_zima": 0.026,

  // COMPUTED PATTERN — trend (recent vs older) 
  "r_recent_avg": 4.70,                // prosjek 2020+
  "r_recent_broj": 79,
  "r_older_avg": 4.68,                 // prosjek do 2019
  "r_older_broj": 83,
  "r_pad_u_recent": -0.02,             // negativno = poboljšanje, pozitivno = pad

  "r_broj_atributa": 3                 // koliko atributa biznis ima
}
```

**Sva polja koja počinju sa `r_`** su izračunata tokom procesa restrukturiranja (skripta `v2/restruktuiraj.py`) iz `review` kolekcije. Trajanje procesa: oko 2 minuta.

## Indeksi

### Indeksi na originalnim v1 kolekcijama

Ovi indeksi su dodati za upite koji nastavljaju da koriste originalnu šemu (npr. Upit 1 koristi `review_sample`).

| Indeks | Kolekcija | Polja | Svrha |
|---|---|---|---|
| `ix_business_id` | business | business_id | $lookup target |
| `ix_open_cat` | business | is_open, categories | Filter restorana |
| `ix_city_cat` | business | city, categories | Grupisanje po gradu |
| `ix_review_count` | business | review_count | Filter aktivnosti |
| `ix_r_business_id` | review | business_id | $group |
| `ix_r_biz_stars` | review | business_id, stars | Agregati sa filterom |
| `ix_r_biz_date` | review | business_id, date | Vremenska analiza |
| `ix_rs_business_id` | review_sample | business_id | Upit 1 |

### Indeksi na business_enriched kolekciji

| Indeks | Polja | Svrha |
|---|---|---|
| `ix_be_business_id` | business_id | Spajanje (ako bi se koristilo) |
| `ix_be_open_cat` | is_open, categories | Filter za upite 2, 5 |
| `ix_be_city_cat` | city, categories | Filter za upit 4 |
| `ix_be_broj_rec` | r_broj_recenzija | Filter za upite 3, 5 |
| `ix_be_ocjena` | r_stvarna_ocjena | Sortiranje za upit 4 |

## Šta gdje koristi koju tehniku

| Upit | Tehnika optimizacije |
|---|---|
| 1 — Benchmark biznisa | **Samo indeksi** (radi nad review_sample i business) |
| 2 — Uticaj atributa | Restrukturiranje (computed) + indeksi |
| 3 — Trajektorija | **Bucketing** (r_godisnji niz) + computed (r_pad_u_recent) + indeksi |
| 4 — TOP vs DNO | Restrukturiranje (r_stvarna_ocjena) + indeksi |
| 5 — Profil rizičnih | **Sve tehnike kombinovane** — eliminisana dva prolaza kroz 7M recenzija |

## Trade-offs nove šeme

**Šta dobijamo:**
- Vrijeme izvršavanja: 60-155x ubrzanje po upitu (vidi tabelu u README-u)
- Broj pregledanih dokumenata: za Upit 3 — 7M → 15K (smanjenje 457x)
- Čitljivost upita: pipeline je kraći i jasniji jer ne treba računati agregate u realnom vremenu

**Šta gubimo:**
- Veća redundancija — agregati su predračunati i čuvaju se duplo
- Veličina dokumenta business_enriched je veća od originalnog business
- Ako se review kolekcija mijenja, business_enriched treba ponovo izračunati
- Inicijalno pravljenje šeme traje 2 minuta (jednokratni trošak)

Za analitičke upite ovog tipa (čitanje >> pisanje), kompromis je jasno opravdan.