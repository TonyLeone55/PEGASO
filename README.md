# Simulazione di un processo produttivo nel settore primario

Progetto Python per la simulazione di un'azienda agricola che gestisce
**tre colture diverse** (grano, mais, pomodori) organizzate su **due
sequenze produttive distinte** (coltivazione in campo aperto e coltivazione
in serra meccanizzata), con quantità generate casualmente e parametri
interamente configurabili.

## 1. Come soddisfa la traccia

| Requisito della traccia | Dove si trova |
|---|---|
| Simulazione di un processo produttivo nel settore primario | Tutto il progetto (azienda agricola) |
| Almeno 3 tipologie di output diverse | `grano`, `mais`, `pomodori` in `config.py` (`OUTPUT_TYPES`) |
| Almeno 2 sequenze produttive differenti | `campo_aperto` (grano, mais) e `serra_meccanizzata` (pomodori) in `simulation.py` |
| Quantità generate casualmente | `models.py` → `genera_lotti()` (superficie, resa, giorno di arrivo) |
| Opzioni configurabili (resa/ettaro, capacità giornaliera, tempo per unità...) | Tutto centralizzato in `config.py` |

## 2. Struttura del progetto

```
progetto_tesi/
├── config.py       # TUTTI i parametri configurabili (risorse, rese, tempi, capacità)
├── models.py       # Struttura dati "Lotto" e generazione casuale dei lotti
├── engine.py        # Motore di simulazione a eventi discreti (scritto da zero)
├── simulation.py    # Le due sequenze produttive e l'orchestrazione della simulazione
├── main.py          # Script principale: esegue tutto e produce report + grafici
├── confronto_scenari.py  # Confronta più scenari (risorse, resa) per le "dimostrazioni" in tesi
├── report_xlsx.py   # Esporta i risultati in un Excel (.xlsx) formattato, con formule
├── requirements.txt
└── README.md
```

### Perché un motore "scritto da zero" (`engine.py`) invece di SimPy?

Normalmente per un progetto di questo tipo si userebbe la libreria
**SimPy**, lo standard de facto in Python per la simulazione a eventi
discreti. In questo ambiente di sviluppo non era disponibile l'accesso a
internet per installarla, quindi `engine.py` reimplementa da zero gli
stessi concetti (`Environment`, eventi, `Timeout`, `Resource` a capacità
limitata con coda). Il codice di `simulation.py` è scritto con un'API
molto simile a quella di SimPy (`env.timeout(...)`, `risorsa.request()` /
`.release()`), quindi se nel tuo ambiente hai accesso alla rete puoi
installare `simpy` (`pip install simpy`) e la migrazione richiede modifiche
minime. Questo può anche essere un punto interessante da discutere in
tesi: **cos'è un motore DES e quali sono i suoi componenti essenziali**
(orologio simulato, coda di eventi, processi, risorse).

## 3. Come funziona il modello

### 3.1 Lotti produttivi

Un **lotto** rappresenta un'unità produttiva (es. un campo di grano o una
serra di pomodori). Per ogni coltura viene generato un numero casuale di
lotti (`lotti_per_coltura` in `config.py`); per ciascun lotto vengono
estratti casualmente:

- la **superficie** coltivata (ettari, distribuzione uniforme);
- la **resa per ettaro** (distribuzione normale attorno a una media
  configurabile, per simulare variabilità naturale/climatica);
- il **giorno di arrivo** in produzione (distribuito nell'orizzonte
  temporale simulato).

### 3.2 Sequenza 1 — Campo aperto (grano, mais)

```
Preparazione terreno + semina  →  Crescita  →  Raccolta manuale  →  Stoccaggio
   (richiede lavoratori)         (attesa)    (lavoratori + macchinari)
```

### 3.3 Sequenza 2 — Serra meccanizzata (pomodori)

```
Preparazione serra + semina  →  Crescita controllata  →  Raccolta       →  Confezionamento
   (richiede tecnici)                (attesa)           meccanizzata       e stoccaggio
                                                        (macchinari)      (linea confezionamento)
```

