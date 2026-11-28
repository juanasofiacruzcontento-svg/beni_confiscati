"""Mappe dei beni confiscati: regioni colorate, bolle, province, punti e densità."""

import json
import math
import re
from functools import lru_cache
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from pulizia import _chiave, normalizza_regione

CARTELLA_DATI = Path(__file__).parent / "dati"
CENTRO_ITALIA = {"lat": 41.9, "lon": 12.5}
ZOOM_ITALIA = 4.6
# Da chiaro a scuro, un solo colore (rosso del progetto): più beni = più scuro
SCALA_ROSSI = ["#fbe9eb", "#f2b8bf", "#e07a87", "#c8102e", "#7d0a1d"]

SFONDI = {
    "Chiaro": "carto-positron",
    "Scuro": "carto-darkmatter",
    "Stradale (OpenStreetMap)": "open-street-map",
    "Nessuno (funziona offline)": "white-bg",
}

# Nomi di provincia scritti in modo diverso dal file dei confini
_ALIAS_PROVINCE = {
    "reggiodicalabria": "Reggio Calabria",
    "reggioemilia": "Reggio nell'Emilia",
    "bolzano": "Bolzano/Bozen",
    "bozen": "Bolzano/Bozen",
    "aosta": "Valle d'Aosta/Vallée d'Aoste",
    "monza": "Monza e della Brianza",
    "monzabrianza": "Monza e della Brianza",
    "monzaebrianza": "Monza e della Brianza",
    "pesarourbino": "Pesaro e Urbino",
    "forli": "Forlì-Cesena",
    "massacarrara": "Massa-Carrara",
    "bat": "Barletta-Andria-Trani",
    "barletta": "Barletta-Andria-Trani",
    # Sardegna: nomi delle vecchie province -> province del 2025
    # ("Sud Sardegna" non ha un equivalente unico: è divisa tra Sulcis Iglesiente e Medio Campidano)
    "carboniaiglesias": "Sulcis Iglesiente",
    "olbiatempio": "Gallura Nord-Est Sardegna",
}


# ---------- Confini ----------

@lru_cache(maxsize=None)
def confini(livello: str) -> dict:
    """GeoJSON semplificato di regioni o province, con 'nome' e centro (lat, lon) in ogni area."""
    file = "regioni.geojson" if livello == "regioni" else "province.geojson"
    geo = json.loads((CARTELLA_DATI / file).read_text(encoding="utf-8"))
    for f in geo["features"]:
        p = f["properties"]
        p["nome"] = normalizza_regione(p["reg_name"]) if livello == "regioni" else p["prov_name"]
    return geo


def centri(livello: str) -> pd.DataFrame:
    geo = confini(livello)
    return pd.DataFrame([{"nome": f["properties"]["nome"],
                          "lat": f["properties"]["lat"],
                          "lon": f["properties"]["lon"]} for f in geo["features"]])


@lru_cache(maxsize=None)
def _mappa_province() -> dict:
    mappa = {}
    for f in confini("province")["features"]:
        p = f["properties"]
        mappa[_chiave(p["prov_name"])] = p["prov_name"]
        mappa[p["prov_acr"].lower()] = p["prov_name"]
        for pezzo in re.split(r"[/-]", p["prov_name"]):  # "Forlì-Cesena" -> anche "cesena"
            mappa.setdefault(_chiave(pezzo), p["prov_name"])
    for k, v in _ALIAS_PROVINCE.items():
        mappa.setdefault(k, v)
    return mappa


def normalizza_provincia(valore) -> str | None:
    """Riconosce la provincia dal nome ('PALERMO', 'Provincia di Palermo') o dalla sigla ('PA')."""
    if pd.isna(valore) or not str(valore).strip():
        return None
    testo = str(valore).strip()
    mappa = _mappa_province()
    if len(testo) == 2 and testo.lower() in mappa:  # sigla
        return mappa[testo.lower()]
    k = _chiave(testo)
    if k in mappa:
        return mappa[k]
    for chiave in sorted(mappa, key=len, reverse=True):  # le più lunghe prima: "ravenna" prima di "enna"
        if len(chiave) > 3 and chiave in k:
            return mappa[chiave]
    return None


# ---------- Comuni ----------

