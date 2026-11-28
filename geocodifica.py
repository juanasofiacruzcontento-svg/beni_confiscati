"""Trova latitudine e longitudine a partire dall'indirizzo, con OpenStreetMap (Nominatim).

Regole d'uso di Nominatim: al massimo una richiesta al secondo e niente richieste ripetute.
Per questo ogni indirizzo trovato viene salvato in dati/coordinate_trovate.csv
e non viene più cercato.
https://operations.osmfoundation.org/policies/nominatim/
"""

import json
import re
import time
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path

import pandas as pd

CACHE = Path(__file__).parent / "dati" / "coordinate_trovate.csv"
URL = "https://nominatim.openstreetmap.org/search"
INTESTAZIONE = {"User-Agent": "beni-confiscati-dashboard/1.0 (progetto didattico open data)"}
PAUSA = 1.1  # secondi tra una richiesta e l'altra

# Cosa vuol dire la "precisione" mostrata sulla mappa
CIVICO, VIA, ZONA, NON_TROVATO = "numero civico", "solo la via", "zona o comune", "non trovato"


def pulisci_indirizzo(testo) -> str:
    """'Via Lomellina, 38 (4° piano)' -> 'Via Lomellina 38'; 'VIA CAVALLOTTI N. 194' -> 'VIA CAVALLOTTI 194'."""
    t = re.sub(r"\(.*?\)", " ", str(testo))
    t = re.sub(r"\bLOCALIT(?:\?|à|a')", "Località", t, flags=re.I)  # accento rovinato nei file ANBSC
    t = re.sub(r"\b(?:n|nr|num)\s*[.°º]?\s*(?=\d)", " ", t, flags=re.I)  # "N. 194", "n°41" -> "194"
    t = re.sub(r"\bC\s*/\s*DA\b|\bC\.DA\b|\bCDA\b", "Contrada", t, flags=re.I)
    t = re.split(r"\b(piano|scala|sc\.|int\.|interno|lotto|torre|snc)\b", t, flags=re.I)[0]
    t = re.sub(r"\s*,\s*", " ", t)
    return re.sub(r"\s+", " ", t).strip(" ,-")


def chiave_ricerca(indirizzo, comune) -> str | None:
    """Il testo che viene cercato, es. 'Via Lomellina 38, Milano, Italia'."""
    ind = pulisci_indirizzo(indirizzo) if pd.notna(indirizzo) else ""
    com = str(comune).strip() if pd.notna(comune) and str(comune).strip() not in ("", "—", "None") else ""
    if not ind or ind.lower() in ("nan", "none"):
        return None
    return ", ".join(p for p in (ind, com, "Italia") if p)


def leggi_cache() -> pd.DataFrame:
    if CACHE.exists():
        return pd.read_csv(CACHE, sep=";", dtype={"ricerca": str, "precisione": str})
    return pd.DataFrame(columns=["ricerca", "lat", "lon", "precisione"])


_TIPI = (r"(?:via|viale|piazza|piazzale|piazzetta|corso|largo|vicolo|strada|alzaia|ripa|"
         r"bastioni|galleria|passaggio|vico|salita|lungomare|contrada|traversa)")
_PARTICELLE = r"(?:del|dei|della|delle|degli|dello|dell'|di|da|san|santo|santa|sant'|fratelli|f\.lli)"


def varianti(indirizzo: str) -> list[str]:
    """Modi diversi di scrivere la stessa via, perché gli elenchi spesso mettono il cognome prima.

    'via Mare del 151'    -> 'via del Mare 151'
    'via Bianchi Mosè 93' -> anche 'via Mosè Bianchi 93'
    'via Meda G. 47'      -> anche 'via Meda 47'
    'Largo Cervi F.lli 1' -> 'Largo Fratelli Cervi 1'
    """
    m = re.match(rf"^\s*({_TIPI})\s+(.+?)(?:\s+(\d+\w*(?:[/-]\w+)*))?\s*$", indirizzo, re.I)
    if not m:
        return [indirizzo]
    tipo, nome, numero = m.group(1), m.group(2), m.group(3) or ""
    nomi = [nome]
    pulito = re.sub(r"\bF\.lli\b", "Fratelli", nome, flags=re.I)
    pulito = re.sub(r"(?:^|\s)[A-Z]\.(?=\s|$)", " ", pulito).strip()  # toglie le iniziali "G." "C."
    particella = re.match(rf"^(.*?)\s+({_PARTICELLE})$", pulito, re.I)
    if particella:  # "Mare del" -> "del Mare"
        pulito = f"{particella.group(2)} {particella.group(1)}"
    nomi.append(pulito)
    parole = pulito.split()
    if len(parole) == 2 and not particella:  # "Bianchi Mosè" -> "Mosè Bianchi"
        nomi.append(f"{parole[1]} {parole[0]}")
    return list(dict.fromkeys(f"{tipo} {n} {numero}".strip() for n in nomi if n))


