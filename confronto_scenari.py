"""
confronto_scenari.py
=====================
Confronta più SCENARI produttivi (poche/molte risorse, siccità, annata
favorevole...) con un approccio statisticamente corretto: REPLICHE MONTE
CARLO con intervalli di confidenza e confronto APPAIATO rispetto allo
scenario base.

Perché non basta una sola esecuzione per scenario
-------------------------------------------------
Ogni esecuzione genera lotti casuali (superfici, rese, giorni di arrivo).
Con un solo campione per scenario non si può dire se una differenza tra
due barre sia un effetto reale o solo "fortuna" dei lotti estratti.
Qui ogni scenario viene quindi eseguito N_REPLICHE volte.

Common random numbers (confronto equo)
--------------------------------------
Dentro ogni replica TUTTI gli scenari usano lo stesso seed, quindi
partono dagli stessi lotti. Tra una replica e l'altra il seed cambia.
Così la differenza (scenario - base) calcolata replica per replica
isola l'effetto dello scenario dalla variabilità casuale dei lotti.

Cosa produce
------------
  confronto_scenari.csv             media, deviazione std e IC 95% per scenario
  confronto_scenari_differenze.csv  differenza media vs base (appaiata) con IC 95%
  confronto_scenari_repliche.csv    risultati grezzi di ogni replica
  confronto_scenari.png             metriche per scenario con barre d'errore (IC 95%)
  confronto_scenari_differenze.png  differenza rispetto al base con IC 95%

Nota sul tempo di ciclo
-----------------------
Il tempo medio di ciclo è calcolato SOLO sui lotti completati entro la
fine della simulazione. Se uno scenario lascia lotti non completati
(es. poche risorse), quei lotti non entrano nella media, che quindi può
risultare migliore del reale. Per questo va letto insieme al tasso di
completamento.

Uso:
    python confronto_scenari.py
"""

import copy
import math
import random
import time

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from config import CONFIG as CONFIG_BASE, OUTPUT_TYPES as OUTPUT_TYPES_BASE
from models import genera_lotti
from simulation import esegui_simulazione

# --- Parametri del confronto ---------------------------------------------
N_REPLICHE = 30        # numero di esecuzioni per ogni scenario (più alto = stime più precise)
SEED_INIZIALE = 1000   # int per risultati riproducibili; None = seed diverso a ogni lancio

NOME_BASE = "Base (anno normale)"

# Metriche analizzate: chiave -> (etichetta asse, titolo grafico)
METRICHE = {
    "produzione_totale_quintali": ("Quintali", "Produzione totale"),
    "tasso_completamento_pct": ("% di lotti completati", "Tasso di completamento"),
    "tempo_medio_ciclo_giorni": ("Giorni", "Tempo medio di ciclo (solo lotti completati)"),
}


# --- Definizione degli scenari -------------------------------------------
# Ognuno parte da una copia indipendente della configurazione di base e
# modifica solo ciò che serve a rappresentare quello scenario.

def scenario_base():
    cfg, out = copy.deepcopy(CONFIG_BASE), copy.deepcopy(OUTPUT_TYPES_BASE)
    # Più lotti rispetto al run singolo di main.py: con pochi lotti l'attesa
    # delle risorse è trascurabile, con più lotti in parallelo il collo di
    # bottiglia diventa misurabile. Identico per TUTTI gli scenari.
    cfg["lotti_per_coltura"] = {"min": 10, "max": 16}
    # Magazzino praticamente illimitato: isola l'effetto della variabile
    # testata da eventuali limiti di stoccaggio.
    cfg["risorse"]["capacita_magazzino_quintali"] = 10 ** 9
    return cfg, out


def scenario_poche_risorse():
    cfg, out = scenario_base()
    cfg["risorse"]["lavoratori_campo"] = 1
    cfg["risorse"]["macchinari_raccolta"] = 1
    cfg["risorse"]["tecnici_serra"] = 1
    return cfg, out


def scenario_molte_risorse():
    cfg, out = scenario_base()
    cfg["risorse"]["lavoratori_campo"] = 12
    cfg["risorse"]["macchinari_raccolta"] = 4
    cfg["risorse"]["tecnici_serra"] = 6
    return cfg, out


def scenario_siccita():
    cfg, out = scenario_base()
    for parametri in out.values():
        parametri["resa_per_ettaro"]["media"] *= 0.65  # -35% di resa per siccità
    return cfg, out


def scenario_anno_ottimale():
    cfg, out = scenario_base()
    for parametri in out.values():
        parametri["resa_per_ettaro"]["media"] *= 1.20  # +20% di resa (annata favorevole)
    return cfg, out


