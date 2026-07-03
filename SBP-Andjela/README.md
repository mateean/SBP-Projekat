## Realizacija

### Faza 1 — Inicijalna priprema podataka

Python skripta `scripts/ucitaj.py` (uz biblioteku `pymongo`) parsira JSON fajlove i ubacuje ih u MongoDB. Korištene su batch operacije od 1000 dokumenata za efikasnost. Rezultat: tri kolekcije u bazi `yelp` na lokalnom MongoDB serveru.

### Faza 2 — Pisanje upita (v1, sirova šema)

Svih 5 upita napisano je kao MongoDB aggregation pipeline. Svaki upit ima minimum 4 etape, mjereno preko Python `time.time()` i MongoDB `.explain("executionStats")`. Upiti rade nad sirovim kolekcijama (`business`, `review`, `review_sample`) bez ikakvih indeksa.

### Faza 3 — Analiza performansi (uska grla)

Glavna uska grla identifikovana u v1 verziji:
1. **`$lookup` bez indeksa** — full collection scan business kolekcije za svaki dokument iz review
2. **`$group` po `business_id` nad 7M recenzija** — bez indeksa MongoDB radi COLLSCAN
3. **Dvostruki prolaz kroz `review`** u Upitu 5 — sezonalni + osnovni agregati

### Faza 4 — Optimizacija (indeksiranje + restrukturiranje)

Primijenjene su četiri standardne MongoDB tehnike optimizacije:

#### Tehnika 1: Indeksiranje
Skripta `v2/create_indexes.py` kreira 8 B-tree indeksa:

| Indeks | Kolekcija | Polja |
|---|---|---|
| `ix_business_id` | business | business_id |
| `ix_open_cat` | business | is_open + categories |
| `ix_city_cat` | business | city + categories |
| `ix_review_count` | business | review_count |
| `ix_r_business_id` | review | business_id |
| `ix_r_biz_stars` | review | business_id + stars |
| `ix_r_biz_date` | review | business_id + date |
| `ix_rs_business_id` | review_sample | business_id |

#### Tehnika 2: Computed Pattern (Proračunavanje)
Skripta `v2/restruktuiraj.py` kreira novu kolekciju `business_enriched` sa unaprijed izračunatim agregatima recenzija (`r_stvarna_ocjena`, `r_broj_recenzija`, `r_udio_5`, `r_prosj_useful`, itd.). Time se eliminiše potreba da se prolazi kroz 7M recenzija pri svakom upitu.

#### Tehnika 3: Embedded Pattern (Ugnježđavanje, Bucketing)
Niz `r_godisnji` u svakom business dokumentu predstavlja godišnje agregate kao listu pod-dokumenata `{godina, prosj, broj}`. Time je eliminisano grupisanje po vremenu — podaci su unaprijed "baketirani".

### Faza 4 — Optimizacija (indeksiranje + restrukturiranje)

Primijenjene su četiri standardne MongoDB tehnike optimizacije:

#### Tehnika 1: Indeksiranje
Skripta `v2/create_indexes.py` kreira ukupno 13 B-tree indeksa:

**Na originalnim v1 kolekcijama (8 indeksa):**

| Indeks | Kolekcija | Polja |
|---|---|---|
| `ix_business_id` | business | business_id |
| `ix_open_cat` | business | is_open + categories |
| `ix_city_cat` | business | city + categories |
| `ix_review_count` | business | review_count |
| `ix_r_business_id` | review | business_id |
| `ix_r_biz_stars` | review | business_id + stars |
| `ix_r_biz_date` | review | business_id + date |
| `ix_rs_business_id` | review_sample | business_id |

**Na restrukturiranoj business_enriched kolekciji (5 indeksa):**

| Indeks | Polja |
|---|---|
| `ix_be_business_id` | business_id |
| `ix_be_open_cat` | is_open + categories |
| `ix_be_city_cat` | city + categories |
| `ix_be_broj_rec` | r_broj_recenzija |
| `ix_be_ocjena` | r_stvarna_ocjena |

#### Tehnika 2: Computed Pattern (Proračunavanje)
Skripta `v2/restruktuiraj.py` kreira novu kolekciju `business_enriched` sa unaprijed izračunatim agregatima recenzija (`r_stvarna_ocjena`, `r_broj_recenzija`, `r_udio_5`, `r_prosj_useful`, itd.). Time se eliminiše potreba da se prolazi kroz 7M recenzija pri svakom upitu.

