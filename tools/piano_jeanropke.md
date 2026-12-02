# Dati di jeanropke (GTAVIMap)

Fatto il 2026-11-30 (vedi registro, voce 13). Da ricordare:
- Il sito consente il riuso dei dati ("You may reuse the data collected by GTAVIMap"); il codice e l'interfaccia no: non copiarli.
- Coordinate x,y dei file native-*.json = coordinate di gioco gtadb: poster con la stessa formula di luoghi_gtadb.py.
- Nomi e descrizioni: https://jeanropke.github.io/GTAVIMap/locales/en.json (usato il 2026-11-30, voce 14 del registro).
  I codici "Configured code" coincidono con le guide: buona prova di affidabilità.
- Un punto solo di GTAVIMap = una fonte: tag "Una sola fonte". Coincide con le guide = spillo esatto.
- Casseforti a tastierino: livello spento di partenza, diviso per zona (richiesta dell'utente).
- Dal 2026-12-01 c'è il passaggio notturno `tools/gtavimap.py` (nel workflow "Verifica luoghi Leonida", dopo gtadb):
  legge i file pubblici `data/gtavi/*.json` e `locales/en.json` (robots.txt rispettato, TaccuinoLeonidaBot) e
  aggiorna da solo SOLO `leonida/extra.json` e `leonida/casseforti.json`: punti spostati, codici cambiati, punti tolti,
  punti nuovi nei gruppi già mostrati (parole vietate escluse, zona dal punto più vicino, quartiere da gtadb).
  `leonida/data.json` non lo tocca mai: luoghi spostati o spariti e categorie nuove vanno nel rapporto.
  Freno: file non scaricato o gruppo con meno dell'80% dei punti → quel gruppo resta com'era.
  Stato in `tools/gtavimap_stato.json` (chiavi brevi ↔ chiavi GTAVIMap, punti esclusi apposta, gruppi già visti):
  per escludere a mano un punto, aggiungi la sua chiave GTAVIMap a "esclusi".
- Zone e quartieri per veicoli, covi, casseforti e segreti: `leonida/zone.json` (quadretti di 10 unità con zona e quartiere),
  creato da `tools/zone_mappa.py` con i luoghi di gtadb.org e le zone di extra.json/casseforti.json. Non serve rifarlo ogni notte.
- Foto indicative dei luoghi (dal 2026-12-02): `tools/foto_luoghi.py`, nel workflow dopo GTAVIMap. Foto di gioco di gtadb.org
  (CC BY 4.0), solo posti con un nome certo, grandi, nitide, senza volti in primo piano; le 113 candidate sono state guardate
  a mano e 38 escluse (`tools/foto_stato.json`, "esclusi_a_mano"). In `leonida/foto/` (640 px) e `leonida/foto.json`.
  Schede: dal grado Percorso (segreti: Posizione), mai per "Zona indicativa". Casseforti a tastierino: solo la foto del negozio stesso.