# Nome mostrato nei grafici/tabelle -> funzione che costruisce (config, output_types)
SCENARI = {
    NOME_BASE: scenario_base,
    "Poche risorse": scenario_poche_risorse,
    "Molte risorse": scenario_molte_risorse,
    "Siccità (-35% resa)": scenario_siccita,
    "Anno ottimale (+20% resa)": scenario_anno_ottimale,
}


# --- Statistica ------------------------------------------------------------
# Valori critici t di Student (due code, 95%) per gradi di libertà 1..30;
# oltre 30 si usa l'approssimazione normale (1.96). Tabella interna per
# non richiedere la libreria scipy.
_T_95 = {
    1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
    8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145,
    15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086,
    21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064, 25: 2.060, 26: 2.056,
    27: 2.052, 28: 2.048, 29: 2.045, 30: 2.042,
}


def media_e_ic95(valori):
    """Ritorna (media, deviazione standard, semi-ampiezza IC 95%)."""
    v = np.array([x for x in valori if x is not None and not (isinstance(x, float) and math.isnan(x))],
                 dtype=float)
    n = len(v)
    if n == 0:
        return float("nan"), float("nan"), float("nan")
    media = float(v.mean())
    if n == 1:
        return media, 0.0, float("nan")
    dev_std = float(v.std(ddof=1))
    t = _T_95.get(n - 1, 1.96)
    return media, dev_std, t * dev_std / math.sqrt(n)


# --- Esecuzione ------------------------------------------------------------

def esegui_scenario(funzione_scenario, seed):
    """Esegue UNA replica di uno scenario con il seed dato e ritorna le metriche."""
    random.seed(seed)
    np.random.seed(seed)

    cfg, out = funzione_scenario()
    lotti = genera_lotti(out, cfg)
    _, stats = esegui_simulazione(cfg, out, lotti)

    completati = stats["completati"]
    tempi = [l.tempo_totale_giorni for l in completati]
    return {
        "lotti_generati": len(lotti),
        "lotti_completati": len(completati),
        "produzione_totale_quintali": sum(l.quantita_effettiva for l in completati),
        "tasso_completamento_pct": 100.0 * len(completati) / len(lotti) if lotti else float("nan"),
        "tempo_medio_ciclo_giorni": sum(tempi) / len(tempi) if tempi else float("nan"),
    }


def esegui_repliche(seed_iniziale):
    """Esegue tutti gli scenari per N_REPLICHE repliche. Ritorna un DataFrame grezzo."""
    righe = []
    for r in range(N_REPLICHE):
        seed = seed_iniziale + r  # stesso seed per tutti gli scenari DENTRO la replica
        for nome, funzione in SCENARI.items():
            metriche = esegui_scenario(funzione, seed)
            righe.append({"replica": r + 1, "seed": seed, "scenario": nome, **metriche})
    return pd.DataFrame(righe)


def riepilogo_per_scenario(df):
    righe = []
    for nome in SCENARI:
        sotto = df[df["scenario"] == nome]
        riga = {"scenario": nome, "repliche": len(sotto)}
        for chiave in METRICHE:
            m, sd, ic = media_e_ic95(sotto[chiave])
            riga[f"{chiave}_media"] = round(m, 2)
            riga[f"{chiave}_dev_std"] = round(sd, 2)
            riga[f"{chiave}_ic95"] = round(ic, 2)
        righe.append(riga)
    return pd.DataFrame(righe)


def differenze_vs_base(df):
    """Differenza appaiata (scenario - base) replica per replica, con IC 95%."""
    base = df[df["scenario"] == NOME_BASE].set_index("replica")
    righe = []
    for nome in SCENARI:
        if nome == NOME_BASE:
            continue
        altro = df[df["scenario"] == nome].set_index("replica")
        riga = {"scenario": nome}
        for chiave in METRICHE:
            diff = (altro[chiave] - base[chiave]).dropna()
            m, _, ic = media_e_ic95(diff)
            riga[f"{chiave}_diff_media"] = round(m, 2)
            riga[f"{chiave}_diff_ic95"] = round(ic, 2)
            # La differenza è "significativa" se l'IC 95% non contiene lo zero
            riga[f"{chiave}_significativa"] = bool(abs(m) > ic) if not math.isnan(ic) else False
        righe.append(riga)
    return pd.DataFrame(righe)


# --- Grafici ---------------------------------------------------------------

COLORE_BASE = "#7F7F7F"
COLORE_ALTRI = "#4C72B0"