Ogni fase richiede tempo (in parte variabile casualmente) e, in alcune
fasi, **risorse condivise e limitate** (lavoratori, macchinari, tecnici,
linee di confezionamento): se una risorsa è già impegnata da un altro
lotto, il lotto successivo **si mette in coda e aspetta**. Questo è il
meccanismo che permette di individuare colli di bottiglia: riducendo il
numero di macchinari o lavoratori in `config.py` vedrai aumentare i tempi
di ciclo medi.

Il **magazzino** ha una capacità massima configurabile; se viene superata,
la quantità eccedente viene conteggiata come "non stoccata per mancanza di
spazio" nel report finale (semplificazione didattica: nella realtà si
potrebbe modellare come attesa, vendita diretta, o scarto).

## 4. Come eseguire il progetto

```bash
pip install -r requirements.txt
python main.py
```

Output prodotti:

- **console**: riepilogo per coltura (numero lotti, superficie totale,
  produzione totale, tempo medio di ciclo), produzione complessiva, stato
  del magazzino;
- **`report_simulazione.csv`**: dettaglio riga per riga di ogni lotto
  completato (utile per analisi ulteriori in Excel/pandas per la tesi);
- **`report_simulazione.xlsx`**: la stessa tabella, ma formattata in un
  file Excel con due fogli — "Dettaglio Lotti" (intestazioni colorate,
  filtri, colonne allineate) e "Riepilogo" (totali per coltura calcolati
  con formule Excel `COUNTIF`/`SUMIF`/`AVERAGEIF`, che si aggiornano da
  sole se modifichi i dati nel primo foglio). Più leggibile del CSV per
  includere direttamente nella tesi o presentare i risultati;
- **`output_simulazione.png`**: 4 grafici (produzione per coltura, tempo
  medio di ciclo per coltura, completamento dei lotti nel tempo, livello
  di magazzino nel tempo).

## 5. Confrontare scenari diversi per le "dimostrazioni" in tesi

Il modo più semplice per confrontare scenari **manualmente** è modificare
`config.py` e rilanciare `python main.py`, salvando ogni volta i risultati
con un nome diverso. Ma per un confronto rigoroso c'è uno script dedicato:

```bash
python confronto_scenari.py
```

Questo script esegue **5 scenari predefiniti** (base, poche risorse, molte
risorse, siccità, anno ottimale), ciascuno per `N_REPLICHE` volte (default
30, configurabile in cima al file), e produce:

- **`confronto_scenari.csv`**: per ogni scenario e metrica, media,
  deviazione standard e intervallo di confidenza al 95% (IC 95%);
- **`confronto_scenari_differenze.csv`**: differenza media rispetto allo
  scenario base con IC 95% e indicazione se la differenza è statisticamente
  chiara (IC che non contiene lo zero);
- **`confronto_scenari_repliche.csv`**: risultati grezzi di ogni replica;
- **`confronto_scenari.png`**: produzione totale, tasso di completamento e
  tempo medio di ciclo per scenario, con barre d'errore (IC 95%);
- **`confronto_scenari_differenze.png`**: differenza rispetto al base per
  ciascuna metrica, in rosso quando l'effetto è statisticamente chiaro.

### Metodologia: repliche Monte Carlo e common random numbers

Un singolo run per scenario non permette di distinguere un effetto reale
dalla "fortuna" dei lotti generati. Per questo ogni scenario viene eseguito
`N_REPLICHE` volte e i risultati sono riportati come media con intervallo
di confidenza al 95%.

Dentro ogni replica **tutti gli scenari usano lo stesso seed**, quindi
partono dagli stessi lotti (stessa superficie, stesso giorno di arrivo);
tra una replica e l'altra il seed cambia. Questa tecnica si chiama
**common random numbers** ed è pratica standard nella simulazione a eventi
discreti: la differenza (scenario - base) calcolata replica per replica
(confronto **appaiato**) isola l'effetto dello scenario dalla variabilità
casuale del modello.

Parametri in cima a `confronto_scenari.py`: `N_REPLICHE` (più alto =
stime più precise) e `SEED_INIZIALE` (un intero per risultati
riproducibili, `None` per valori diversi a ogni lancio).

### Come leggere il tempo medio di ciclo

