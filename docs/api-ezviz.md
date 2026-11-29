# Note sulle API cloud EZVIZ

Riassunto di ciò su cui l'integrazione si appoggia. Non è documentazione
ufficiale: è quanto emerge dal codice di `pyezvizapi` (Apache-2.0) alla versione
**2.6.0**, il minimo dichiarato in `manifest.json`. La versione effettivamente
installata la decide Home Assistant core, che dipende dalla stessa libreria per
l'integrazione EZVIZ ufficiale. Serve per capire cosa può rompersi e dove
guardare.

## Autenticazione

- Login: `POST /v3/users/login/v6`, con la password cifrata RSA usando la chiave
  pubblica ottenuta da `/v3/users/publickey`.
- Host iniziale per regione (`apiieu.ezvizlife.com` per l'Europa). Dopo il login
  la sessione può essere rediretta su un altro host: la libreria lo segue da sé.
- `meta.code 6002` = richiesta di verifica in due passaggi: serve il codice
  inviato via SMS/email, inoltrato come `sms_code` al login successivo.
- La sessione (`sessionId`, `rfSessionId`) viene rinnovata dalla libreria, che
  avvisa tramite callback; l'integrazione la salva nel config entry.

## Elenco e stato dei dispositivi

- `GET /v3/userdevices/v1/resources/pagelist`: una sola risposta con tutto
  (anagrafica, connessione, stato, Wi-Fi, risorse, upgrade, interruttori).
  `pyezvizapi` la riorganizza per serial.
- Il citofono si riconosce dal campo `deviceInfos.deviceCategory`, che per la
  famiglia HP5/HP7 vale `BDoorBell` (le stazioni interne con schermo: `DBScreen`).
- L'integrazione fa **una sola** richiesta per ciclo di polling e la riusa sia
  per lo stato sia per la rotta dei relè.

## Apertura dei relè

```text
PUT /v3/iot-feature/action/{serial}/{resource}/{localIndex}/DoorLockMgr/RemoteUnlockReq

{
  "unLockInfo": {
    "bindCode":    "<codice del terminale registrato>",
    "lockNo":      1,
    "streamToken": "",
    "userName":    "<utente della sessione>"
  }
}
```

- `resource` è normalmente `Video` e `localIndex` `1`: si ricavano da
  `resourceInfos` del dispositivo, scegliendo la risorsa `Video` — la stessa
  rotta che usa l'app.
- `lockNo` è il numero del relè. Nella libreria `door_unlock()` usa **2** e
  `gate_unlock()` usa **1**. Non è una garanzia sull'impianto: per questo i due
  numeri sono opzioni.
- `bindCode` viene dedotto dall'elenco dei terminali registrati
  (`GET /v3/terminals`, filtrato per nome `Hassio`), con fallback a
  `featureCode + userId`.
- Esiste anche `RemoteLockReq`, che l'integrazione **non** usa: chiudere un
  relè momentaneo non ha senso e il comportamento sui citofoni non è chiaro.

## Video

- `GET /v3/streaming/vtm/{serial}/{channel}` restituisce la configurazione del
  server di relay (host, porta, URL di servizio).
- `GET /vtdutoken2` restituisce i token di streaming.
- Con questi si costruisce un URL del protocollo proprietario *ysproto*, non
  RTSP: la libreria apre una sessione TCP, riceve pacchetti RTP/MPEG-PS e li
  riassembla in MPEG-TS con ffmpeg.
- **Il canale conta.** Il server VTM è associato a una *risorsa*, non al
  dispositivo. Se non si indica il canale, la libreria prende la prima risorsa
  del dispositivo: su questi citofoni è quella `global`, che non ha un VTM
  associato, e si ottiene `Could not find VTM server for resource ...`. Il
  valore giusto è il `localIndex` della risorsa `Video` (1 sull'HP5 osservato).
  L'integrazione lo ricava da sé dal payload del dispositivo.
- Il flusso può essere cifrato (AES, chiave derivata dal codice di verifica a 6
  caratteri): dal firmware V5.3.6 lo è per default.
- L'RTSP locale esiste solo su alcuni firmware. Il cloud lo annuncia in
  `CONNECTION.localRtspPort`; **attenzione**, la libreria normalizza a `554`
  anche quando il dispositivo non ne dichiara nessuna, quindi l'integrazione si
  fida solo del valore grezzo (`reported_local_rtsp_port`).

## Eventi

- Push: MQTT (`/v1/getClientId` per registrarsi), canale 99, messaggi cifrati
  che la libreria decodifica.
- Cronologia: `GET /v3/unifiedmsg/list`, limitata alle ultime ~50 notifiche.
- Codici riconosciuti: **2701** squillo del campanello, **10242** apertura
  registrata. `customerType` può indicare il metodo (per esempio `Card` → tag
  RFID), ma spesso è assente.
- Ogni evento ha un `msgId`, usato per la deduplica: lo stesso evento può
  arrivare sia dal push sia dalla cronologia.

## Limiti pratici

- Circa **10 dispositivi attivi** per account; più client sullo stesso account
  si scalzano la sessione.
- Il cloud risponde a volte **504**: va trattato come errore temporaneo.
- Nessuna garanzia di stabilità: endpoint e campi possono cambiare senza
  preavviso. Se qualcosa si rompe, il primo posto da controllare è il
  changelog di `pyezvizapi`.
