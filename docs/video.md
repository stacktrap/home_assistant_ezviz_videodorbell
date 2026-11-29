# Video in diretta

## Perché non basta l'RTSP

Le telecamere EZVIZ espongono un server RTSP in rete locale, e l'integrazione
EZVIZ ufficiale lo usa. I videocitofoni HP5/HP7 **in generale non lo fanno**: il
firmware non pubblica RTSP né ONVIF, e il dispositivo non si registra sul P2P
di Hik-Connect. L'unica via affidabile è il **relay cloud** che usa l'app EZVIZ.

Questa integrazione gestisce entrambi i casi.

## Le due sorgenti

### `cloud` — relay EZVIZ (predefinita in pratica)

1. `pyezvizapi` chiede al cloud le coordinate del relay video (VTM) e un token.
2. Apre una sessione TCP col protocollo proprietario e riceve il flusso.
3. Lo riassembla in **MPEG-TS** (con ffmpeg come remuxer).
4. L'integrazione serve quel flusso su `tcp://127.0.0.1:<porta>`, in ascolto
   **solo su localhost**.
5. Home Assistant apre quell'URL con il suo provider di streaming.

Un solo spettatore per volta: il cloud rilascia una sessione per token. Quando
chiudi la diretta la sessione si chiude e la successiva riapre da zero.

Nelle opzioni, **Modalità URL relay**:

- `raw` (default) → `tcp://127.0.0.1:<porta>`. È la forma che apre il motore
  **stream** di Home Assistant, che usa ffmpeg: capisce `tcp://` e non capisce
  affatto un prefisso `ffmpeg:`, davanti al quale fallisce con
  *Protocol not found*.
- `ffmpeg` → `ffmpeg:tcp://127.0.0.1:<porta>#video=copy#audio=copy`. Serve solo
  se la diretta passa per **go2rtc**, che al contrario rifiuta il `tcp://` nudo.

Se non sai quale usare, lascia il default: se il video non parte e nei log
compare `Protocol not found`, stai usando il prefisso con un motore che non lo
capisce; se compare un errore di go2rtc sulla sorgente, vale il contrario.

La **porta** è `0` per default, cioè scelta libera dal sistema: ogni citofono
apre il proprio relay, e una porta fissa va in conflitto appena ci sono due
dispositivi (`Address in use`). Mettila fissa solo se la dichiari a mano in
go2rtc.

### `rtsp` — RTSP locale, se il tuo firmware lo espone

L'integrazione lo usa **solo** se il cloud dichiara esplicitamente una porta
RTSP per il dispositivo (campo `reported_local_rtsp_port`) e se hai inserito il
**codice di verifica** nelle opzioni. L'URL costruito è:

```text
rtsp://admin:<codice-di-verifica>@<ip-locale>:<porta><percorso>
```

Il percorso predefinito è `/Streaming/Channels/102` (sotto-flusso). Per il flusso
principale usa `/Streaming/Channels/101`: più dettaglio, più banda.

> [!IMPORTANT]
> L'URL RTSP contiene le credenziali del dispositivo. L'integrazione non lo
> scrive nei log; non incollarlo in issue o forum.

### `auto` e `disabled`

- `auto`: prova l'RTSP locale, e se non è disponibile passa al relay cloud. È il
  default.
- `disabled`: non crea l'entità camera. Utile se ti interessano solo le aperture.

## Video cifrato

Dal firmware **V5.3.6** EZVIZ cifra il flusso per default. Senza il codice di
verifica nelle opzioni la diretta non parte (o parte e si blocca subito). Il
codice sono i 6 caratteri stampati accanto al QR code del dispositivo, gli stessi
che l'app chiede quando condividi il citofono.

In alternativa puoi disattivare la crittografia dall'app EZVIZ
(*Impostazioni dispositivo → Crittografia video*), ma lasciarla attiva e fornire
il codice è la scelta migliore.

## Ridurre la latenza: go2rtc esplicito

Il percorso predefinito (Home Assistant → go2rtc → ffmpeg → relay) funziona ma
aggiunge qualche secondo. Se vuoi una diretta più reattiva, o WebRTC nel
browser, dichiara la sorgente direttamente in go2rtc. Nel file
`configuration.yaml`:

```yaml
go2rtc:
  streams:
    citofono:
      - ffmpeg:tcp://127.0.0.1:8555#video=copy#audio=copy
```

Perché l'indirizzo sia raggiungibile, il relay deve girare sulla stessa macchina
di go2rtc (vero nelle installazioni Home Assistant OS/Container standard) e la
**porta nelle opzioni deve essere fissa** (non `0`).

## Snapshot

L'entità `image.<nome>_ultimo_scatto` mostra la foto che il cloud allega
all'ultimo evento: non consuma una sessione video ed è ideale nelle notifiche.
Le miniature della camera invece richiedono un fotogramma dal flusso vero, quindi
aprono una sessione: in una dashboard preferisci la *Picture entity* con
l'immagine, e tieni la diretta per quando serve.

## Quando la diretta non parte

Vedi [troubleshooting.md](troubleshooting.md#il-video-non-parte).
