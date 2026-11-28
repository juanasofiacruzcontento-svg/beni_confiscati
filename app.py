"""
Dashboard dei beni confiscati alle mafie in Italia.

Avvio:  streamlit run app.py

Usa i tre file già presenti in dati/, da scegliere nella barra laterale:
- esempio_italia.csv: open data ANBSC, 36.301 beni in tutta Italia, uno per riga;
- esempio_regioni.csv: Libera su dati ANBSC, già sommati per regione;
- esempio_milano.csv: Comune di Milano, un immobile per riga con l'indirizzo.
Per aggiungere altri dati, salva il file in dati/ e aggiungilo al dizionario ESEMPI.

La mappa colora regioni e province; se il file ha latitudine e longitudine mostra anche
ogni bene come un punto e una mappa di calore. Se ha solo l'indirizzo, le coordinate
si ricavano con OpenStreetMap (vedi geocodifica.py).
"""

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from geocodifica import chiave_ricerca, geocodifica, leggi_cache
from mappa import (
    SFONDI,
    leggi_coordinate,
    mappa_aree,
    mappa_bolle,
    mappa_densita,
    mappa_punti,
    normalizza_provincia,
    coordinate_comuni,
)
from pulizia import (
    REGIONI,
    carica_file,
    indovina_colonna,
    normalizza_regione,
)

CARTELLA_DATI = Path(__file__).parent / "dati"
ESEMPI = {
    "Tutta Italia, un bene per riga (open data ANBSC)": {
        "file": CARTELLA_DATI / "esempio_italia.csv",
        "fonte": ("Dati d'esempio: open data ANBSC, 36.301 immobili e aziende confiscati in tutta Italia, "
                  "uno per riga (aggiornati al 2019, licenza CC BY 4.0)."),
        "dettagli": """
**Chi li pubblica:** l'**ANBSC**, l'Agenzia nazionale per l'amministrazione e la destinazione dei beni
sequestrati e confiscati, come open data su [dati.gov.it](https://www.dati.gov.it) (licenza CC BY 4.0).
Sono quattro elenchi: immobili destinati, immobili in gestione, aziende destinate, aziende in gestione.
Li abbiamo presi dalla raccolta di Mirko Speciale (Università di Palermo),
[beni-confiscati-opendata](https://github.com/MirkoSpeciale/beni-confiscati-opendata), e uniti nel file
`dati/esempio_italia.csv`.

**Quanto sono aggiornati:** l'ultimo decreto di destinazione è dell'ottobre 2019. È l'ultima versione
pubblicata bene per bene: per questo i totali (36.301) sono più bassi di quelli di oggi (circa 45.000,
vedi l'esempio "per regione"). Per i dati attuali c'è la
[Piattaforma Unica delle Destinazioni](https://benidestinati.anbsc.it).

**Dove sono i beni sulla mappa:**
- tutti i beni sono collocati nel **loro Comune** (il punto del Comune su Wikidata): vedi "Bolle per comune";
- l'**indirizzo** c'è solo per i beni *destinati* (15.443). Per quelli *in gestione* l'ANBSC non lo pubblica;
- il **punto esatto** si ricava dall'indirizzo con OpenStreetMap (pulsante sopra la mappa, o lo script
  `trova_coordinate.py` per tutta Italia). Molti indirizzi ANBSC sono incompleti (es. solo "C.da Salicelle"):
  per quelli il punto resta indicativo.
""",
        "fissi": {},
    },
    "Italia, per regione (Libera su dati ANBSC)": {
        "file": CARTELLA_DATI / "esempio_regioni.csv",
        "fonte": "Dati d'esempio: elaborazione Libera su dati ANBSC al 24/11/2026, già sommati per regione.",
        "dettagli": """
**Chi li pubblica:** Libera, che li ha elaborati dai dati dell'**ANBSC**, l'Agenzia nazionale per
l'amministrazione e la destinazione dei beni sequestrati e confiscati. Sono aggiornati al 24/11/2026.

**Cosa contengono:** il numero di beni *destinati* (già assegnati a Comuni, associazioni o Stato) e
*in gestione* (ancora amministrati dall'Agenzia), solo per le regioni principali.
"Altre regioni" è la differenza dal totale nazionale (25.860 destinati, 19.316 in gestione).

**Come arrivano qui:** i numeri sono scritti a mano nel file `dati/esempio_regioni.csv`.
L'app non li scarica da internet. Non ci sono indirizzi, quindi la mappa mostra solo le regioni.
""",
        "fissi": {},
    },
    "Milano, un immobile per riga (Comune di Milano)": {
        "file": CARTELLA_DATI / "esempio_milano.csv",
        "fonte": ("Dati d'esempio: Comune di Milano, elenco dei beni immobili confiscati, "
                  "giugno 2026 (licenza CC BY)."),
        "dettagli": """
**Chi li pubblica:** il **Comune di Milano** sul suo portale open data, dataset DS147
"Beni immobili confiscati alla criminalità organizzata", aggiornamento di giugno 2026, licenza CC BY.
[Pagina del dataset](https://dati.comune.milano.it/dataset/2c48e7c0-6e86-4a0a-95de-b9ea0564efcd)

**Cosa contengono:** i 274 immobili confiscati passati al Comune (art. 48 del D.Lgs. 159/2011) e
destinati a scopi sociali, istituzionali o a fini di lucro con reinvestimento sociale. Per ognuno:
indirizzo, tipologia (appartamento, box, negozio…), dati catastali, a chi è stato assegnato.

**Come arrivano qui:** il file è stato scaricato dal portale e salvato in `dati/esempio_milano.csv`.
Il file **non ha le coordinate**: l'app le ricava dall'indirizzo con OpenStreetMap e le salva in
`dati/coordinate_trovate.csv`. Al passaggio del mouse vedi quanto è precisa ogni posizione
(numero civico o solo la via).
""",
        "fissi": {"regione": "Lombardia", "provincia": "Milano", "comune": "Milano"},
    },
}
ROSSO, BLU = "#c8102e", "#1f4e79"
PALETTE = [ROSSO, BLU, "#7a6a3a", "#6b6f76", "#d98c00"]