def grafico_metriche(riepilogo, output_path="confronto_scenari.png"):
    fig, assi = plt.subplots(1, len(METRICHE), figsize=(5.2 * len(METRICHE), 5.6))
    nomi = list(riepilogo["scenario"])
    colori = [COLORE_BASE if n == NOME_BASE else COLORE_ALTRI for n in nomi]

    for ax, (chiave, (etichetta, titolo)) in zip(assi, METRICHE.items()):
        medie = riepilogo[f"{chiave}_media"]
        ic = riepilogo[f"{chiave}_ic95"].fillna(0)
        ax.bar(nomi, medie, yerr=ic, capsize=5, color=colori, edgecolor="none",
               error_kw={"elinewidth": 1.4, "ecolor": "#222222"})
        ax.set_title(titolo, fontsize=11)
        ax.set_ylabel(etichetta)
        ax.spines[["top", "right"]].set_visible(False)
        ax.yaxis.grid(True, alpha=0.3)
        ax.set_axisbelow(True)
        plt.setp(ax.get_xticklabels(), rotation=25, ha="right")

    fig.suptitle(f"Confronto scenari: media su {N_REPLICHE} repliche, barre d'errore = IC 95%",
                 fontsize=12)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close(fig)


def grafico_differenze(diff, output_path="confronto_scenari_differenze.png"):
    fig, assi = plt.subplots(1, len(METRICHE), figsize=(5.2 * len(METRICHE), 4.6))
    nomi = list(diff["scenario"])
    posizioni = np.arange(len(nomi))

    for ax, (chiave, (etichetta, titolo)) in zip(assi, METRICHE.items()):
        medie = diff[f"{chiave}_diff_media"].to_numpy()
        ic = diff[f"{chiave}_diff_ic95"].fillna(0).to_numpy()
        significative = diff[f"{chiave}_significativa"].to_numpy()
        colori = ["#C44E52" if s else "#B0B0B0" for s in significative]

        ax.barh(posizioni, medie, xerr=ic, capsize=4, color=colori,
                error_kw={"elinewidth": 1.4, "ecolor": "#222222"})
        ax.axvline(0, color="#222222", linewidth=1)
        ax.set_yticks(posizioni)
        ax.set_yticklabels(nomi)
        ax.invert_yaxis()
        ax.set_title(f"{titolo}\n(differenza vs base)", fontsize=10.5)
        ax.set_xlabel(etichetta)
        ax.spines[["top", "right"]].set_visible(False)
        ax.xaxis.grid(True, alpha=0.3)
        ax.set_axisbelow(True)

    fig.suptitle("Differenza rispetto allo scenario base (appaiata). "
                 "Rosso = l'IC 95% non contiene lo zero", fontsize=11.5)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close(fig)


# --- Main ------------------------------------------------------------------

def main():
    seed_iniziale = SEED_INIZIALE if SEED_INIZIALE is not None else int(time.time()) % 10_000_000
    print(f"Confronto di {len(SCENARI)} scenari, {N_REPLICHE} repliche ciascuno "
          f"(seed iniziale = {seed_iniziale})\n")

    df = esegui_repliche(seed_iniziale)
    riepilogo = riepilogo_per_scenario(df)
    diff = differenze_vs_base(df)

    # Tabella leggibile a console: "media ± IC95"
    leggibile = pd.DataFrame({"scenario": riepilogo["scenario"]})
    for chiave, (_, titolo) in METRICHE.items():
        leggibile[chiave] = [
            f"{m:.1f} ± {ic:.1f}"
            for m, ic in zip(riepilogo[f"{chiave}_media"], riepilogo[f"{chiave}_ic95"].fillna(0))
        ]
    print("Media ± IC 95% per scenario")
    print(leggibile.to_string(index=False))

    print("\nDifferenza vs base (media ± IC 95%) - '*' = differenza statisticamente chiara")
    testo = pd.DataFrame({"scenario": diff["scenario"]})
    for chiave in METRICHE:
        testo[chiave] = [
            f"{m:+.1f} ± {ic:.1f}{' *' if s else ''}"
            for m, ic, s in zip(diff[f"{chiave}_diff_media"],
                                diff[f"{chiave}_diff_ic95"].fillna(0),
                                diff[f"{chiave}_significativa"])
        ]
    print(testo.to_string(index=False))

    df.to_csv("confronto_scenari_repliche.csv", index=False)
    riepilogo.to_csv("confronto_scenari.csv", index=False)
    diff.to_csv("confronto_scenari_differenze.csv", index=False)
    grafico_metriche(riepilogo)
    grafico_differenze(diff)

    print("\nFile salvati: confronto_scenari.csv, confronto_scenari_differenze.csv, "
          "confronto_scenari_repliche.csv, confronto_scenari.png, confronto_scenari_differenze.png")


if __name__ == "__main__":
    main()
