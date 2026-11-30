# Aggiornamento giornaliero del Taccuino di Leonida

Istruzioni per chi aggiorna i dati a mano e descrizione della verifica notturna automatica. L'app è una guida **senza spoiler** di GTA VI a auto nascoste, covi (Illegal Operations) e casseforti. L'unico file da modificare è `leonida/data.json`. Non toccare `index.html`, `sw.js`, le immagini, `android-leonida/` o `.github/`.

## Regola numero uno: niente spoiler della storia
Chi usa l'app non deve scoprire nulla della trama. Quindi, nei testi (`n`, `a`, `h1`, `h2`, `pos`, `tags`, `codes`):
- **mai** nomi di personaggi della storia, missioni, eventi della trama, rifugi dei protagonisti, finali;
- **mai** frasi come "dopo la missione…", "nel capitolo…": il capitolo va solo nel campo `ch`;
- gli attrezzi che si sbloccano con la storia si descrivono in modo generico ("l'attrezzo per clonare le chiavi, che ottieni più avanti");
- **esclusi del tutto**: casseforti, porte, garage e auto che fanno parte di missioni principali; rapine a banche e gioiellerie (codici casuali); i rifugi della storia;
- nel dubbio, **non aggiungere**.

`tools/verifica_dati.py` blocca le parole vietate più note, ma non può capire tutto: rileggi ogni testo nuovo.