st.set_page_config(page_title="Beni confiscati in Italia", page_icon="🏛️", layout="wide")


# ---------- 1. Dati ----------
st.sidebar.header("1. Dati")
leggi_file = st.cache_data(show_spinner="Leggo il file…")(carica_file)

nome_esempio = st.sidebar.radio("Quali dati vuoi vedere", list(ESEMPI))
esempio = ESEMPI[nome_esempio]
df = leggi_file(esempio["file"], esempio["file"].name)
fonte, dettagli_fonte, fissi = esempio["fonte"], esempio["dettagli"], esempio["fissi"]

if df.empty:
    st.error("Il file è vuoto o non riesco a leggerlo.")
    st.stop()

colonne = list(df.columns)


# ---------- 2. Quali colonne usare ----------
st.sidebar.header("2. Colonne")


def scegli(etichetta, parole, obbligatoria=False, aiuto=None, dove=st.sidebar):
    opzioni = colonne if obbligatoria else ["(nessuna)"] + colonne
    ipotesi = indovina_colonna(colonne, parole)
    indice = opzioni.index(ipotesi) if ipotesi in opzioni else 0
    scelta = dove.selectbox(etichetta, opzioni, index=indice, help=aiuto)
    return None if scelta == "(nessuna)" else scelta


def valore_fisso(etichetta, chiave, opzioni=None):
    """Se il file non ha la colonna (es. l'elenco di un solo Comune), un valore uguale per tutte le righe."""
    if opzioni:
        predefinito = fissi.get(chiave)
        return st.sidebar.selectbox(etichetta, opzioni,
                                    index=opzioni.index(predefinito) if predefinito in opzioni else 0)
    return st.sidebar.text_input(etichetta, fissi.get(chiave, "")).strip() or None


col_regione = scegli("Regione", ["regione"])
if not col_regione:
    regione_fissa = valore_fisso("Regione di tutti i beni", "regione", ["Non indicata"] + REGIONI)
col_provincia = scegli("Provincia (facoltativa)", ["provincia", "prov"])
if not col_provincia:
    provincia_fissa = valore_fisso("Provincia di tutti i beni (facoltativa)", "provincia")
col_categoria = scegli(
    "Categoria per dividere i dati (facoltativa)",
    ["stato", "destinazione", "tipologia", "categoria", "tipo"],
    aiuto="Ad esempio 'destinato' / 'in gestione', oppure immobile / azienda.",
)
col_numero = scegli(
    "Colonna con il numero di beni (facoltativa)",
    ["numero", "num_beni", "n_beni", "totale", "conteggio", "beni"],
    aiuto="Lasciala vuota se ogni riga è un bene: le righe verranno contate.",
)

