"""Trova il punto esatto di tutti i beni di un file, dall'indirizzo, con OpenStreetMap.

Serve per i file grandi (per esempio tutta Italia), che nella dashboard richiederebbero ore.
OpenStreetMap accetta una richiesta al secondo: per i 15.000 indirizzi dell'esempio nazionale
servono circa 8-10 ore. Puoi interrompere quando vuoi (Ctrl+C) e rilanciarlo: riparte da dove
era arrivato, perché ogni risultato viene salvato in dati/coordinate_trovate.csv.

Esempi:
    python trova_coordinate.py                                   # esempio nazionale, tutta Italia
    python trova_coordinate.py --regione Sicilia                 # solo una regione
    python trova_coordinate.py --provincia Palermo
    python trova_coordinate.py mio_file.csv --indirizzo Indirizzo --comune Comune
"""

import argparse
import sys
import time
from pathlib import Path

from geocodifica import chiave_ricerca, geocodifica, leggi_cache
from mappa import normalizza_provincia
from pulizia import carica_file, normalizza_regione

ESEMPIO = Path(__file__).parent / "dati" / "esempio_italia.csv"


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("file", nargs="?", default=str(ESEMPIO), help="CSV o Excel con una riga per bene")
    a.add_argument("--indirizzo", default="indirizzo", help="colonna con l'indirizzo (default: indirizzo)")
    a.add_argument("--comune", default="comune", help="colonna con il comune (default: comune)")
    a.add_argument("--regione", help="cerca solo i beni di questa regione (serve la colonna 'regione')")
    a.add_argument("--provincia", help="cerca solo i beni di questa provincia (serve la colonna 'provincia')")
    arg = a.parse_args()

    df = carica_file(Path(arg.file), arg.file)
    for col in (arg.indirizzo, arg.comune):
        if col not in df.columns:
            sys.exit(f"Nel file non c'è la colonna '{col}'. Colonne: {', '.join(df.columns)}")
    if arg.regione:
        df = df[df["regione"].map(normalizza_regione) == normalizza_regione(arg.regione)]
    if arg.provincia:
        df = df[df["provincia"].map(normalizza_provincia) == normalizza_provincia(arg.provincia)]

    ricerche = [chiave_ricerca(i, c) for i, c in zip(df[arg.indirizzo], df[arg.comune])]
    ricerche = [r for r in dict.fromkeys(ricerche) if r]
    gia = set(leggi_cache()["ricerca"])
    restano = [r for r in ricerche if r not in gia]
    print(f"{len(ricerche)} indirizzi diversi, {len(ricerche) - len(restano)} già trovati, "
          f"{len(restano)} da cercare (circa {len(restano) * 2 / 3600:.1f} ore).")
    if not restano:
        return

    inizio = time.time()

    def avanzamento(fatti, totale):
        if fatti % 25 == 0 or fatti == totale:
            al_secondo = fatti / (time.time() - inizio)
            mancano = (totale - fatti) / al_secondo / 60
            print(f"  {fatti}/{totale}  (mancano circa {mancano:.0f} minuti)", flush=True)

    try:
        cache = geocodifica(restano, avanzamento)
    except KeyboardInterrupt:
        print("\nInterrotto. I risultati trovati finora sono salvati: rilancia per continuare.")
        return
    except OSError as e:
        print(f"\nConnessione interrotta ({e}). I risultati sono salvati: rilancia per continuare.")
        return
    fatti = cache[cache["ricerca"].isin(ricerche)]
    print("\nFatto. Precisione:")
    print(fatti["precisione"].value_counts().to_string())


if __name__ == "__main__":
    main()