#### Tehnika 3: Embedded Pattern (Ugnježđavanje, Bucketing)
Niz `r_godisnji` u svakom business dokumentu predstavlja godišnje agregate kao listu pod-dokumenata `{godina, prosj, broj}`. Time je eliminisano grupisanje po vremenu — podaci su unaprijed "baketirani".

#### Tehnika 4: Denormalizacija
Podaci koji su u v1 živjeli u dvije kolekcije (`business` i `review`) su u v2 spojeni u jednu (`business_enriched`). Cijena je veća redundancija i veličina dokumenta, dobit je dramatična brzina čitanja.

### Faza 5 — Prerada upita za novu šemu

Svaki upit prepravljen je da koristi `business_enriched` kolekciju i nove indekse. Dodatno, v2 verzije Upita 2, 4 i 5 su prepravljene da budu **čisti MongoDB aggregate pipeline-ovi** bez Python merge-a. Ovo omogućava da MongoDB `.explain("executionStats")` obuhvati cijeli posao upita, a ne samo dio.

### Faza 6 — Uporedna analiza performansi

Mjerenja su rađena na dva načina:
1. **Python `time.time()`** — vrijeme koje korisnik osjeti (uključuje mrežu, deserijalizaciju)
2. **MongoDB `.explain("executionStats")`** — server-side vrijeme i broj pregledanih dokumenata

Skripta `scripts/explain_analiza.py` pokreće explain nad svim upitima i mjeri:
- `executionTimeMillis` — server-side vrijeme
- `totalDocsExamined` — broj pregledanih dokumenata
- `totalKeysExamined` — broj korišćenih indeks ključeva
- Stage tipovi (IXSCAN, COLLSCAN)

Skripta `scripts/grafici.py` generiše 3 PNG grafika koristeći matplotlib (log skala):
- `vrijeme_izvrsavanja.png` — poređenje vremena v1 vs v2
- `broj_dokumenata.png` — poređenje broja pregledanih dokumenata
- `demonstracija_indeksa.png` — direktna usporedba `find()` sa i bez indeksa

**Rezultati (Python timing):**

| Upit | v1 [ms] | v2 [ms] | Ubrzanje | Tehnika |
|---|---:|---:|---:|---|
| 1 — Benchmark | 122 561 | 2 248 | **55x** | Indeksi |
| 2 — Atributi | 44 614 | 672 | **66x** | Restrukturiranje + indeksi |
| 3 — Trajektorija | 51 510 | 333 | **155x** | Bucketing + computed + indeksi |
| 4 — TOP/DNO | 33 683 | 412 | **82x** | Restrukturiranje + indeksi |
| 5 — Rizični | 86 719 | 921 | **94x** | Sve tehnike kombinovane |
| **Ukupno** | **339 087** (5.7 min) | **4 586** (4.6 s) | **~74x** | |

**Rezultati iz `.explain("executionStats")` (server-side, iz MongoDB):**

| Upit | v1 docs pregledano | v2 docs pregledano | Smanjenje |
|---|---:|---:|---:|
| 3 | 6 990 280 (COLLSCAN) | 15 291 (IXSCAN) | **457x** |
| Find by business_id | 6 990 280 (23 286 ms) | 175 (83 ms) | **281x brže** |

### Faza 7 — Vizualizacija u Metabase-u

Rezultati svih 5 upita vizualizovani su u alatu Metabase (v0.50.20).
Metabase se povezuje direktno na lokalnu MongoDB bazu (`localhost:27017`)
i izvršava upite u realnom vremenu.

Napravljene vizualizacije:
1. **TOP 15 gradova po broju biznisa** (kontekst) — Bar chart
2. **Upit 1 — Benchmark biznisa** — Bar chart sa odstupanjem od prosjeka grupe
3. **Upit 2 — Uticaj atributa na ocjenu** — Row chart, 10 atributa sortiranih po ocjeni
4. **Upit 3 — Trajektorija biznisa u padu** — Line chart, 3 biznisa kroz godine
5. **Upit 4 — TOP vs DNO restorana** — Grouped bar chart po gradovima
6. **Upit 5 — Profil rizicnih biznisa** — Grouped bar chart aktivni vs zatvoreni