with st.sidebar.expander("Posizione esatta dei beni (per la mappa)", expanded=True):
    st.caption("Servono se il file ha una riga per bene. Bastano le coordinate oppure l'indirizzo.")
    col_lat = scegli("Latitudine (o 'lat, lon' in una colonna)",
                     ["latitudine", "latitude", "lat", "geopoint", "coordinate"], dove=st)
    col_lon = scegli("Longitudine", ["longitudine", "longitude", "lon", "lng"], dove=st)
    col_indirizzo = scegli("Indirizzo", ["indirizzo", "ubicazione", "via"], dove=st,
                           aiuto="Se mancano le coordinate, il punto si ricava dall'indirizzo.")
    col_comune = scegli("Comune", ["comune", "citta"], dove=st)
    comune_fisso = None if col_comune else (
        st.text_input("Comune di tutti i beni", fissi.get("comune", "")).strip() or None)
    col_istat = scegli("Codice ISTAT del comune (facoltativo)", ["codiceistat", "codistat", "istat"], dove=st)
    col_descr = scegli("Descrizione da mostrare",
                       ["descrizione", "denominazione", "tipologia", "sottocategoria"], dove=st)

# Tabella di lavoro con nomi standard
lavoro = pd.DataFrame(index=df.index)
lavoro["regione"] = (df[col_regione].map({v: normalizza_regione(v) for v in df[col_regione].unique()})
                     if col_regione else regione_fissa)
lavoro["provincia"] = (df[col_provincia].astype(str).str.strip() if col_provincia
                       else (provincia_fissa or "—"))
lavoro["categoria"] = df[col_categoria].astype(str).str.strip() if col_categoria else "Beni"
if col_numero:
    lavoro["n"] = pd.to_numeric(
        df[col_numero].astype(str).str.replace(".", "", regex=False).str.replace(",", ".", regex=False),
        errors="coerce",
    ).fillna(0)
else:
    lavoro["n"] = 1
lavoro["provincia_mappa"] = lavoro["provincia"].map(
    {v: normalizza_provincia(v) for v in lavoro["provincia"].unique()})
lavoro["comune"] = df[col_comune].astype(str).str.strip() if col_comune else comune_fisso
lavoro["indirizzo"] = df[col_indirizzo].astype(str).str.strip() if col_indirizzo else None
lavoro["descrizione"] = df[col_descr].astype(str).str.strip() if col_descr else None

# Coordinate: prima quelle del file, poi quelle già trovate dagli indirizzi
if col_lat or col_lon:
    lavoro[["lat", "lon"]] = leggi_coordinate(df, col_lat, col_lon)
else:
    lavoro["lat"] = lavoro["lon"] = float("nan")
lavoro["posizione"] = lavoro["lat"].notna().map({True: "dal file", False: None})
lavoro["ricerca"] = None
if col_indirizzo:
    coppie = pd.Series(list(zip(lavoro["indirizzo"], lavoro["comune"])), index=lavoro.index)
    lavoro["ricerca"] = coppie.map({c: chiave_ricerca(*c) for c in coppie.unique()})
    trovate = leggi_cache().drop_duplicates("ricerca", keep="last").set_index("ricerca")
    da_cache = lavoro["lat"].isna() & lavoro["ricerca"].isin(trovate.index)
    if da_cache.any():
        righe = trovate.loc[lavoro.loc[da_cache, "ricerca"]]
        lavoro.loc[da_cache, "lat"] = pd.to_numeric(righe["lat"], errors="coerce").to_numpy()
        lavoro.loc[da_cache, "lon"] = pd.to_numeric(righe["lon"], errors="coerce").to_numpy()
        lavoro.loc[da_cache, "posizione"] = righe["precisione"].to_numpy()

# Punto del Comune: per tutti i beni con il comune, anche senza indirizzo
if col_comune or comune_fisso:
    lavoro[["lat_comune", "lon_comune"]] = coordinate_comuni(
        lavoro["comune"].astype(str), lavoro["provincia"].astype(str), df[col_istat] if col_istat else None)
