"""
main.py
=======
Punto di ingresso del progetto: genera i lotti produttivi, esegue la
simulazione e produce un report riassuntivo (CSV) e alcuni grafici (PNG).

Uso:
    python main.py

Per cambiare scenario (numero di lavoratori, rese, capacità, ecc.) modificare
i valori in config.py e rilanciare lo script.
"""

import random
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from config import CONFIG, OUTPUT_TYPES
from models import genera_lotti
from simulation import esegui_simulazione
from report_xlsx import scrivi_report_excel


def imposta_seed(config):
    seed = config.get("seed")
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)


def costruisci_report(lotti_completati, output_types):
    righe = []
    for l in lotti_completati:
        righe.append({
            "id_lotto": l.id,
            "coltura": l.coltura,
            "sequenza": l.sequenza,
            "superficie_ettari": l.superficie_ettari,
            "quantita_prevista": l.quantita_prevista,
            "quantita_effettiva": l.quantita_effettiva,
            "unita_misura": l.unita_misura,
            "giorno_arrivo": l.giorno_arrivo,
            "inizio_produzione": round(l.inizio_produzione, 2),
            "fine_produzione": round(l.fine_produzione, 2),
            "tempo_totale_giorni": l.tempo_totale_giorni,
        })
    if not righe:
        return pd.DataFrame()
    return pd.DataFrame(righe).sort_values("fine_produzione").reset_index(drop=True)


def stampa_riepilogo(df, lotti_totali, config, risorse):
    print("=" * 72)
    print("RIEPILOGO SIMULAZIONE PROCESSO PRODUTTIVO - SETTORE PRIMARIO")
    print("=" * 72)
    print(f"Orizzonte simulato: {config['durata_simulazione_giorni']} giorni")
    print(f"Lotti generati:    {lotti_totali}")
    print(f"Lotti completati:  {len(df)} "
          f"({lotti_totali - len(df)} non completati entro la fine della simulazione)\n")

    if df.empty:
        print("Nessun lotto completato: prova ad aumentare 'durata_simulazione_giorni' "
              "o le risorse disponibili in config.py.")
        return

    riepilogo = df.groupby("coltura").agg(
        n_lotti=("id_lotto", "count"),
        superficie_totale_ha=("superficie_ettari", "sum"),
        produzione_totale=("quantita_effettiva", "sum"),
        tempo_medio_ciclo_giorni=("tempo_totale_giorni", "mean"),
    ).round(2)
    print(riepilogo, "\n")

    print(f"Produzione complessiva:        {df['quantita_effettiva'].sum():.1f} quintali")
    print(f"Tempo medio di ciclo produttivo: {df['tempo_totale_giorni'].mean():.2f} giorni")
    print(f"Livello finale magazzino:       {risorse['magazzino'].livello:.1f} quintali "
          f"(capacità: {risorse['magazzino'].capacita})")
    if risorse["magazzino"].quantita_perse_per_spazio > 0:
        print(f"Quantità NON stoccata per mancanza di spazio: "
              f"{risorse['magazzino'].quantita_perse_per_spazio:.1f} quintali")
    print("=" * 72)


def genera_grafici(df, stats, output_path_prefix="output_simulazione"):
    if df.empty:
        return

    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    palette = ["#4C72B0", "#DD8452", "#55A868", "#8172B2"]

    # 1. Produzione totale per coltura
    produzione = df.groupby("coltura")["quantita_effettiva"].sum().sort_values(ascending=False)
    axes[0, 0].bar(produzione.index, produzione.values, color=palette[: len(produzione)])
    axes[0, 0].set_title("Produzione totale per coltura")
    axes[0, 0].set_ylabel("Quantità (quintali)")

    # 2. Tempo di ciclo medio per coltura
    tempo_medio = df.groupby("coltura")["tempo_totale_giorni"].mean().sort_values(ascending=False)
    axes[0, 1].bar(tempo_medio.index, tempo_medio.values, color="#8172B2")
    axes[0, 1].set_title("Tempo medio di ciclo produttivo per coltura")
    axes[0, 1].set_ylabel("Giorni")

    # 3. Completamento dei lotti nel tempo
    for coltura, gruppo in df.groupby("coltura"):
        axes[1, 0].scatter(gruppo["fine_produzione"], gruppo["quantita_effettiva"], label=coltura)
    axes[1, 0].set_title("Completamento dei lotti nel tempo")
    axes[1, 0].set_xlabel("Giorno di simulazione")
    axes[1, 0].set_ylabel("Quantità raccolta (quintali)")
    axes[1, 0].legend()

    # 4. Livello di magazzino nel tempo
    if stats["magazzino_nel_tempo"]:
        tempi, livelli = zip(*stats["magazzino_nel_tempo"])
        axes[1, 1].plot(tempi, livelli, color="#C44E52")
    axes[1, 1].set_title("Livello di magazzino nel tempo")
    axes[1, 1].set_xlabel("Giorno di simulazione")
    axes[1, 1].set_ylabel("Quintali stoccati")

    plt.tight_layout()
    plt.savefig(f"{output_path_prefix}.png", dpi=150)
    plt.close(fig)
    print(f"\nGrafici salvati in: {output_path_prefix}.png")


def main():
    imposta_seed(CONFIG)

    lotti = genera_lotti(OUTPUT_TYPES, CONFIG)
    print(f"Generati {len(lotti)} lotti produttivi casuali su {len(OUTPUT_TYPES)} colture "
          f"e {len(set(v['sequenza'] for v in OUTPUT_TYPES.values()))} sequenze produttive.\n")

    risorse, stats = esegui_simulazione(CONFIG, OUTPUT_TYPES, lotti)

    df = costruisci_report(stats["completati"], OUTPUT_TYPES)
    stampa_riepilogo(df, len(lotti), CONFIG, risorse)

    if not df.empty:
        df.to_csv("report_simulazione.csv", index=False)
        print("\nDettaglio lotti salvato in: report_simulazione.csv")

        percorso_excel = scrivi_report_excel(df, risorse, CONFIG, OUTPUT_TYPES)
        if percorso_excel:
            print(f"Report Excel formattato salvato in: {percorso_excel}")

    genera_grafici(df, stats)


if __name__ == "__main__":
    main()