def _richiesta(parametri: dict) -> list:
    parametri = parametri | {"format": "jsonv2", "countrycodes": "it", "addressdetails": 1}
    richiesta = urllib.request.Request(f"{URL}?{urllib.parse.urlencode(parametri)}", headers=INTESTAZIONE)
    with urllib.request.urlopen(richiesta, timeout=20) as r:
        risultati = json.load(r)
    time.sleep(PAUSA)
    return risultati


@lru_cache(maxsize=None)
def _confini_comune(comune: str) -> str | None:
    """Il rettangolo che contiene il comune, per non cercare le vie nei comuni vicini.

    Serve perché "Milano" è anche il nome della provincia: senza confini, "via Leoncavallo, Milano"
    finirebbe a Melzo.
    """
    for r in _richiesta({"city": comune, "limit": 5}):
        if r.get("addresstype") in ("city", "town", "village", "municipality"):
            sud, nord, ovest, est = r["boundingbox"]
            return f"{ovest},{nord},{est},{sud}"
    return None


def _chiedi(via: str, comune: str) -> dict | None:
    """Cerca la via solo dentro il rettangolo del comune."""
    rettangolo = _confini_comune(comune) if comune else None
    if rettangolo:
        parametri = {"q": via, "viewbox": rettangolo, "bounded": 1, "limit": 5}
    else:
        parametri = {"q": ", ".join(p for p in (via, comune, "Italia") if p), "limit": 5}
    for r in _richiesta(parametri):
        # Il rettangolo tocca anche i comuni vicini (es. Trezzano sul Naviglio per Milano):
        # il comune del risultato deve essere proprio quello cercato.
        a = r.get("address", {})
        trovato = [a.get(k) for k in ("city", "town", "village", "municipality")]
        if not comune or any(t and _semplice(t) == _semplice(comune) for t in trovato):
            return r
    return None


def _semplice(testo: str) -> str:
    """'Reggio Di Calabria' e 'Reggio Calabria' diventano uguali: 'reggiocalabria'."""
    t = re.sub(r"\b(di|de|del|della|dei|e|in|sul|sulla)\b", " ", str(testo).lower())
    return re.sub(r"[^a-z]", "", t)


def _cerca(ricerca: str) -> tuple[float | None, float | None, str]:
    """Prova le varianti con il numero civico; se non c'è il civico, si accontenta della via."""
    parti = ricerca.rsplit(", ", 2)
    via, comune = (parti[0], parti[1]) if len(parti) == 3 else (parti[0], "")
    migliore = None
    for variante in varianti(via):
        r = _chiedi(variante, comune)
        if r is None:
            continue
        if "house_number" in r.get("address", {}):
            return float(r["lat"]), float(r["lon"]), CIVICO
        migliore = migliore or r
    if migliore is None:
        # ultimo tentativo: il nome della via senza numero e senza "via/viale/piazza"
        # (l'elenco scrive "via Boezio", su OpenStreetMap è "Viale Severino Boezio")
        for variante in varianti(via):
            senza_numero = re.sub(r"\s+\d+\w*(?:[/-]\w+)*$", "", variante)
            solo_nome = re.sub(rf"^{_TIPI}\s+", "", senza_numero, flags=re.I)
            for tentativo in dict.fromkeys((senza_numero, solo_nome)):
                if tentativo != variante and len(tentativo) > 3:
                    migliore = _chiedi(tentativo, comune)
                    if migliore is not None:
                        break
            if migliore is not None:
                break
    if migliore is None:
        return None, None, NON_TROVATO
    a = migliore.get("address", {})
    precisione = VIA if "road" in a or migliore.get("category") == "highway" else ZONA
    return float(migliore["lat"]), float(migliore["lon"]), precisione


def geocodifica(ricerche, avanzamento=None) -> pd.DataFrame:
    """Cerca gli indirizzi che non sono ancora nella cache e la aggiorna.

    `avanzamento(fatti, totale)` viene chiamata dopo ogni indirizzo (per la barra di Streamlit).
    """
    cache = leggi_cache()
    gia_cercati = set(cache["ricerca"])
    da_cercare = [r for r in dict.fromkeys(ricerche) if r and r not in gia_cercati]
    nuove = []

    def salva():
        nonlocal cache, nuove
        if nuove:
            cache = pd.concat([cache, pd.DataFrame(nuove)], ignore_index=True)
            cache.to_csv(CACHE, sep=";", index=False)
            nuove = []

    try:
        for i, ricerca in enumerate(da_cercare):
            lat, lon, precisione = _cerca(ricerca)
            nuove.append({"ricerca": ricerca, "lat": lat, "lon": lon, "precisione": precisione})
            if len(nuove) >= 25:  # salva spesso: se si interrompe, si riparte da qui
                salva()
            if avanzamento:
                avanzamento(i + 1, len(da_cercare))
    finally:  # salva anche se la connessione si interrompe a metà
        salva()
    return cache