else:
    lavoro["lat_comune"] = lavoro["lon_comune"] = float("nan")


# ---------- 3. Filtri ----------
st.sidebar.header("3. Filtri")
regioni_presenti = sorted(lavoro["regione"].unique(), key=lambda r: (r not in REGIONI, r))
sel_regioni = st.sidebar.multiselect("Regioni", regioni_presenti, default=regioni_presenti)
province_presenti = sorted(lavoro.loc[lavoro["regione"].isin(sel_regioni), "provincia_mappa"].dropna().unique())
sel_province = (st.sidebar.multiselect("Province (vuoto = tutte)", province_presenti)
                if len(province_presenti) > 1 else [])
categorie = sorted(lavoro["categoria"].unique())
# Ogni categoria ha sempre lo stesso colore, anche quando cambiano i filtri
COLORI = {c: PALETTE[i % len(PALETTE)] for i, c in enumerate(categorie)}
sel_cat = st.sidebar.multiselect("Categorie", categorie, default=categorie)
filtrato = lavoro[lavoro["regione"].isin(sel_regioni) & lavoro["categoria"].isin(sel_cat)]
if sel_province:
    filtrato = filtrato[filtrato["provincia_mappa"].isin(sel_province)]


# ---------- 4. Dashboard ----------
st.title("Beni confiscati alle mafie in Italia")
st.caption(fonte)
with st.expander("Da dove vengono questi dati?"):
    st.markdown(dettagli_fonte)
    st.markdown("""
**Le fonti ufficiali**, per approfondire o aggiornare i dati:
- [ANBSC – Piattaforma Unica delle Destinazioni](https://benidestinati.anbsc.it): l'elenco nazionale ufficiale di immobili e aziende;
- [Open Data Aziende Confiscate](https://aziendeconfiscate.camcom.gov.it): le aziende confiscate;
- [Confiscati Bene](https://www.confiscatibene.it): dati raccolti da Libera e onData;
- i portali open data dei Comuni (es. [Milano](https://dati.comune.milano.it)) e
  [dati.gov.it](https://www.dati.gov.it) (cerca "beni confiscati").

I confini di regioni e province vengono da [openpolis/geojson-italy](https://github.com/openpolis/geojson-italy)
(dati ISTAT). Il punto di ogni Comune viene da [Wikidata](https://www.wikidata.org) (CC0).
Le coordinate ricavate dagli indirizzi vengono da [OpenStreetMap](https://www.openstreetmap.org/copyright).
""")

if filtrato.empty:
    st.warning("Nessun dato con questi filtri.")
    st.stop()

per_regione = (filtrato.groupby("regione", as_index=False)["n"].sum()
               .sort_values("n", ascending=False))
totale = per_regione["n"].sum()
prima = per_regione.iloc[0]

# Numeri chiave
k = st.columns(4)
k[0].metric("Beni totali", f"{totale:,.0f}".replace(",", "."))
k[1].metric("Regioni", int(per_regione["regione"].isin(REGIONI).sum()))
k[2].metric("Prima regione", prima["regione"])
k[3].metric("Quota della prima", f"{prima['n'] / totale:.0%}")

# Per categoria (se ce n'è più di una)
per_cat = filtrato.groupby("categoria", as_index=False)["n"].sum().sort_values("n", ascending=False)
if len(per_cat) > 1:
    st.subheader("Per categoria")
    c = st.columns(len(per_cat[:4]))
    for i, riga in enumerate(per_cat[:4].itertuples()):
        c[i].metric(riga.categoria, f"{riga.n:,.0f}".replace(",", "."), f"{riga.n / totale:.0%} del totale",
                    delta_color="off")

# Grafico per regione
st.subheader("Beni per regione")
dati_graf = filtrato.groupby(["regione", "categoria"], as_index=False)["n"].sum()
ordine = per_regione["regione"].tolist()
fig = px.bar(
    dati_graf, x="n", y="regione", color="categoria", orientation="h",
    category_orders={"regione": ordine},
    color_discrete_map=COLORI,
    labels={"n": "Numero di beni", "regione": "", "categoria": ""},
    barmode="group" if dati_graf["categoria"].nunique() <= 3 else "stack",
)
fig.update_layout(height=max(320, 34 * len(ordine)), legend=dict(orientation="h", y=1.08),
                  margin=dict(l=0, r=10, t=30, b=0))