Il tempo medio di ciclo è calcolato solo sui lotti **completati** entro la
fine della simulazione. Se uno scenario lascia lotti non completati (es.
poche risorse), quei lotti non entrano nella media, che può quindi
risultare migliore del reale (bias di sopravvivenza). Va sempre letto
insieme al tasso di completamento. Nello scenario con più resa il tempo di
ciclo aumenta perché il modello impone un tempo minimo di raccolta pari
a quantità / capacità giornaliera.

### Aggiungere un nuovo scenario

In `confronto_scenari.py`, scrivi una funzione che parte da
`scenario_base()` e modifica solo ciò che ti interessa, poi aggiungila al
dizionario `SCENARI` in fondo al file:

```python
def scenario_meno_lavoratori_serra():
    cfg, out = scenario_base()
    cfg["risorse"]["tecnici_serra"] = 1
    return cfg, out

SCENARI["Meno tecnici in serra"] = scenario_meno_lavoratori_serra
```

## 6. Come esplorare altri scenari modificando `config.py` a mano

Tutti i parametri sono in `config.py`. Alcuni esperimenti interessanti da
riportare in tesi:

- **Riproducibilità**: impostare `"seed": 42` (o un altro intero) in
  `CONFIG` per ottenere sempre lo stesso risultato e poter confrontare
  scenari a parità di condizioni casuali.
- **Colli di bottiglia**: ridurre `macchinari_raccolta` o
  `lavoratori_campo` e osservare come aumenta il tempo medio di ciclo e
  quanti lotti non fanno più in tempo a completarsi entro
  `durata_simulazione_giorni`.
- **Scenari climatici**: abbassare `resa_per_ettaro.media` (es. per
  simulare un anno di siccità) e osservare l'impatto sulla produzione
  totale.
- **Dimensionamento del magazzino**: ridurre
  `capacita_magazzino_quintali` per vedere quando diventa un vincolo
  attivo.
- **Analisi di sensitività / Monte Carlo**: eseguire `main.py` più volte
  (senza seed fisso, oppure con seed diversi) e aggregare i risultati per
  ottenere intervalli di confidenza sulla produzione totale attesa,
  invece di un singolo valore puntuale — un'estensione naturale e
  valorizzante per una tesi.

## 7. Possibili estensioni per approfondire la tesi

Il progetto è pensato per essere esteso. Alcune direzioni possibili,
utili da menzionare nelle "conclusioni e sviluppi futuri" della tesi:

1. **Modulo economico**: aggiungere costi (manodopera, carburante,
   sementi) e ricavi (prezzo di vendita per quintale) per calcolare un
   margine per scenario, trasformando la simulazione in uno strumento di
   supporto alle decisioni.
2. **Repliche multiple (Monte Carlo)**: eseguire N simulazioni
   indipendenti e calcolare medie e intervalli di confidenza, invece di
   una singola run.
3. **Validazione**: confrontare gli output del modello con dati reali (se
   disponibili) di rese e tempi di raccolta per un'azienda agricola, per
   discutere la validità del modello.
4. **Interfaccia**: aggiungere una semplice interfaccia a riga di comando
   con parametri da terminale, o una piccola dashboard, per lanciare
   scenari diversi senza modificare `config.py` a mano.
5. **Nuove sequenze/colture**: il modello è già predisposto per aggiungere
   facilmente una quarta coltura o una terza sequenza produttiva (es.
   allevamento, o un processo di prima trasformazione del prodotto)
   seguendo lo stesso schema di `sequenza_campo_aperto` /
   `sequenza_serra_meccanizzata` in `simulation.py`.

## 8. Limiti noti del modello (da citare onestamente in tesi)

- Alcune fasi (es. richiesta contemporanea di lavoratori e macchinari
  nella raccolta manuale) sono modellate come due richieste sequenziali
  invece che come un'unica richiesta atomica: una semplificazione
  accettabile alla scala di questo progetto, ma da segnalare come
  possibile fonte di leggera imprecisione nei tempi di attesa.
- Il deposito in magazzino è istantaneo; l'eventuale eccedenza rispetto
  alla capacità viene semplicemente "persa" nelle statistiche invece di
  generare un'attesa.
- Il modello non include ancora aspetti economici (costi/ricavi): la
  metrica principale è la quantità prodotta e il tempo di ciclo.
