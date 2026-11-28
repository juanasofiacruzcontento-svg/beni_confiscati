# Dashboard dei beni confiscati alle mafie (Python + Streamlit)

Una dashboard che legge i dati aperti sui beni confiscati e mostra totali, grafici per regione e provincia, una mappa e una tabella da scaricare.

## 1. Installazione

Serve Python 3.10 o più recente.

```bash
cd beni_confiscati
python -m venv .venv
# Windows:      .venv\Scripts\activate
# Mac / Linux:  source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Avvio

```bash
streamlit run app.py
```

Si apre il browser su http://localhost:8501. Alla partenza vedi **tutta Italia** (open data ANBSC, 36.301 beni). Non devi inserire nessun dato: sono già nella cartella `dati/`. Nella barra laterale, in "Quali dati vuoi vedere", puoi passare agli altri due esempi.

## 3. Da dove vengono i dati

**L'app non scarica da sola i dati delle confische.** Usa i tre file già salvati nella cartella `dati/`. In cima alla dashboard il riquadro "Da dove vengono questi dati?" dice sempre chi ha pubblicato i dati che stai guardando.

| Esempio | Chi lo pubblica | Cosa c'è | Si vede il punto esatto? |
|---|---|---|---|
| `dati/esempio_italia.csv` (predefinito) | **ANBSC**, open data su [dati.gov.it](https://www.dati.gov.it), licenza CC BY 4.0, presi dalla raccolta [beni-confiscati-opendata](https://github.com/MirkoSpeciale/beni-confiscati-opendata) di Mirko Speciale (UNIPA). Aggiornati al **2019** (ultimo decreto: ottobre 2019). | **36.301 beni in tutta Italia**, uno per riga: 14.874 immobili destinati, 17.453 immobili in gestione, 952 aziende destinate, 3.022 aziende in gestione. Comune, categoria, destinatario e, per i destinati, l'indirizzo | Tutti sono nel loro **comune**. Il punto esatto si ricava dall'indirizzo, che c'è solo per i 15.443 beni destinati |
| `dati/esempio_regioni.csv` | Libera, su dati ANBSC (l'Agenzia nazionale per i beni sequestrati e confiscati), al 24/11/2026. I numeri sono copiati a mano nel file. | Numero di beni *destinati* e *in gestione* per le regioni principali | No: ci sono solo i totali per regione |
| `dati/esempio_milano.csv` | Comune di Milano, [dataset DS147](https://dati.comune.milano.it/dataset/2c48e7c0-6e86-4a0a-95de-b9ea0564efcd), giugno 2026, licenza CC BY. Il file è scaricato così com'è. | I 274 immobili confiscati passati al Comune, uno per riga, con indirizzo, tipologia e destinazione | Sì: le coordinate si ricavano dall'indirizzo (vedi sotto) |

Per approfondire o aggiornare i dati, queste sono le fonti:

| Fonte | Cosa contiene | Indirizzo |
|---|---|---|
| ANBSC – Piattaforma Unica delle Destinazioni | Fonte ufficiale nazionale: immobili e aziende destinati e in gestione | https://benidestinati.anbsc.it |
| Open Data Aziende Confiscate (ANBSC + Unioncamere/InfoCamere) | Aziende confiscate in via definitiva, con settore e forma giuridica | https://aziendeconfiscate.camcom.gov.it |
| Confiscati Bene (Libera + onData) | Dati aperti e dataset sulla trasparenza dei Comuni | https://www.confiscatibene.it |
| Portali open data di Comuni e Regioni | Elenchi dei beni assegnati a quel Comune, es. Milano | https://dati.comune.milano.it (cerca "beni confiscati") |
| Catalogo nazionale | Cerca "beni confiscati" per trovare altri dataset | https://www.dati.gov.it |
| Relazioni ANBSC e Libera ("Raccontiamo il bene") | Tabelle per regione in PDF, utili per controllare i totali | sito ANBSC, https://www.libera.it |

**Aggiungere un altro file** (per chi modifica il codice): salva il CSV in `dati/` e aggiungi una voce al dizionario `ESEMPI` in `app.py`, con il nome del file, la fonte e, se il file è di un solo Comune, i valori fissi di regione, provincia e comune. Comparirà fra le scelte della barra laterale. Nella sezione "Colonne" l'app indovina quale colonna è la regione, la provincia, la categoria e così via; lì puoi correggerle.

- **Una riga per bene**: lascia vuota la "colonna con il numero di beni" e l'app conta le righe.
- **Dati già aggregati** (come `dati/esempio_regioni.csv`): indica la colonna con il numero.

## 4. Mappa

Nella sezione "Mappa" scegli come vedere i beni:

| Tipo di mappa | Cosa mostra | Quando c'è |
|---|---|---|
| Regioni colorate | ogni regione colorata dal chiaro allo scuro in base al numero di beni | sempre |
| Bolle per regione | un cerchio al centro di ogni regione, grande quanto il numero di beni | sempre |
| Province colorate / Bolle per provincia | lo stesso, per provincia | se il file ha la colonna provincia (nome o sigla, es. "Palermo" o "PA") |
| Bolle per comune | un cerchio su ogni comune, grande quanto i suoi beni. Funziona per tutta Italia anche senza indirizzi | se il file ha la colonna comune |
| Punti dei beni | il punto esatto di ogni bene, colorato per categoria, con indirizzo e precisione al passaggio del mouse | se il file ha le coordinate o l'indirizzo |
| Densità (mappa di calore) | le zone con più beni vicini; usa il punto esatto se c'è, altrimenti quello del comune | se il file ha il comune, le coordinate o l'indirizzo |

**Vai a un bene.** Nella mappa a punti, il menu "Vai a un bene" ti fa cercare un immobile per indirizzo. La mappa si avvicina e lo cerchia. Sotto trovi le coordinate e un link per aprirlo su OpenStreetMap.

Nei filtri della barra laterale puoi scegliere regioni, **province** e categorie. Sopra la mappa puoi mostrare una sola categoria (es. solo i beni "destinati") e cambiare lo sfondo. Gli sfondi Chiaro, Scuro e Stradale si scaricano da internet. "Nessuno" funziona anche offline.

**Posizione esatta.** Nella barra laterale, in "Posizione esatta dei beni", indica una di queste:
- le colonne di latitudine e longitudine, oppure una sola colonna con "lat, lon" (es. `geo_point_2d` dei portali open data). Accetta la virgola decimale (`38,1157`), corregge latitudine e longitudine se sono invertite e scarta i punti fuori dall'Italia;
- **solo l'indirizzo** (e il comune). Sopra la mappa compare il pulsante "Trova il punto esatto": l'app cerca ogni indirizzo su [OpenStreetMap Nominatim](https://nominatim.openstreetmap.org), uno al secondo come chiedono le sue regole, e salva il risultato in `dati/coordinate_trovate.csv`. La volta dopo non serve internet. Per l'esempio di Milano gli indirizzi sono già stati cercati.

**Punto esatto per tutta Italia.** L'esempio nazionale ha 7.938 indirizzi diversi. OpenStreetMap accetta una richiesta al secondo, e per ogni indirizzo l'app fa più tentativi: in tutto servono **circa 4-5 ore**. Per questo:
- nella dashboard il pulsante cerca al massimo 300 indirizzi per volta, quelli dei beni filtrati. Scegli una provincia nei filtri, per esempio Palermo, e premi il pulsante;
- per tutta Italia lancia lo script da terminale, anche di notte. Puoi fermarlo con Ctrl+C e rilanciarlo: riparte da dove era arrivato.

```bash
python trova_coordinate.py                      # tutta Italia (esempio nazionale)
python trova_coordinate.py --regione Calabria   # solo una regione
python trova_coordinate.py --provincia Palermo  # solo una provincia
python trova_coordinate.py mio_file.csv --indirizzo Indirizzo --comune Comune
```

Gli indirizzi ANBSC sono spesso incompleti, per esempio "C/DA", "VIA NAZIONALE" senza numero o "SEZIONE MARCO SIMONE". Nei comuni piccoli OpenStreetMap spesso non ha i numeri civici. Su un campione di 15 beni presi a caso: 1 trovato al numero civico, 9 sulla via, 5 non trovati. Quelli non trovati restano visibili in "Bolle per comune".

Al passaggio del mouse su un punto, "Posizione" dice quanto è preciso:

| Posizione | Significato |
|---|---|
| dal file | coordinate scritte nel file originale |
| (in "Bolle per comune") | il punto del Comune, da Wikidata: dice in che comune è il bene, non dove |
| numero civico | OpenStreetMap ha trovato proprio quel numero civico |
| solo la via | il civico non c'è su OpenStreetMap: il punto è sulla via, non sull'edificio |
| zona o comune | trovato solo il quartiere o il comune: il punto è indicativo |
| non trovato | l'indirizzo non è sulla mappa; correggilo nel file, oppure cancella la riga da `coordinate_trovate.csv` e riprova |

Sotto la mappa vedi quanti beni non sono stati mostrati e perché, per esempio "Altre regioni" nei dati d'esempio.

I confini di regioni e province vengono da [openpolis/geojson-italy](https://github.com/openpolis/geojson-italy) (dati ISTAT, con le nuove province sarde del 2025). Sono semplificati per pesare meno e sono salvati in `dati/`. Il punto di ognuno dei 7.836 comuni viene da [Wikidata](https://www.wikidata.org) (licenza CC0) ed è in `dati/comuni.csv`.

## 5. File del progetto

```
beni_confiscati/
├── app.py            la dashboard
├── pulizia.py        lettura dei file e pulizia dei nomi di regione
├── mappa.py          mappe, confini, riconoscimento delle province e delle coordinate
├── geocodifica.py    dall'indirizzo alle coordinate con OpenStreetMap
├── trova_coordinate.py  cerca il punto esatto di tutti i beni di un file (anche tutta Italia)
├── requirements.txt  librerie
└── dati/
    ├── esempio_italia.csv      open data ANBSC, 36.301 beni in tutta Italia
    ├── esempio_regioni.csv     Libera su dati ANBSC, totali per regione
    ├── esempio_milano.csv      Comune di Milano, un immobile per riga
    ├── coordinate_trovate.csv  indirizzi già cercati su OpenStreetMap
    ├── comuni.csv              punto di ogni comune (Wikidata)
    ├── regioni.geojson   confini delle 20 regioni
    └── province.geojson  confini delle 110 province
