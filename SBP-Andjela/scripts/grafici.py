# Skripta za generisanje grafika poredjenja v1 vs v2

import matplotlib.pyplot as plt
import numpy as np

# Podaci iz nasih mjerenja
upiti = ["Upit 1\nBenchmark", "Upit 2\nAtributi", "Upit 3\nTrajektorija",
         "Upit 4\nTOP/DNO", "Upit 5\nRizicni"]

vremena_v1 = [122561, 44614, 51510, 33683, 86719]  # ms
vremena_v2 = [2248, 672, 333, 412, 921]            # ms

# Broj pregledanih dokumenata (iz explain analize)
docs_v1 = [6990280, 6990280, 6990280, 6990280, 6990280]  # svi koriste 7M review
docs_v2 = [1500000, 34987, 15291, 5852, 63489]           # iz explain analize


# Grafik 1: Vrijeme izvrsavanja

fig, ax = plt.subplots(figsize=(12, 7))

x = np.arange(len(upiti))
sirina = 0.35

bars1 = ax.bar(x - sirina/2, vremena_v1, sirina, label='v1 (sirova sema)', color='#e74c3c', edgecolor='black', linewidth=0.8)
bars2 = ax.bar(x + sirina/2, vremena_v2, sirina, label='v2 (restruktuirano + indeksi)', color='#27ae60', edgecolor='black', linewidth=0.8)

ax.set_xlabel('Upit', fontsize=12, fontweight='bold')
ax.set_ylabel('Vrijeme izvrsavanja', fontsize=12, fontweight='bold')
ax.set_title('Poredjenje vremena izvrsavanja upita: v1 vs v2', fontsize=14, fontweight='bold', pad=15)
ax.set_xticks(x)
ax.set_xticklabels(upiti, fontsize=10)
ax.set_yscale('log')
ax.legend(fontsize=11, loc='upper right')
ax.grid(True, alpha=0.3, axis='y', linestyle='--')

# Vrijednosti i ubrzanja iznad barova
for i, (v1, v2) in enumerate(zip(vremena_v1, vremena_v2)):
    ubrzanje = v1 / v2
    ax.text(i - sirina/2, v1 * 1.15, f'{v1:,} ms', ha='center', fontsize=9, fontweight='bold')
    ax.text(i + sirina/2, v2 * 1.15, f'{v2:,} ms', ha='center', fontsize=9, fontweight='bold', color='#27ae60')
    # Ubrzanje strelica
    ax.annotate(f'{ubrzanje:.0f}x',
                xy=(i, v2 * 3),
                ha='center', fontsize=11, fontweight='bold',
                color='#2c3e50',
                bbox=dict(boxstyle='round,pad=0.3', facecolor='#f1c40f', edgecolor='black'))

plt.tight_layout()
plt.savefig('v2/stats/vrijeme_izvrsavanja.png', dpi=150, bbox_inches='tight')
print("Sacuvan: v2/stats/vrijeme_izvrsavanja.png")
plt.close()


# GRAFIK 2: Broj pregledanih dokumenata

fig, ax = plt.subplots(figsize=(12, 7))

bars1 = ax.bar(x - sirina/2, docs_v1, sirina, label='v1 (sirova review kolekcija, 7M dok.)', color='#e74c3c', edgecolor='black', linewidth=0.8)
bars2 = ax.bar(x + sirina/2, docs_v2, sirina, label='v2 (business_enriched + indeksi)', color='#27ae60', edgecolor='black', linewidth=0.8)

ax.set_xlabel('Upit', fontsize=12, fontweight='bold')
ax.set_ylabel('Broj pregledanih dokumenata (logaritamska skala)', fontsize=12, fontweight='bold')
ax.set_title('Poredjenje broja pregledanih dokumenata: v1 vs v2', fontsize=14, fontweight='bold', pad=15)
ax.set_xticks(x)
ax.set_xticklabels(upiti, fontsize=10)
ax.set_yscale('log')
ax.legend(fontsize=11, loc='upper right')
ax.grid(True, alpha=0.3, axis='y', linestyle='--')

for i, (d1, d2) in enumerate(zip(docs_v1, docs_v2)):
    smanjenje = d1 / d2 if d2 > 0 else 1
    ax.text(i - sirina/2, d1 * 1.15, f'{d1:,}', ha='center', fontsize=9, fontweight='bold')
    ax.text(i + sirina/2, d2 * 1.15, f'{d2:,}', ha='center', fontsize=9, fontweight='bold', color='#27ae60')
    ax.annotate(f'{smanjenje:.0f}x manje',
                xy=(i, d2 * 3),
                ha='center', fontsize=10, fontweight='bold',
                color='#2c3e50',
                bbox=dict(boxstyle='round,pad=0.3', facecolor='#f1c40f', edgecolor='black'))

plt.tight_layout()
plt.savefig('v2/stats/broj_dokumenata.png', dpi=150, bbox_inches='tight')
print("Sacuvan: v2/stats/broj_dokumenata.png")
plt.close()

# GRAFIK 3: Demonstracija indeksa

fig, ax = plt.subplots(figsize=(10, 6))

kategorije = ['BEZ indeksa\n(COLLSCAN)', 'SA indeksom\n(IXSCAN)']
vremena_idx = [23286, 83]
boje = ['#e74c3c', '#27ae60']

bars = ax.bar(kategorije, vremena_idx, color=boje, edgecolor='black', linewidth=1)

ax.set_ylabel('Vrijeme izvrsavanja ', fontsize=12, fontweight='bold')
ax.set_title('Demonstracija efekta indeksa: db.review.find({business_id: ...})', fontsize=13, fontweight='bold', pad=15)
ax.set_yscale('log')
ax.grid(True, alpha=0.3, axis='y', linestyle='--')

# Tekst iznad barova
ax.text(0, 23286 * 1.2, f'23,286 ms\n(pregledao 6,990,280 dok)', ha='center', fontsize=11, fontweight='bold')
ax.text(1, 83 * 1.2, f'83 ms\n(pregledao 175 dok)', ha='center', fontsize=11, fontweight='bold', color='#27ae60')

# Tekst za ubrzanje izmedju barova
ax.annotate('281x brze\n40,000x manje dokumenata',
            xy=(0.5, 1000),
            ha='center', fontsize=13, fontweight='bold',
            color='#2c3e50',
            bbox=dict(boxstyle='round,pad=0.5', facecolor='#f1c40f', edgecolor='black', linewidth=2))

plt.tight_layout()
plt.savefig('v2/stats/demonstracija_indeksa.png', dpi=150, bbox_inches='tight')
print("Sacuvan: v2/stats/demonstracija_indeksa.png")
plt.close()
