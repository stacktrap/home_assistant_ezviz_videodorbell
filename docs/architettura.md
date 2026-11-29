# Architettura

Mappa del codice, per chi deve metterci mano.

## Idea di fondo

Tutto il dialogo con EZVIZ è delegato a **`pyezvizapi`**, la libreria su cui si
basa anche l'integrazione EZVIZ ufficiale di Home Assistant. Questo componente
non reimplementa il protocollo: si occupa di ciclo di vita, entità, opzioni e
sicurezza. Se una cosa non funziona a livello di protocollo, il posto giusto per
risolverla è la libreria, non qui.

Tutte le chiamate della libreria sono **bloccanti**: passano sempre per
`hass.async_add_executor_job`. Niente I/O nel loop degli eventi.

## File per file

| File | Responsabilità |
| --- | --- |
| `__init__.py` | setup/unload dell'entry, `runtime_data`, persistenza del token, servizio `unlock` |
| `api.py` | unico punto di contatto con `pyezvizapi`; un client per entry, serializzato da un lock asyncio |
| `coordinator.py` | polling ogni 30 s, stato del dispositivo, deduplica e propagazione eventi |
| `push.py` | listener MQTT opzionale, in un thread, per gli eventi in tempo reale |
| `stream_relay.py` | listener TCP su localhost che serve il flusso cloud come MPEG-TS |
| `entity.py` | entità base: device info e disponibilità comuni |
| `button.py` | i due pulsanti dei relè, con numero configurabile |
| `camera.py` | scelta della sorgente (RTSP locale o relay cloud) e snapshot |
| `event.py` | entità evento campanello e apertura |
| `image.py` | foto dell'ultimo evento |
| `sensor.py`, `binary_sensor.py` | stato e diagnostica |
| `config_flow.py` | login, 2FA, scelta dispositivo, riautenticazione, opzioni |
| `diagnostics.py` | dump redatto |
| `const.py` | chiavi, default, regioni, elenco dei campi da oscurare |

## Flusso dei dati

```text
EZVIZ cloud
    │  (HTTPS, pyezvizapi, thread executor)
    ▼
api.EzvizIntercomApi ──► coordinator.EzvizIntercomCoordinator ──► entità
    ▲                             ▲
    │ (MQTT, thread)              │
push.EzvizPushListener ───────────┘

EZVIZ VTM relay ──► stream_relay (MPEG-TS su 127.0.0.1) ──► ffmpeg/go2rtc ──► camera
```

## Scelte progettuali e perché

**Pulsanti, non serrature.** Lo stato dei relè non è leggibile: il cloud non
dice se il cancello è aperto. Un'entità `lock` mostrerebbe uno stato inventato,
e un'automazione che si fida di quello stato è peggio di nessuna automazione. Un
`button` dichiara esattamente ciò che si sa: ho inviato un comando.

**Nessun fallback sull'altro relè.** L'integrazione di riferimento, se l'apertura
di un relè falliva, provava l'altro. Risultato: un comando "apri la porta" può
aprire il cancello carrabile. Qui ogni pulsante invia un solo `lockNo` e, se
fallisce, lo dice.

**Numeri dei relè come opzioni.** Il cablaggio varia tra impianti. Rendere i due
numeri configurabili evita di dover modificare il codice e rende inutile
indovinare il default "giusto".

**Eventi come `event`, non `binary_sensor`.** Uno squillo è un istante, non uno
stato: un binary sensor andrebbe spento a mano con un timer. La deduplica è
sull'`event_id` del cloud, e il primo giro di polling dopo un riavvio **non**
rilancia gli eventi vecchi.

**Relay solo su localhost.** `stream_relay` ascolta su `127.0.0.1`: esporlo in
rete pubblicherebbe il video di casa senza autenticazione.

**Un'entry per citofono.** Un solo `serial` per config entry: il `unique_id`
dell'entry è il serial, le entità sono prevedibili e due citofoni non si
interferiscono.

## Estendere

- **Nuovo sensore**: aggiungi una `EzvizSensorDescription` in `sensor.py` con la
  sua `value_fn` che legge dal dict di stato, più la traduzione in
  `strings.json` e `translations/it.json`.
- **Nuovo comando**: aggiungi il metodo in `api.py` (sempre dentro
  `_async_run`), poi l'entità.
- **Nuovo modello non riconosciuto**: aggiungi la categoria a
  `INTERCOM_CATEGORIES` in `const.py`, dopo averla verificata con
  `tools/recon.py`.

## Debito tecnico noto

- Nessun test automatico: servirebbe `pytest-homeassistant-custom-component` con
  risposte cloud finte (anonimizzate).
- Il relay cloud riapre la sessione a ogni spettatore; non c'è riconnessione
  automatica se il cloud chiude a metà: il provider di streaming riapre quando
  l'utente ricarica.
- `push.py` non ritenta la connessione MQTT se cade: resta la cronologia a 30 s.