```

`pulizia.py` legge CSV con `;` `,` o tab e in UTF-8 o Latin-1. Riporta i nomi delle regioni a una forma unica, per esempio da "SICILIA" o "Trentino-Alto Adige/Südtirol" a "Sicilia" o "Trentino-Alto Adige".

## 6. Idee per andare avanti (parte AI del progetto)

1. **Più Comuni insieme**: unisci gli elenchi di più Comuni (Palermo, Napoli, Roma…) in un solo file con le colonne regione, comune e indirizzo, e confrontali sulla mappa.
2. **Beni per abitante**: unisci i dati ISTAT sulla popolazione e calcola i beni ogni 100.000 abitanti.
3. **Tempi di destinazione**: se il file ha le date di confisca e di destinazione, calcola quanti anni passano in media.
4. **AI sui testi**: estrai persone, aziende ed enti dalle notizie (ad esempio con spaCy `it_core_news_lg` o un modello linguistico) e disegna la rete con `networkx`. Ricorda che un collegamento in un testo non è una prova: verifica sempre la fonte.

## Note sui dati d'esempio

**Tutta Italia (ANBSC).** I quattro elenchi ANBSC sono stati uniti in un solo file, con le colonne `tipo` (Immobile / Azienda) e `stato` (Destinato / In gestione). Regione, provincia e comune sono i nomi "validati" della raccolta di Mirko Speciale. 408 beni sono in comuni che dopo il 2019 si sono uniti ad altri, per esempio Sorbolo o Valle Mosso: compaiono nelle mappe per regione e provincia, ma non in "Bolle per comune". 34 beni sono nella provincia "Sud Sardegna", che non esiste più e non ha un unico equivalente fra le province del 2025. I totali sono più bassi di quelli di oggi (vedi sotto) perché il file è fermo al 2019.

**Italia per regione.** Libera ha diffuso i numeri solo per le regioni principali. "Altre regioni" è la differenza dal totale nazionale (25.860 destinati, 19.316 in gestione). Per i destinati include anche il Lazio, che non è stato pubblicato da solo.

**Milano.** Il file del Comune non ha né coordinate né la colonna regione: regione, provincia e comune ("Lombardia", "Milano") sono impostati dall'esempio. Le coordinate vengono da OpenStreetMap (© contributori OpenStreetMap, licenza ODbL), non dal Comune.
