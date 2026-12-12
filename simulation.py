"""
simulation.py
=============
Definisce le DUE SEQUENZE PRODUTTIVE simulate e orchestra l'esecuzione
della simulazione a eventi discreti (motore in engine.py).

  1. "campo_aperto"       (grano, mais)
     Preparazione terreno + semina -> Crescita -> Raccolta manuale
     (lavoratori + macchinari) -> Trasporto e stoccaggio

  2. "serra_meccanizzata" (pomodori)
     Preparazione serra + semina automatizzata -> Crescita controllata ->
     Raccolta meccanizzata -> Confezionamento e stoccaggio

Ogni fase consuma tempo (variabile in modo casuale) ed eventualmente
risorse condivise e limitate (lavoratori, macchinari, tecnici, linee di
confezionamento), che possono creare CODE e ATTESE quando la domanda
supera la capacità disponibile: è proprio questo il tipo di collo di
bottiglia che la simulazione permette di individuare.
"""

import random

from engine import Environment, Resource
from models import Lotto


class Magazzino:
    """Rappresenta la capacità di stoccaggio dell'azienda.

    Per semplicità il deposito è istantaneo (non genera un evento di
    attesa): se la quantità da stoccare eccede lo spazio residuo, l'eccesso
    viene comunque conteggiato nella produzione ma segnalato come "perdita
    per mancanza di spazio in magazzino" nelle statistiche - una
    semplificazione ragionevole per un modello didattico, esplicitata nel
    README.
    """

    def __init__(self, capacita):
        self.capacita = capacita
        self.livello = 0
        self.quantita_perse_per_spazio = 0.0

    def deposita(self, quantita):
        spazio_disponibile = max(0.0, self.capacita - self.livello)
        quantita_stoccata = min(quantita, spazio_disponibile)
        self.livello += quantita_stoccata
        perso = quantita - quantita_stoccata
        if perso > 0:
            self.quantita_perse_per_spazio += perso
        return quantita_stoccata


def crea_risorse(env: Environment, config: dict):
    r = config["risorse"]
    return {
        "lavoratori_campo": Resource(env, capacity=r["lavoratori_campo"], nome="lavoratori_campo"),
        "macchinari_raccolta": Resource(env, capacity=r["macchinari_raccolta"], nome="macchinari_raccolta"),
        "tecnici_serra": Resource(env, capacity=r["tecnici_serra"], nome="tecnici_serra"),
        "linee_confezionamento": Resource(env, capacity=r["linee_confezionamento"], nome="linee_confezionamento"),
        "magazzino": Magazzino(r["capacita_magazzino_quintali"]),
    }


def _log(lotto: Lotto, env: Environment, messaggio: str):
    lotto.log_eventi.append((round(env.now, 2), messaggio))


def sequenza_campo_aperto(env, lotto, risorse, output_types, stats):
    """Sequenza produttiva 1: coltivazione in campo aperto, raccolta manuale."""
    parametri = output_types[lotto.coltura]
    lotto.inizio_produzione = env.now
    _log(lotto, env, "Inizio preparazione terreno")

    # --- Preparazione terreno + semina (richiede lavoratori) ---
    req_lav = risorse["lavoratori_campo"].request()
    yield req_lav
    tempo_prep = random.uniform(0.3, 0.8)  # giorni
    yield env.timeout(tempo_prep)
    risorse["lavoratori_campo"].release(req_lav)
    _log(lotto, env, "Terreno preparato e semina completata")

    # --- Crescita (fase di attesa passiva, nessuna risorsa impegnata) ---
    tempo_crescita = random.uniform(
        parametri["tempo_crescita_giorni"]["min"],
        parametri["tempo_crescita_giorni"]["max"],
    )
    yield env.timeout(tempo_crescita)
    _log(lotto, env, "Crescita completata, coltura pronta per la raccolta")

    # --- Raccolta manuale (richiede lavoratori + macchinari) ---
    req_lav = risorse["lavoratori_campo"].request()
    yield req_lav
    req_macc = risorse["macchinari_raccolta"].request()
    yield req_macc

    ore_per_ettaro = max(
        0.1,
        random.gauss(
            parametri["tempo_raccolta_per_ettaro_ore"]["media"],
            parametri["tempo_raccolta_per_ettaro_ore"]["dev_std"],
        ),
    )
    tempo_raccolta = (ore_per_ettaro * lotto.superficie_ettari) / 8.0  # giorni (giornata da 8h)

    # la raccolta non può comunque superare la capacità giornaliera della squadra/macchinario
    capacita_giorno = parametri["capacita_giornaliera_raccolta_quintali"]
    giorni_minimi_capacita = lotto.quantita_prevista / capacita_giorno
    tempo_raccolta = max(tempo_raccolta, giorni_minimi_capacita)

    yield env.timeout(tempo_raccolta)

    fattore_resa_reale = random.uniform(0.90, 1.02)  # perdite/scarti in fase di raccolta
    lotto.quantita_effettiva = round(lotto.quantita_prevista * fattore_resa_reale, 1)

    risorse["lavoratori_campo"].release(req_lav)
    risorse["macchinari_raccolta"].release(req_macc)
    _log(lotto, env, f"Raccolta manuale completata: {lotto.quantita_effettiva} {lotto.unita_misura}")

    # --- Trasporto e stoccaggio in magazzino ---
    risorse["magazzino"].deposita(lotto.quantita_effettiva)
    _log(lotto, env, "Prodotto trasportato e stoccato in magazzino")

    lotto.fine_produzione = env.now
    stats["completati"].append(lotto)


