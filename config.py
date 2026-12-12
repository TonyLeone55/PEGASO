"""
config.py
=========
Parametri di configurazione della simulazione del processo produttivo nel
settore primario (azienda agricola).

Questo file centralizza TUTTE le variabili che rappresentano uno scenario
produttivo: risorse disponibili, rese per ettaro, capacità giornaliere di
raccolta, tempi di lavorazione, numero di lotti generati, ecc.

Per esplorare scenari alternativi nella tesi (es. "cosa succede se aumento
i lavoratori del 50%?", "cosa succede con una resa più bassa a causa di
siccità?") è sufficiente modificare i valori qui sotto e rilanciare
`python main.py`: non serve toccare il codice del motore di simulazione.
"""

CONFIG = {
    # --- Parametri generali della simulazione --------------------------
    "durata_simulazione_giorni": 90,   # orizzonte temporale simulato (giorni)
    "seed": 42,                        # int per rendere la simulazione riproducibile, None per casualità piena

    # --- Risorse disponibili nell'azienda -------------------------------
    # Ogni risorsa ha una capacità massima simultanea (numero di "unità"
    # disponibili in parallelo: es. 6 lavoratori significa che al massimo
    # 6 lotti possono essere lavorati manualmente nello stesso istante).
    "risorse": {
        "lavoratori_campo": 6,              # squadra per preparazione terreno e raccolta manuale
        "macchinari_raccolta": 2,           # mietitrebbie / raccoglitrici meccaniche condivise
        "tecnici_serra": 3,                 # tecnici addetti alla serra
        "linee_confezionamento": 1,         # linee di confezionamento post-raccolta
        "capacita_magazzino_quintali": 9000,  # capacità massima di stoccaggio
    },

    # --- Numero di lotti produttivi generati per ciascuna coltura -------
    # Un "lotto" è un'unità produttiva (es. un campo o una serra coltivata
    # a una certa coltura), con superficie e resa proprie.
    "lotti_per_coltura": {
        "min": 4,
        "max": 9,
    },
}

# --- Tipologie di output (colture) simulate -----------------------------
# Sono presenti 3 tipologie di output diverse (requisito della traccia),
# ciascuna assegnata a UNA delle due sequenze produttive definite in
# simulation.py:
#   - "campo_aperto"       -> grano, mais
#   - "serra_meccanizzata" -> pomodori
OUTPUT_TYPES = {
    "grano": {
        "unita_misura": "quintali",
        "sequenza": "campo_aperto",
        "superficie_ettari": {"min": 2.0, "max": 8.0},
        "resa_per_ettaro": {"media": 55, "dev_std": 6},        # quintali/ettaro
        "tempo_crescita_giorni": {"min": 20, "max": 35},
        "tempo_raccolta_per_ettaro_ore": {"media": 1.2, "dev_std": 0.2},
        "capacita_giornaliera_raccolta_quintali": 120,          # tetto massimo lavorabile al giorno
    },
    "mais": {
        "unita_misura": "quintali",
        "sequenza": "campo_aperto",
        "superficie_ettari": {"min": 1.5, "max": 6.0},
        "resa_per_ettaro": {"media": 90, "dev_std": 10},
        "tempo_crescita_giorni": {"min": 25, "max": 40},
        "tempo_raccolta_per_ettaro_ore": {"media": 1.5, "dev_std": 0.3},
        "capacita_giornaliera_raccolta_quintali": 150,
    },
    "pomodori": {
        "unita_misura": "quintali",
        "sequenza": "serra_meccanizzata",
        "superficie_ettari": {"min": 0.5, "max": 2.0},
        "resa_per_ettaro": {"media": 400, "dev_std": 40},
        "tempo_crescita_giorni": {"min": 10, "max": 18},
        "tempo_raccolta_per_ettaro_ore": {"media": 3.0, "dev_std": 0.5},
        "capacita_giornaliera_raccolta_quintali": 200,
    },
}