@lru_cache(maxsize=None)
def _comuni() -> pd.DataFrame:
    """Coordinate di 7.800 comuni (punto del Comune su Wikidata, licenza CC0)."""
    c = pd.read_csv(CARTELLA_DATI / "comuni.csv", sep=";", dtype={"codice_istat": str})
    c["k"] = c["comune"].map(_chiave)
    c["kp"] = c["provincia"].fillna("").map(_chiave)
    return c


def _a_valori_unici(serie: pd.Series, funzione) -> pd.Series:
    """Applica la funzione una volta per valore diverso (molto più veloce su 30.000 righe)."""
    return serie.map({v: funzione(v) for v in serie.dropna().unique()})


def coordinate_comuni(comuni: pd.Series, province: pd.Series, codici: pd.Series | None = None) -> pd.DataFrame:
    """Lat e lon del Comune di ogni riga: prima dal codice ISTAT, poi da nome + provincia, poi dal solo nome."""
    c = _comuni()
    lat = pd.Series(float("nan"), index=comuni.index)
    lon = lat.copy()

    def riempi(chiavi: pd.Series, tabella: pd.DataFrame, colonne):
        nonlocal lat, lon
        idx = tabella.set_index(colonne)
        manca = lat.isna() & chiavi.isin(idx.index)
        lat[manca] = chiavi[manca].map(idx["lat"])
        lon[manca] = chiavi[manca].map(idx["lon"])

    if codici is not None:
        riempi(codici.astype(str).str.strip().str.zfill(6), c.drop_duplicates("codice_istat"), "codice_istat")
    k = _a_valori_unici(comuni.astype(str), _chiave)
    prov = _a_valori_unici(province.astype(str), normalizza_provincia).fillna("").map(_chiave)
    riempi(k + "|" + prov, c.assign(coppia=c["k"] + "|" + c["kp"]).drop_duplicates("coppia"), "coppia")
    unici = c[~c["k"].duplicated(keep=False)]  # nomi che esistono in un solo comune
    riempi(k, unici, "k")
    return pd.DataFrame({"lat_comune": lat, "lon_comune": lon})


# ---------- Coordinate ----------

def _numero(serie: pd.Series) -> pd.Series:
    return pd.to_numeric(serie.astype(str).str.strip().str.replace(",", ".", regex=False), errors="coerce")


def leggi_coordinate(df: pd.DataFrame, col_lat, col_lon) -> pd.DataFrame:
    """Restituisce le colonne lat e lon.

    Accetta due colonne separate oppure una sola colonna con 'lat, lon' (es. geo_point_2d).
    Scarta i punti fuori dall'Italia e corregge latitudine e longitudine se sono invertite.
    """
    if col_lat and col_lon and col_lat != col_lon:
        lat, lon = _numero(df[col_lat]), _numero(df[col_lon])
    else:
        unica = col_lat or col_lon
        coppie = df[unica].astype(str).str.extract(r"(-?\d+(?:\.\d+)?)\s*[,; ]\s*(-?\d+(?:\.\d+)?)")
        lat, lon = pd.to_numeric(coppie[0], errors="coerce"), pd.to_numeric(coppie[1], errors="coerce")

    invertite = lat.between(6, 19) & lon.between(35, 48)
    lat, lon = lat.where(~invertite, lon), lon.where(~invertite, lat)
    in_italia = lat.between(35, 48) & lon.between(6, 19)
    return pd.DataFrame({"lat": lat.where(in_italia), "lon": lon.where(in_italia)}, index=df.index)


# ---------- Mappe ----------

def _layout(fig, altezza=620):
    fig.update_layout(height=altezza, margin=dict(l=0, r=0, t=0, b=0),
                      coloraxis_colorbar=dict(title="Beni", thickness=12))
    return fig


def mappa_aree(dati: pd.DataFrame, livello: str, sfondo: str):
    """Coropleta: ogni regione (o provincia) colorata in base al numero di beni.

    `dati` ha le colonne 'nome' e 'n'.
    """
    fig = px.choropleth_map(
        dati, geojson=confini(livello), locations="nome", featureidkey="properties.nome",
        color="n", color_continuous_scale=SCALA_ROSSI, range_color=(0, dati["n"].max()),
        hover_name="nome", hover_data={"nome": False, "n": ":,.0f"},
        labels={"n": "Beni"}, map_style=sfondo, center=CENTRO_ITALIA, zoom=ZOOM_ITALIA,
        opacity=0.85,
    )
    fig.update_traces(marker_line_color="white", marker_line_width=1)
    return _layout(fig)