def sequenza_serra_meccanizzata(env, lotto, risorse, output_types, stats):
    """Sequenza produttiva 2: coltivazione in serra, raccolta meccanizzata."""
    parametri = output_types[lotto.coltura]
    lotto.inizio_produzione = env.now
    _log(lotto, env, "Inizio preparazione serra")

    # --- Preparazione serra + semina automatizzata (richiede tecnici) ---
    req_tec = risorse["tecnici_serra"].request()
    yield req_tec
    tempo_prep = random.uniform(0.2, 0.5)
    yield env.timeout(tempo_prep)
    risorse["tecnici_serra"].release(req_tec)
    _log(lotto, env, "Serra preparata e semina automatizzata completata")

    # --- Crescita controllata (più rapida e prevedibile della coltivazione in campo) ---
    tempo_crescita = random.uniform(
        parametri["tempo_crescita_giorni"]["min"],
        parametri["tempo_crescita_giorni"]["max"],
    )
    yield env.timeout(tempo_crescita)
    _log(lotto, env, "Crescita controllata completata")

    # --- Raccolta meccanizzata (richiede macchinari) ---
    req_macc = risorse["macchinari_raccolta"].request()
    yield req_macc

    ore_per_ettaro = max(
        0.1,
        random.gauss(
            parametri["tempo_raccolta_per_ettaro_ore"]["media"],
            parametri["tempo_raccolta_per_ettaro_ore"]["dev_std"],
        ),
    )
    tempo_raccolta = (ore_per_ettaro * lotto.superficie_ettari) / 8.0

    capacita_giorno = parametri["capacita_giornaliera_raccolta_quintali"]
    giorni_minimi_capacita = lotto.quantita_prevista / capacita_giorno
    tempo_raccolta = max(tempo_raccolta, giorni_minimi_capacita)

    yield env.timeout(tempo_raccolta)

    fattore_resa_reale = random.uniform(0.93, 1.05)
    lotto.quantita_effettiva = round(lotto.quantita_prevista * fattore_resa_reale, 1)
    risorse["macchinari_raccolta"].release(req_macc)
    _log(lotto, env, f"Raccolta meccanizzata completata: {lotto.quantita_effettiva} {lotto.unita_misura}")

    # --- Confezionamento e stoccaggio ---
    req_linea = risorse["linee_confezionamento"].request()
    yield req_linea
    tempo_confezionamento = random.uniform(0.1, 0.3)
    yield env.timeout(tempo_confezionamento)
    risorse["linee_confezionamento"].release(req_linea)

    risorse["magazzino"].deposita(lotto.quantita_effettiva)
    _log(lotto, env, "Prodotto confezionato e stoccato in magazzino")

    lotto.fine_produzione = env.now
    stats["completati"].append(lotto)


SEQUENZE = {
    "campo_aperto": sequenza_campo_aperto,
    "serra_meccanizzata": sequenza_serra_meccanizzata,
}


def processo_lotto(env, lotto, risorse, output_types, stats):
    """Attende il giorno di arrivo del lotto, poi avvia la sequenza produttiva
    corretta in base alla coltura (campo_aperto oppure serra_meccanizzata)."""
    yield env.timeout(max(0.0, lotto.giorno_arrivo - env.now))
    funzione_sequenza = SEQUENZE[lotto.sequenza]
    yield from funzione_sequenza(env, lotto, risorse, output_types, stats)


def monitor_magazzino(env, risorse, stats, intervallo=1.0, fino_a=9999):
    """Processo che campiona periodicamente il livello del magazzino,
    utile per il grafico dell'andamento dello stoccaggio nel tempo."""
    while env.now < fino_a:
        stats["magazzino_nel_tempo"].append((round(env.now, 2), risorse["magazzino"].livello))
        yield env.timeout(intervallo)


def esegui_simulazione(config, output_types, lotti):
    """Configura ambiente, risorse e processi, quindi esegue la simulazione
    fino all'orizzonte temporale configurato."""
    env = Environment()
    risorse = crea_risorse(env, config)
    stats = {"completati": [], "magazzino_nel_tempo": []}

    for lotto in lotti:
        env.process(processo_lotto(env, lotto, risorse, output_types, stats))

    durata = config["durata_simulazione_giorni"]
    env.process(monitor_magazzino(env, risorse, stats, intervallo=1.0, fino_a=durata))

    env.run(until=durata)
    return risorse, stats
