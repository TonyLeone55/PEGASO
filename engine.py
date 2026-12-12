"""
engine.py
=========
Piccolo motore di simulazione a EVENTI DISCRETI (Discrete Event Simulation,
DES), scritto da zero e ispirato all'architettura della libreria SimPy.

NOTA PER LA TESI: normalmente per questo tipo di progetti si userebbe la
libreria "simpy" (pip install simpy). In questo ambiente non è disponibile
l'accesso alla rete per installarla, quindi il motore è stato reimplementato
qui con le stesse idee di base:

  - un OROLOGIO DI SIMULAZIONE (Environment.now) che avanza "a salti" da un
    evento all'altro (non un ciclo che avanza di un secondo alla volta);
  - una CODA DI EVENTI ordinata per istante temporale (min-heap);
  - dei PROCESSI, cioè funzioni Python "generatore" che con `yield`
    sospendono la propria esecuzione in attesa di un evento (un timeout,
    o la disponibilità di una risorsa) e vengono ripresi automaticamente
    quando l'evento si verifica;
  - delle RISORSE con capacità limitata (es. numero di lavoratori,
    numero di macchinari), che mettono in coda le richieste quando sono
    tutte occupate.

Se in futuro si vuole installare SimPy, il codice di simulation.py è scritto
in uno stile molto simile all'API di SimPy (env.timeout, resource.request)
per rendere la migrazione pressoché immediata.
"""

import heapq
import itertools


class Event:
    """Evento generico: qualcosa che a un certo istante si 'attiva' (fire)
    e risveglia i processi che erano in attesa di esso."""

    def __init__(self, env):
        self.env = env
        self.triggered = False
        self.value = None
        self._callbacks = []

    def add_callback(self, callback):
        """Registra una funzione da chiamare quando l'evento si attiva.
        Se l'evento è già stato attivato, la chiama subito."""
        if self.triggered:
            callback(self)
        else:
            self._callbacks.append(callback)

    def fire(self, value=None):
        if self.triggered:
            return
        self.triggered = True
        self.value = value
        callbacks, self._callbacks = self._callbacks, []
        for cb in callbacks:
            cb(self)


class Timeout(Event):
    """Evento che si attiva automaticamente dopo `delay` unità di tempo
    simulato (giorni, nel nostro caso)."""

    def __init__(self, env, delay):
        super().__init__(env)
        if delay < 0:
            raise ValueError("Il delay di un Timeout non può essere negativo")
        env._schedule(self, delay)


class Request(Event):
    """Evento che si attiva quando una Resource concede l'accesso."""

    def __init__(self, env, resource):
        super().__init__(env)
        self.resource = resource


class Resource:
    """Risorsa a capacità limitata condivisa tra più processi
    (es. squadra di lavoratori, parco macchinari).

    Uso tipico all'interno di un processo:

        req = risorsa.request()
        yield req
        ... operazioni che usano la risorsa ...
        risorsa.release(req)
    """

    def __init__(self, env, capacity=1, nome="risorsa"):
        self.env = env
        self.capacity = capacity
        self.nome = nome
        self.users = 0
        self._queue = []  # richieste in attesa (FIFO)

    def request(self):
        req = Request(self.env, self)
        if self.users < self.capacity:
            self.users += 1
            req.fire()
        else:
            self._queue.append(req)
        return req

    def release(self, req):
        if req not in (True,):  # placeholder di leggibilità, nessun controllo extra necessario
            pass
        if self._queue:
            nxt = self._queue.pop(0)
            nxt.fire()  # la capacità liberata passa direttamente al prossimo in coda
        else:
            self.users = max(0, self.users - 1)


class Process:
    """Avvolge una funzione generatore Python e la esegue come processo
    di simulazione, riprendendola ogni volta che l'evento atteso si attiva."""

    def __init__(self, env, generator):
        self.env = env
        self.gen = generator
        self._resume(None)

    def _resume(self, value):
        try:
            evento_atteso = self.gen.send(value)
        except StopIteration:
            return
        if not isinstance(evento_atteso, Event):
            raise TypeError(
                "Un processo deve fare 'yield' solo di oggetti Event "
                "(es. env.timeout(...) o risorsa.request())"
            )
        evento_atteso.add_callback(lambda ev: self._resume(ev.value))


class Environment:
    """Ambiente di simulazione: mantiene l'orologio simulato e la coda
    degli eventi futuri."""

    def __init__(self):
        self.now = 0.0
        self._eventi_futuri = []
        self._contatore = itertools.count()

    def _schedule(self, event, delay=0):
        heapq.heappush(self._eventi_futuri, (self.now + delay, next(self._contatore), event))

    def timeout(self, delay):
        return Timeout(self, delay)

    def process(self, generator):
        return Process(self, generator)

    def run(self, until):
        while self._eventi_futuri and self._eventi_futuri[0][0] <= until:
            tempo, _, evento = heapq.heappop(self._eventi_futuri)
            self.now = tempo
            evento.fire()
        self.now = until