st.plotly_chart(fig, width="stretch")


# ---------- 5. Mappa ----------
st.subheader("Mappa")
ha_province = filtrato["provincia_mappa"].notna().any()
ha_punti = filtrato["lat"].notna().any()
ha_comuni = filtrato["lat_comune"].notna().any()
quota_esatti = filtrato.loc[filtrato["lat"].notna(), "n"].sum() / max(filtrato["n"].sum(), 1)

tipi = ["Regioni colorate", "Bolle per regione"]
if ha_province:
    tipi += ["Province colorate", "Bolle per provincia"]
if ha_comuni:
    tipi += ["Bolle per comune"]
if ha_punti:
    tipi += ["Punti dei beni"]
if ha_punti or ha_comuni:
    tipi += ["Densità (mappa di calore)"]
predefinito = ("Punti dei beni" if ha_punti and quota_esatti >= 0.5
               else "Bolle per comune" if ha_comuni else "Punti dei beni" if ha_punti else tipi[0])

# Indirizzi non ancora trasformati in coordinate
mancanti = filtrato[filtrato["lat"].isna() & filtrato["ricerca"].notna() & filtrato["posizione"].isna()]
da_cercare = mancanti["ricerca"].drop_duplicates().tolist()
LIMITE = 300  # indirizzi per clic: circa 10 minuti
if da_cercare:
    blocco = da_cercare[:LIMITE]
    riquadro = st.expander("Trova il punto esatto dagli indirizzi")
    riquadro.caption("Gli indirizzi vengono cercati su OpenStreetMap, uno al secondo, e il risultato "
                     "viene salvato. Per tutta Italia usa `python trova_coordinate.py` (vedi README).")
    if riquadro.button(f"Cerca {len(blocco)} indirizzi"):
        barra = st.progress(0.0, "Cerco gli indirizzi…")
        try:
            geocodifica(blocco,
                        lambda fatti, tot: barra.progress(fatti / tot, f"Indirizzo {fatti} di {tot}"))
        except OSError as errore:
            st.error(f"Ricerca interrotta ({errore}). Quelli già trovati sono salvati: riprova più tardi.")
        else:
            st.rerun()

m = st.columns([4, 2, 2])
tipo = m[0].radio("Tipo di mappa", tipi, index=tipi.index(predefinito), horizontal=True)
cat_presenti = sorted(filtrato["categoria"].unique())
cat_mappa = m[1].selectbox("Categoria", ["Tutte"] + cat_presenti) if len(cat_presenti) > 1 else "Tutte"
sfondo = SFONDI[m[2].selectbox("Sfondo", list(SFONDI))]

sulla_mappa = filtrato if cat_mappa == "Tutte" else filtrato[filtrato["categoria"] == cat_mappa]

if tipo in ("Regioni colorate", "Bolle per regione"):
    livello, chiave = "regioni", "regione"
    mappabili = sulla_mappa[sulla_mappa["regione"].isin(REGIONI)]
elif tipo in ("Province colorate", "Bolle per provincia"):
    livello, chiave = "province", "provincia_mappa"
    mappabili = sulla_mappa[sulla_mappa["provincia_mappa"].notna()]
elif tipo == "Bolle per comune":
    livello, chiave = "comuni", None
    mappabili = sulla_mappa[sulla_mappa["lat_comune"].notna()]
elif tipo == "Punti dei beni":
    livello, chiave = None, None
    mappabili = sulla_mappa[sulla_mappa["lat"].notna()]
else:  # densità: il punto esatto se c'è, altrimenti quello del Comune
    livello, chiave = None, None
    mappabili = sulla_mappa.assign(lat=sulla_mappa["lat"].fillna(sulla_mappa["lat_comune"]),
                                   lon=sulla_mappa["lon"].fillna(sulla_mappa["lon_comune"]))
    mappabili = mappabili[mappabili["lat"].notna()]

if mappabili.empty:
    st.info("Nessun bene da mostrare su questa mappa.")