def mappa_bolle(dati: pd.DataFrame, livello: str, sfondo: str):
    """Un cerchio per ogni regione, provincia o comune, grande quanto il numero di beni.

    Per regioni e province il cerchio sta al centro dell'area; per i comuni `dati`
    porta già le colonne lat e lon (il punto del Comune).
    """
    punti = dati if livello == "comuni" else dati.merge(centri(livello), on="nome")
    centro, zoom = inquadra(punti) if livello == "comuni" else (CENTRO_ITALIA, ZOOM_ITALIA)
    fig = px.scatter_map(
        punti, lat="lat", lon="lon", size="n", size_max=40 if livello == "comuni" else 55,
        hover_name="nome", hover_data={"lat": False, "lon": False, "n": ":,.0f"},
        labels={"n": "Beni"}, map_style=sfondo, center=centro, zoom=zoom,
    )
    fig.update_traces(marker=dict(color="#c8102e", opacity=0.7))
    return _layout(fig)


def inquadra(punti: pd.DataFrame) -> tuple[dict, float]:
    """Centro e zoom che fanno vedere tutti i punti (l'Italia intera o un solo Comune)."""
    lat, lon = punti["lat"], punti["lon"]
    lat_min, lat_max = lat.quantile([0.02, 0.98]) if len(punti) > 50 else (lat.min(), lat.max())
    lon_min, lon_max = lon.quantile([0.02, 0.98]) if len(punti) > 50 else (lon.min(), lon.max())
    ampiezza = max(lat_max - lat_min, (lon_max - lon_min) * 0.75, 0.005)
    zoom = min(15.0, max(4.5, 8.7 - math.log2(ampiezza)))
    return {"lat": (lat_min + lat_max) / 2, "lon": (lon_min + lon_max) / 2}, zoom


def mappa_punti(punti: pd.DataFrame, colori: dict, hover: list, sfondo: str, evidenziato=None):
    """Un punto per ogni bene, colorato per categoria.

    Se `evidenziato` è una riga di `punti`, la mappa si avvicina a quel bene e lo cerchia.
    """
    centro, zoom = inquadra(punti)
    if evidenziato is not None:
        centro, zoom = {"lat": evidenziato["lat"], "lon": evidenziato["lon"]}, 17
    fig = px.scatter_map(
        punti, lat="lat", lon="lon", color="categoria", color_discrete_map=colori,
        hover_name=hover[0] if hover else None,
        hover_data={c: True for c in hover[1:]} | {"lat": ":.5f", "lon": ":.5f"},
        labels={"categoria": ""}, map_style=sfondo, zoom=zoom, center=centro,
    )
    fig.update_traces(marker=dict(size=10, opacity=0.85))
    if evidenziato is not None:
        # Anello: un cerchio grande scuro con sopra un cerchio bianco, poi il punto del bene
        for dimensione, colore in ((30, "#1b1b1b"), (24, "white"), (14, colori.get(evidenziato["categoria"]))):
            fig.add_trace(go.Scattermap(lat=[evidenziato["lat"]], lon=[evidenziato["lon"]], mode="markers",
                                        marker=dict(size=dimensione, color=colore), hoverinfo="skip",
                                        showlegend=False))
    fig.update_layout(legend=dict(orientation="h", y=1.02, x=0, bgcolor="rgba(255,255,255,0.8)"))
    return _layout(fig)


def mappa_densita(punti: pd.DataFrame, raggio: int, sfondo: str):
    """Mappa di calore: le zone più scure hanno più beni vicini."""
    centro, zoom = inquadra(punti)
    fig = px.density_map(
        punti, lat="lat", lon="lon", z="n", radius=raggio,
        color_continuous_scale=SCALA_ROSSI, map_style=sfondo, zoom=zoom, center=centro,
        hover_data={"lat": ":.4f", "lon": ":.4f", "n": False},
    )
    return _layout(fig)