## Affidabilità
- Aggiungi un luogo solo se **almeno due fonti indipendenti** concordano su posizione (e codice, se c'è). Con una sola fonte puoi aggiungerlo, ma l'app lo nasconderà di base (lo mostra solo a chi sceglie di vedere i luoghi poco verificati).
- Se le fonti sono in disaccordo, scrivilo nel testo e metti un tag con "discussa"/"discusso" (es. `"Posizione discussa"`, `"Codice discusso"`).
- Codici che cambiano tra partite: nota `"può cambiare tra le partite"` e tag `"Può variare"`.
- Fonti buone: guide con tabelle e più verifiche (Raiddex, CodexHQ, Skycoach, GTA Field Guide, Op.gg, Dexerto, PowerPyx, IGN, Game8, GTABase, MapGenie, Timesaver, Outputlag). Forum e social solo come conferma, mai da soli.
- Correggi i luoghi esistenti se nuove fonti affidabili li smentiscono; togli quelli rivelatisi falsi.
- Riscrivi sempre con parole tue (niente frasi copiate dalle guide).

## Capitolo (`ch`)
- Numero da 1 a 5 solo se almeno una fonte affidabile dice da quando è disponibile; altrimenti `null`.
- Se un luogo richiede un attrezzo o una funzione che arriva con la storia, metti il capitolo in cui arriva (prudenza: nel dubbio il più alto).

## Formato di ogni luogo
```json
{"t":"c","n":"Nome","a":"Zona","p":[x,y],"ch":null,"tags":["Senza tracker"],
 "h1":"Indizio vago","h2":"Percorso: come arrivarci / dove sta l'indizio del codice",
 "pos":"Posizione esatta","codes":[["Cassaforte","1234","nota o stringa vuota"]],
 "vid":"IDvideo11ch","src":"Fonte 1, Fonte 2"}
```
- `t`: `c` auto, `h` covo, `s` cassaforte fuori dai covi, `x` luogo segreto (case nascoste, relitti, eventi strani, armi uniche fuori dai covi).
- `jr` (facoltativo): codice del punto nei dati di GTAVIMap (jeanropke) da cui viene lo spillo esatto. Non toccarlo a mano.
- `wp` (facoltativo): tappe di un percorso, lista di `[x, y, "etichetta"]`; compaiono numerate sulla mappa quando apri il luogo al grado Posizione.
- `extra.json`: collezionabili, scansioni, attività ed eventi casuali (GTAVIMap) per il livello "Collezionabili e attività". Punti `[x, y, gruppo, zona, nome, codice]`.
- `casseforti.json`: punti delle casseforti a tastierino (GTAVIMap) per il livello che si accende dai Filtri. Formato: `[x, y, zona, codice]`.
- `rt` (solo per i luoghi segreti): una frase su cosa succede se ci torni (ricompare? si ripete?). Se le guide non lo dicono, scrivilo.
- `uv` (covi, casseforti, luoghi segreti): elenco di quello che si prende una volta sola.
- `v` (solo per le auto): tipo di veicolo per l'icona, uno tra `super`, `sport`, `muscle`, `suv`, `pickup`, `berlina`, `epoca`, `buggy`, `moto`, `furgone`, `bici`, `barca`, `aereo`, `elicottero`, `caddy` (golf cart), `scooter` (scooter per anziani).
- Tag `Zona indicativa`: il punto sulla mappa è il centro del quartiere, non l'indirizzo. Anche al livello "Posizione" la mappa mostra il cerchio e non lo spillo. I veicoli unici ("Standout") aggiunti il 29/11 hanno tutti questo tag: quando una guida dà il punto preciso, correggi `p` e togli il tag.
- I gradi d'aiuto vanno dal più vago al più preciso: `a` → `h1` → `h2` → `pos` → `codes`. L'indizio `h1` non deve dire il nome del posto.
- `src`: fonti separate da virgola (l'app conta le virgole per decidere se il luogo è confermato).
- `vid`: solo l'ID YouTube (11 caratteri) di un video specifico sul luogo, con titolo e descrizione coerenti con le guide; altrimenti `null`. Preferisci IGN e canali di guide.
- `p`: coordinate sulla mappa `leonida/img/map.jpg` in una base **1650 × 2270** (x da sinistra, y dall'alto); `null` se non si sa dove sia.

Punti di riferimento (base 1650 × 2270): Port Gellhorn 505,805 · Draper Island 405,675 · Gellhorn Raceway 495,990 · Grayson 615,495 · Bonanza 787,318 · Mount Kalaga 800,510 · Thrillbilly Mud Club 790,705 · Ambrosia 915,805 · Lake Leonida 1000,700 · Belville 1085,895 · Waning Sands 1220,730 · Little Hardin Island 1270,560 · Leaf Links 1280,945 · Penmarch Isle 1320,1000 · Washington Island 1370,975 · La Perle 1120,1050 · Stockyard 1180,1015 · Rialto Islands 1265,1060 · Casanova Island 1315,1075 · Vespucci Island 1280,1100 · Balsero 965,1130 · Rockridge 1080,1125 · Crosstown 1150,1125 · Starfish Island 1300,1160 · Ocean Beach 1420,1180 · Little Cuba 1090,1205 · Downtown 1160,1210 · Waxman Island 1270,1205 · Salton 1140,1220 · Emerald Springs 760,950 · Capri 470,1195 · Belpoint 290,1240 · Breakwater Quarry 712,1322 · Big Pine 650,1405 · Bobcat Key 540,1460 · Peacock Bay 1060,1445 · Peacock Estates 1095,1495 · Gloriana Key 1305,1415 · Hamlet 925,1550 · Boone Speedway 905,1580 · Watson Bay 715,1590 · Pelican Valley 860,1660 · Cottonmouth Lake 840,1750 · Key Lento 940,1880 · Riquezas Keys 360,1875 · Mile Zero Air Station 455,1980.

## Verifica notturna automatica (senza chiavi)
Ogni notte il workflow **"Verifica luoghi Leonida"** (`.github/workflows/aggiorna-leonida.yml`) esegue `tools/aggiorna_dati.py`:
- legge le guide elencate in `tools/fonti.json` (aggiungine o togline liberamente);
- per ogni luogo cerca le parole chiave del campo `k` (nomi in inglese, minuscoli) e conta in quante guide compare (`auto.menzioni`) e quante confermano ogni codice (`auto.conferme`);
- un luogo citato da almeno due guide diventa "confermato" e compare nell'app;
- se nessuna guida conferma il nostro codice e almeno due indicano lo stesso codice diverso, aggiunge il tag `Codice da ricontrollare` e l'app lo nasconde; il tag sparisce da solo quando il codice torna confermato;
- se raggiunge meno di 3 pagine non cambia nulla;
- scrive `tools/rapporto_fonti.md` con lo stato delle fonti, i codici da ricontrollare e le **possibili novità**, che non entrano mai nell'app da sole.

## Aggiungere novità (a mano)
1. Leggi `tools/rapporto_fonti.md` e controlla le possibili novità su almeno due guide.
2. Aggiungi il luogo in `leonida/data.json` con tutti i campi, comprese le parole chiave `k`; aggiorna `"aggiornato"` e `"note"`.
3. Esegui `python3 tools/verifica_dati.py` finché non dice OK.
4. Aggiungi una riga in cima a `tools/registro_aggiornamenti.md` e fai commit su `main`.


## Mappa interattiva

La mappa usa Leaflet (`leonida/lib/`), con due sfondi: **Dettagliata** (tasselli di gtadb.org, CC BY 4.0, in `leonida/tiles/`) e **Poster**. Icone per categoria e tipo di veicolo, gruppi con il numero quando la mappa è lontana, scheda veloce al tocco (Apri la scheda / Segna trovato / Condividi), pannello Filtri, schermo intero, salvataggio dei progressi da copiare e incollare. Il link condiviso (`#id`) mostra il luogo solo a chi è già arrivato a quel capitolo.

- I tasselli li scarica il workflow **Scarica mappa Leonida** (`.github/workflows/scarica-mappa-leonida.yml`): la prima volta va avviato a mano, poi gira ogni lunedì. Circa 7.800 immagini, 42 MB. Se mancano, l'app usa il poster e lo segnala.
- Le coordinate `p` restano quelle del poster (base 1650×2270): l'app le converte con le costanti `TS` in `index.html`.
- **Posizioni più precise**: gtadb.org pubblica oltre 5.000 luoghi con nome (`map/data/6/landmarks.json`, CC BY 4.0). Coordinate del gioco → poster: `X=(gx+16384)/32`, `Y=(16384-gy)/32`, poi `x=(4X-637.894)/1.16226`, `y=(4Y-635.266)/1.15611`. Quando una guida nomina un luogo preciso (un negozio, un motel, una pista), usa quel punto: per un edificio togli `Zona indicativa` (spillo esatto); per un complesso grande (pista, aeroporto, stadio) lascialo, così resta il cerchio centrato sul complesso.
- I nomi dei quartieri sulla mappa sono nell'elenco `LBL` di `index.html`.
- Campo `lm` = `["L123", dx, dy]`: il luogo è agganciato al punto gtadb `L123` (più uno spostamento). Ogni notte `tools/luoghi_gtadb.py` lo riallinea se gtadb.org corregge quel punto.
- Campo `lk` = tipi di posto in inglese (`motel`, `hangar`, `gas station`...): per le "zone indicative" lo script propone nel rapporto i luoghi gtadb di quel tipo nei dintorni. Le proposte vanno controllate a mano.

## Posizioni segnate dai giocatori

Nella scheda veloce della mappa c'è "L'hai trovato? Segna il punto esatto": il punto resta sul telefono (campo `fix` nel salvataggio) e con Filtri → "Copia le tue posizioni" diventa un testo `id | x,y | nome` in coordinate del poster. Per metterle nell'app per tutti: aggiorna `p` di quel luogo e togli `Zona indicativa`.

## Valori stimati (bottino e prezzi)

- In Impostazioni c'è "Mostra i valori stimati": è **spento di base**, così chi vuole la sorpresa non vede cifre.
- Se lo accendi, nell'ultimo grado di aiuto di ogni scheda compaiono il bottino tipico di covi e casseforti e i prezzi delle auto (vendita o registrazione).
- Una cifra entra nell'app solo se almeno **due guide** sono d'accordo, sempre arrotondata e con "circa" o "di solito". Se le guide non sono d'accordo, niente cifra.
- Ogni notte il controllo confronta le nostre stime con le cifre delle guide: quelle che non tornano finiscono nel rapporto, alla voce "Valori stimati da ricontrollare". L'app non le cambia da sola.

## Regole sulle fonti (a norma di legge)

- Dalle guide si prendono solo **fatti** (dove si trova un veicolo, un codice), riscritti con parole nostre, e ogni fonte è citata. Non si copiano testi, immagini o archivi di altri siti.
- Si usano in blocco solo dati con una licenza che lo permette: oggi gtadb.org (CC BY 4.0, citato nell'app e sotto la mappa).
- Il controllo notturno si presenta come `TaccuinoLeonidaBot`, rispetta il `robots.txt` di ogni sito e legge ogni pagina una volta al giorno.
- Archivi come quello di GTABase non si scaricano: si possono usare solo con il loro permesso scritto.
- Per confermare il punto esatto di un singolo covo o di una cassaforte si può leggere, una pagina alla volta, la coordinata di gioco pubblicata da una mappa della community (per esempio LeonidaPulse o gta-6-map.com), solo se coincide con la descrizione delle guide. La fonte va citata nella scheda. Non si copiano liste intere né si scaricano gli archivi di questi siti.