else:
    if livello == "comuni":
        per_comune = (mappabili.groupby(["comune", "lat_comune", "lon_comune"], as_index=False)["n"].sum()
                      .rename(columns={"comune": "nome", "lat_comune": "lat", "lon_comune": "lon"}))
        fig_m = mappa_bolle(per_comune, "comuni", sfondo)
    elif livello:
        aree = (mappabili.groupby(chiave, as_index=False)["n"].sum()
                .rename(columns={chiave: "nome"}))
        crea = mappa_aree if "colorate" in tipo else mappa_bolle
        fig_m = crea(aree, livello, sfondo)
    elif tipo == "Punti dei beni":
        punti = mappabili.rename(columns={"descrizione": "Descrizione", "comune": "Comune",
                                          "provincia": "Provincia", "regione": "Regione"})
        punti = punti.rename(columns={"indirizzo": "Indirizzo", "posizione": "Posizione"})
        hover = [c for c in ["Indirizzo", "Descrizione", "Comune", "Provincia", "Regione", "Posizione"]
                 if c in punti and punti[c].notna().any() and (punti[c] != "—").any()]
        # Cerca un bene preciso e ingrandisci sul suo punto
        punti["etichetta"] = (
            punti[hover[:3]].fillna("").astype(str)
            .agg(lambda r: " · ".join(v for v in r if v and v not in ("nan", "—")), axis=1)
            if hover else punti.index.astype(str))
        scelto = st.selectbox("Vai a un bene (scrivi per cercare)", ["Tutti i beni"] + sorted(punti["etichetta"].unique()))
        evidenziato = None if scelto == "Tutti i beni" else punti[punti["etichetta"] == scelto].iloc[0]
        fig_m = mappa_punti(punti, COLORI, hover, sfondo, evidenziato)
        if evidenziato is not None:
            st.markdown("**" + scelto + "**  \n" + "  \n".join(
                f"{c}: {evidenziato[c]}" for c in hover[3:] if pd.notna(evidenziato[c]))
                + f"  \nCoordinate: {evidenziato['lat']:.5f}, {evidenziato['lon']:.5f} · "
                f"[apri in OpenStreetMap](https://www.openstreetmap.org/?mlat={evidenziato['lat']:.6f}"
                f"&mlon={evidenziato['lon']:.6f}#map=18/{evidenziato['lat']:.6f}/{evidenziato['lon']:.6f})")
    else:
        raggio = st.slider("Raggio della mappa di calore", 5, 50, 15)
        fig_m = mappa_densita(mappabili, raggio, sfondo)
    st.plotly_chart(fig_m, width="stretch")

    esclusi = sulla_mappa["n"].sum() - mappabili["n"].sum()
    if esclusi > 0:
        motivo = ("regione non riconosciuta o 'Altre regioni'" if livello == "regioni"
                  else "provincia non riconosciuta" if livello == "province"
                  else "comune non riconosciuto, per esempio perché unito ad altri dopo il 2019"
                  if livello == "comuni"
                  else "non hanno ancora il punto esatto: li vedi in 'Bolle per comune'"
                  if tipo == "Punti dei beni" and ha_comuni
                  else "senza coordinate, o indirizzo non trovato su OpenStreetMap")
        quanti = f"{esclusi:,.0f}".replace(",", ".")
        st.caption(f"{quanti} beni non sono sulla mappa ({motivo}).")

# Dettaglio per provincia
if col_provincia:
    st.subheader("Prime 15 province")
    prov = (filtrato.groupby(["provincia", "regione"], as_index=False)["n"].sum()
            .sort_values("n", ascending=False).head(15))
    fig2 = px.bar(prov, x="provincia", y="n", color="regione",
                  labels={"n": "Numero di beni", "provincia": ""})
    fig2.update_layout(margin=dict(l=0, r=10, t=10, b=0))
    st.plotly_chart(fig2, width="stretch")

# Tabella e download
st.subheader("Tabella")
tab = dati_graf.pivot_table(index="regione", columns="categoria", values="n", aggfunc="sum", fill_value=0)
tab["Totale"] = tab.sum(axis=1)
tab = tab.sort_values("Totale", ascending=False)
st.dataframe(tab.style.format("{:,.0f}"), width="stretch")
st.download_button("Scarica la tabella (CSV)", tab.to_csv(sep=";").encode("utf-8-sig"),
                   "beni_per_regione.csv", "text/csv")

non_riconosciute = sorted(set(lavoro["regione"]) - set(REGIONI) - {"Altre regioni"})
if non_riconosciute:
    st.info("Valori di regione non riconosciuti (controlla il file): " + ", ".join(non_riconosciute[:10]))
