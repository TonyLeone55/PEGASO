"""
models.py
=========
Struttura dati che rappresenta un LOTTO PRODUTTIVO, cioè l'unità elementare
che viene simulata (es. un campo di grano, una serra di pomodori). Contiene
anche la funzione `genera_lotti`, che crea in modo CASUALE l'insieme dei
lotti da simulare a partire dai parametri definiti in config.py.
"""

from dataclasses import dataclass, field
import random
import numpy as np


@dataclass
class Lotto:
    id: int
    coltura: str
    sequenza: str
    superficie_ettari: float
    quantita_prevista: float          # quintali attesi (resa_per_ettaro * superficie)
    unita_misura: str
    giorno_arrivo: float              # istante (giorni) in cui il lotto entra in produzione

    quantita_effettiva: float = 0.0   # quintali realmente raccolti (con variabilità)
    inizio_produzione: float = None
    fine_produzione: float = None
    log_eventi: list = field(default_factory=list)

    @property
    def tempo_totale_giorni(self):
        if self.inizio_produzione is None or self.fine_produzione is None:
            return None
        return round(self.fine_produzione - self.inizio_produzione, 2)


def genera_lotti(output_types: dict, config: dict) -> list:
    """Genera casualmente l'elenco dei lotti produttivi da simulare.

    Per ciascuna coltura in OUTPUT_TYPES viene estratto un numero casuale
    di lotti (tra "lotti_per_coltura.min" e "lotti_per_coltura.max"); per
    ciascun lotto vengono generate casualmente:
      - la superficie coltivata (ettari)
      - la resa per ettaro (distribuzione normale attorno alla media configurata)
      - il giorno di ingresso in produzione (arrivo distribuito nell'orizzonte
        temporale simulato, lasciando il tempo necessario per completare
        crescita e raccolta prima della fine della simulazione)
    """
    lotti = []
    id_counter = 1
    durata_sim = config["durata_simulazione_giorni"]
    n_min = config["lotti_per_coltura"]["min"]
    n_max = config["lotti_per_coltura"]["max"]

    for nome_coltura, parametri in output_types.items():
        n_lotti = random.randint(n_min, n_max)
        for _ in range(n_lotti):
            superficie = random.uniform(
                parametri["superficie_ettari"]["min"],
                parametri["superficie_ettari"]["max"],
            )
            resa = max(
                1.0,
                np.random.normal(
                    parametri["resa_per_ettaro"]["media"],
                    parametri["resa_per_ettaro"]["dev_std"],
                ),
            )
            quantita_prevista = superficie * resa

            # Il lotto entra in produzione in un giorno casuale, lasciando un
            # margine sufficiente a completare crescita + raccolta entro la
            # fine dell'orizzonte simulato (margine prudenziale di 15 giorni
            # oltre il tempo massimo di crescita).
            margine = parametri["tempo_crescita_giorni"]["max"] + 15
            giorno_arrivo_max = max(1.0, durata_sim - margine)
            giorno_arrivo = random.uniform(0, giorno_arrivo_max)

            lotti.append(
                Lotto(
                    id=id_counter,
                    coltura=nome_coltura,
                    sequenza=parametri["sequenza"],
                    superficie_ettari=round(superficie, 2),
                    quantita_prevista=round(quantita_prevista, 1),
                    unita_misura=parametri["unita_misura"],
                    giorno_arrivo=round(giorno_arrivo, 2),
                )
            )
            id_counter += 1

    lotti.sort(key=lambda l: l.giorno_arrivo)
    return lotti
