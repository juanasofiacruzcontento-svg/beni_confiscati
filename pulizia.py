"""Funzioni per leggere e pulire i file sui beni confiscati."""

import io
import re
import unicodedata
from pathlib import Path

import pandas as pd

REGIONI = [
    "Abruzzo", "Basilicata", "Calabria", "Campania", "Emilia-Romagna",
    "Friuli-Venezia Giulia", "Lazio", "Liguria", "Lombardia", "Marche",
    "Molise", "Piemonte", "Puglia", "Sardegna", "Sicilia", "Toscana",
    "Trentino-Alto Adige", "Umbria", "Valle d'Aosta", "Veneto",
]


def _chiave(testo: str) -> str:
    """Minuscolo, senza accenti né simboli: 'Valle D’Aosta' -> 'valledaosta'."""
    t = unicodedata.normalize("NFKD", str(testo)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", t.lower())


_MAPPA = {_chiave(r): r for r in REGIONI}
_MAPPA.update({
    "emiliaromagna": "Emilia-Romagna",
    "friuliveneziagiulia": "Friuli-Venezia Giulia",
    "friuli": "Friuli-Venezia Giulia",
    "trentinoaltoadige": "Trentino-Alto Adige",
    "trentinoaltoadigesudtirol": "Trentino-Alto Adige",
    "trentino": "Trentino-Alto Adige",
    "valledaostavalleedaoste": "Valle d'Aosta",
    "altreregioni": "Altre regioni",
})


def normalizza_regione(valore) -> str:
    """Riporta i nomi delle regioni a una forma unica (SICILIA, sicilia, Sicilia -> Sicilia)."""
    if pd.isna(valore) or not str(valore).strip():
        return "Non indicata"
    k = _chiave(valore)
    if k in _MAPPA:
        return _MAPPA[k]
    for chiave, nome in _MAPPA.items():  # es. "Regione Sicilia"
        if chiave in k:
            return nome
    return str(valore).strip()


def indovina_colonna(colonne, parole):
    """Trova la prima colonna il cui nome contiene una delle parole indicate."""
    for p in parole:
        for c in colonne:
            if p in _chiave(c) or p in str(c).lower():
                return c
    return None


def carica_file(sorgente, nome: str) -> pd.DataFrame:
    """Legge CSV (separatore ; , o tab, codifica utf-8 o latin-1) oppure Excel."""
    nome = nome.lower()
    if nome.endswith((".xlsx", ".xls")):
        return pd.read_excel(sorgente)
    grezzo = Path(sorgente).read_bytes() if isinstance(sorgente, (str, Path)) else sorgente.getvalue()
    for codifica in ("utf-8-sig", "latin-1"):
        try:
            testo = grezzo.decode(codifica)
            break
        except UnicodeDecodeError:
            continue
    df = pd.read_csv(io.StringIO(testo), sep=None, engine="python", dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    return df.dropna(how="all")
