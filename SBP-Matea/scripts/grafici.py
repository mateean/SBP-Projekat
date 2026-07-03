# FAZA 6 — Grafici poredjenja v1 vs v2. Pravi 2 PNG fajla u v2/stats/.
#
# Pokretanje:  python3 scripts/grafici.py

import os
import matplotlib.pyplot as plt
import numpy as np

os.makedirs("v2/stats", exist_ok=True)

upiti = ["Upit 1\nTop 3", "Upit 2\nSezona", "Upit 3\nBeauty&Spa",
         "Upit 4\n>10 grad.", "Upit 5\nNocni izl."]

# --- IZMERENE VREDNOSTI ---
vremena_v1 = [67546, 863633, 138197, 301084, 7450]   # ms, v1
vremena_v2 = [3455, 2142, 977, 394, 5062]            # ms, v2

docs_v1 = [6990280, 6990280, 6990280, 6990280, 150346]   # v1
docs_v2 = [150346, 150346, 150346, 6990280, 150346]      # v2
# --------------------------

x = np.arange(len(upiti))
sirina = 0.35


def bar_chart(v1, v2, ylabel, naslov, fajl, oznaka="x"):
    fig, ax = plt.subplots(figsize=(12, 7))
    ax.bar(x - sirina/2, v1, sirina, label="v1 (sirova sema)",
           color="#e74c3c", edgecolor="black", linewidth=0.8)
    ax.bar(x + sirina/2, v2, sirina, label="v2 (restruktuirano + indeksi)",
           color="#27ae60", edgecolor="black", linewidth=0.8)
    ax.set_xlabel("Upit", fontsize=12, fontweight="bold")
    ax.set_ylabel(ylabel, fontsize=12, fontweight="bold")
    ax.set_title(naslov, fontsize=14, fontweight="bold", pad=15)
    ax.set_xticks(x)
    ax.set_xticklabels(upiti, fontsize=10)
    ax.set_yscale("log")
    ax.legend(fontsize=11, loc="upper right")
    ax.grid(True, alpha=0.3, axis="y", linestyle="--")
    for i, (a, b) in enumerate(zip(v1, v2)):
        odnos = a / b if b else 1
        ax.text(i - sirina/2, a * 1.15, f"{a:,}", ha="center", fontsize=9, fontweight="bold")
        ax.text(i + sirina/2, b * 1.15, f"{b:,}", ha="center", fontsize=9, fontweight="bold", color="#27ae60")
        if odnos >= 1.2:
            ax.annotate(f"{odnos:.0f}{oznaka}", xy=(i, b * 3), ha="center", fontsize=11,
                        fontweight="bold", color="#2c3e50",
                        bbox=dict(boxstyle="round,pad=0.3", facecolor="#f1c40f", edgecolor="black"))
    plt.tight_layout()
    plt.savefig(fajl, dpi=150, bbox_inches="tight")
    print(f"Sacuvan: {fajl}")
    plt.close()


bar_chart(vremena_v1, vremena_v2,
          "Vreme izvrsavanja [ms] (log skala)",
          "Poredjenje vremena izvrsavanja: v1 vs v2",
          "v2/stats/vrijeme_izvrsavanja.png", oznaka="x")

bar_chart(docs_v1, docs_v2,
          "Broj pregledanih dokumenata (log skala)",
          "Poredjenje broja pregledanih dokumenata: v1 vs v2",
          "v2/stats/broj_dokumenata.png", oznaka="x manje")

print("\n=== Grafici gotovi ===")