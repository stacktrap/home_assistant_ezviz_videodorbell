# Ricognizione su EZVIZ HP5 (HPD5)

Cosa riporta davvero l'hardware, rilevato con `tools/recon.py` su un HP5 reale.
Serve a non lavorare a indovinelli: ogni scelta dell'integrazione che dipende
dal dispositivo si appoggia a questa pagina.

I valori identificativi sono sostituiti da segnaposto. Se rifai la ricognizione
sul tuo dispositivo, riscrivi questa scheda **senza** serial completi, IP, MAC,
SSID, token o URL di snapshot.

## Esito

| Voce | Valore osservato | Conseguenza |
| --- | --- | --- |
| Modello (`deviceSubCategory`) | `HPD5` | è il codice interno dell'HP5 |
| Categoria (`deviceCategory`) | `BDoorBell` | compare nella scelta del dispositivo |
| Firmware (`version`) | `V5.3.6 build <build>` | soglia da cui il video è cifrato |
| Video cifrato (`encrypted`) | `true` | **serve il codice di verifica** |
| Porta RTSP dichiarata | `0` | nessun RTSP locale: si usa il relay cloud |
| `local_rtsp_port` (libreria) | `"554"` | valore fittizio, da ignorare |
| Risorse `Video` | una sola, `localIndex` `1` | la rotta dei relè è quella attesa |
| Relay cloud (VTM) | dichiarato, `vtm<regione>.ezvizlife.com:8554`, associato alla risorsa `Video` | diretta realizzabile, ma solo indicando il canale giusto |
| Canale video | `1` (il `localIndex` della risorsa `Video`) | ricavato in automatico dall'integrazione |
| Porte LAN | `localCmdPort` 9010, `localStreamPort` 9020 | protocollo locale presente ma non usato |
| Codice evento apertura | `10242` (*EZVIZ app unlock the lock*) | riconosciuto come apertura |
| Canali video | `1` | nessun multicanale |
| `alarmSoundMode` | `2` sul citofono, **`5`** sull'altro dispositivo | valore fuori dall'enum, vedi sotto |
| `lockNo` 2 apre | **il cancello pedonale** (verificato sul campo) | default del pulsante "Apri cancello" |
| `lockNo` 1 apre | presumibilmente il carrabile, **uscita non cablata** | default del pulsante "Apri cancellone", non verificabile |

## Due dispositivi, uno solo è quello giusto

L'account espone due voci che condividono il prefisso del serial:

- un serial **singolo** (`BK40***588`), la stazione;
- un serial **composto** (`BK40***151`, nome "Citofono"), che è quello con
  categoria `BDoorBell`, la risorsa `Video` e i relè.

L'integrazione filtra per categoria, quindi propone quello corretto. È anche il
serial che va passato a `--serial` nello script.

> Nota: il primo report collassava i due dispositivi, perché era indicizzato
> per serial mascherato e il prefisso coincide. Corretto: ora il report è una
> lista.

## Il valore che faceva cadere tutto

Uno dei due dispositivi riporta `alarmSoundMode: 5`. L'enum `SoundMode` di
`pyezvizapi` arriva a `4`, e la conversione in `status()` non è protetta:
`ValueError`, stato non componibile, dispositivo permanentemente non
disponibile in Home Assistant pur essendo sano.

Segnalato a monte come
[RenierM26/pyEzvizApi#497](https://github.com/RenierM26/pyEzvizApi/issues/497).
L'integrazione lo neutralizza da sé, quindi non è bloccante; il workaround
potrà sparire quando la libreria sarà corretta.

## Mappatura dei relè

Verificata sul campo premendo e guardando:

- **relè 2 → cancello pedonale.** Confermato: l'uscita si apre davvero.
- **relè 1 → presumibilmente il cancello carrabile.** Non verificabile su
  questo impianto, dove quell'uscita non è ancora cablata.

I default dell'integrazione (`cancello` = 2, `cancellone` = 1) coincidono
quindi con la convenzione della libreria e, per il pedonale, con la realtà.
Restano modificabili dalle opzioni: su un altro impianto possono essere
invertiti.

## Cosa manca

1. **Prova del relay video end-to-end.** Il cloud dichiara il server VTM e la
   sonda lo raggiunge indicando il canale corretto, ma non è ancora stato
   aperto e riprodotto un flusso reale in Home Assistant.

## Una trappola trovata qui

La prima sonda falliva con `Could not find VTM server for resource <id>`.
Non era il dispositivo: il server VTM è associato alla risorsa `Video`, mentre
la libreria, se non le si indica il canale, usa la prima risorsa del
dispositivo — qui `global`, che non ha alcun VTM. L'integrazione ricava il
canale dal `localIndex` della risorsa `Video`, quindi non ci cade; l'opzione
*Canale video* lasciata a `0` significa esattamente "ricavalo".

## Rifare la ricognizione

```bash
EZVIZ_USER=tua@email ./.venv/bin/python tools/recon.py --show-serials --out recon/hp5.json
```

Per approfondire un dispositivo e provare il relay video (non apre nulla):

```bash
EZVIZ_USER=tua@email ./.venv/bin/python tools/recon.py --serial <SERIAL-COMPOSTO> --out recon/hp5-video.json
```

Per la mappatura dei relè — **apre davvero**, chiede conferma digitando `APRI`:

```bash
EZVIZ_USER=tua@email ./.venv/bin/python tools/recon.py --serial <SERIAL-COMPOSTO> --unlock 1
```

Falla con qualcuno in vista del cancello, e annota per ciascun numero quale
uscita si muove.
