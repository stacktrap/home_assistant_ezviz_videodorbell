# EZVIZ Intercom per Home Assistant (HP5 / HP7)

Integrazione personalizzata per i videocitofoni **EZVIZ HP5 / HP7**: video in
diretta, apertura del **cancello** e del **cancellone**, eventi di squillo e
apertura. Installabile tramite **HACS** come repository personalizzato.

🇬🇧 English version: [README.en.md](README.en.md)

> [!WARNING]
> **Integrazione non ufficiale.** Usa le API cloud di EZVIZ, che non sono
> documentate né supportate: un aggiornamento lato EZVIZ può interromperne il
> funzionamento in qualsiasi momento. Nessuna affiliazione con EZVIZ o
> Hikvision. Usala a tuo rischio.

> [!IMPORTANT]
> **Non convive con l'integrazione EZVIZ ufficiale.** Home Assistant, fino alla
> 2026.1, installa `pyezvizapi` **1.0.0.7** per la propria integrazione EZVIZ.
> Quella versione non sa aprire i relè e non ha nulla del necessario per i
> citofoni: questa integrazione richiede la **2.6.0 o successiva**. Le due si
> contendono la stessa libreria e il risultato è un'installazione mista che non
> funziona per nessuna delle due. Dettagli e riparazione:
> [troubleshooting](docs/troubleshooting.md#invalid-handler-specified-quando-aggiungi-lintegrazione).

> [!CAUTION]
> **I pulsanti aprono cancelli reali.** Prima di esporli ad assistenti vocali,
> dashboard condivise o automazioni, considera cosa accade se vengono premuti
> per errore. Vedi [Sicurezza](#sicurezza).

## Cosa fa

| Entità | Tipo | Note |
| --- | --- | --- |
| `camera.<nome>_diretta` | camera | video in diretta (RTSP locale o relay cloud) |
| `button.<nome>_apri_cancello` | button | apre un relè del citofono |
| `button.<nome>_apri_cancellone` | button | apre l'altro relè |
| `event.<nome>_campanello` | event | squillo del campanello |
| `event.<nome>_apertura` | event | apertura registrata (app, tag, codice…) |
| `image.<nome>_ultimo_scatto` | image | foto allegata all'ultimo evento |
| `binary_sensor.<nome>_movimento` | binary_sensor | rilevazione movimento |
| sensori diagnostici | sensor | firmware, Wi-Fi, ultimo evento, IP locale |

Più il servizio `ezviz_intercom.unlock`, per aprire un relè indicandone il
numero: la via d'uscita quando i due pulsanti non corrispondono al cablaggio.

## Modelli supportati

| Modello | Stato |
| --- | --- |
| HP5 (HPD5) | **verificato su hardware** — apertura del pedonale provata sul campo, API e risorse confermate ([scheda](docs/recon-hp5.md)); manca la prova del video end-to-end |
| HP7 / HP7 Pro | **beta** — stesso protocollo, non testato dall'autore |
| CP5 / CP7 / DP1 / DP2 | non testati, potrebbero funzionare |
| Telecamere EZVIZ (non citofoni) | non supportate — usa l'integrazione EZVIZ ufficiale |

L'integrazione mostra solo i dispositivi che il cloud classifica come
videocitofono (`BDoorBell`, `DBScreen`). Un HP5 appare sull'account come **due**
voci con lo stesso prefisso di serial: quella giusta è il serial *composto*
(`AAAA0000-BBBB1111`), l'unica con categoria `BDoorBell`.

## Requisiti

- Home Assistant **2025.3** o successivo.
- Un account EZVIZ con **email e password** (gli accessi social non funzionano).
- Il **codice di verifica** del dispositivo (6 caratteri, stampato
  sull'etichetta accanto al QR code): serve per il video cifrato e per l'RTSP
  locale.
- `ffmpeg`, già presente in Home Assistant OS / Container.

## Installazione (HACS)

1. HACS → menu ⋮ → **Repository personalizzati**.
2. Incolla `https://github.com/stacktrap/home_assistant_ezviz_videodorbell`, tipo **Integration**.
3. Cerca **EZVIZ Intercom** e installa.
4. Riavvia Home Assistant, poi **Impostazioni → Dispositivi e servizi →
   Aggiungi integrazione → EZVIZ Intercom**.

Dettagli e installazione manuale: [docs/installazione.md](docs/installazione.md).

## Configurazione

Email, password e regione; se l'account ha la verifica in due passaggi, viene
chiesto il codice ricevuto. Poi si sceglie il citofono tra quelli dell'account.

Tutto il resto si regola in **Configura**: numeri dei relè, sorgente video,
codice di verifica, porta del relay locale. Vedi
[docs/configurazione.md](docs/configurazione.md).

### I relè

EZVIZ identifica le due uscite con un numero (`lockNo`). Per convenzione della
libreria usata, **relè 2 = porta/pedonale** e **relè 1 = cancello carrabile**,
ma il cablaggio varia da impianto a impianto. Se un pulsante apre l'uscita
sbagliata, **scambia i due numeri nelle opzioni**: non serve toccare il codice.
I due pulsanti sono rigorosamente indipendenti — se un'apertura fallisce
l'integrazione segnala l'errore e non prova l'altro relè.

Sull'HP5 su cui è stata sviluppata, il **relè 2 apre il cancello pedonale**,
verificato sul campo; il relè 1 è con ogni probabilità il carrabile, su
quell'impianto non ancora cablato.

## Video in diretta

I citofoni HP5/HP7 non espongono RTSP né ONVIF in modo affidabile, quindi la
sorgente predefinita è il **relay cloud EZVIZ**, riassemblato in MPEG-TS e
servito su una porta TCP locale che il provider di streaming di Home Assistant
apre con ffmpeg. Se il tuo firmware espone un RTSP locale, l'integrazione lo
preferisce. Tutti i dettagli: [docs/video.md](docs/video.md).

## Sicurezza

- Le entità `button` **aprono fisicamente** un cancello: tienile fuori dalle
  dashboard condivise e dalle integrazioni vocali, o proteggile con una
  conferma.
- Non incollare mai in una issue pubblica il **serial completo**, l'email, il
  codice di verifica o un dump di diagnostica non redatto. La diagnostica
  dell'integrazione è già oscurata: usa quella. Vedi [SECURITY.md](SECURITY.md).
- Consigliato un **account EZVIZ secondario** con il citofono condiviso, invece
  dell'account principale: EZVIZ limita le sessioni attive e l'integrazione
  ufficiale compete per la stessa sessione.

## Limiti noti

- **Audio bidirezionale non supportato**: non si può parlare dal citofono.
- Un account EZVIZ tollera circa **10 dispositivi attivi**; usare contemporaneamente
  l'integrazione EZVIZ ufficiale sullo stesso account può far cadere la sessione.
- Dal firmware **V5.3.6** il video è cifrato per default e **in quello stato la
  diretta non è possibile**: la decifratura della libreria funziona solo su
  catture di durata finita. Si disattiva con l'azione
  `ezviz_intercom.set_video_encryption` o dall'app EZVIZ.
- Lo stato dei relè **non è leggibile**: per questo l'integrazione espone
  pulsanti e non serrature. Un `lock` che mente è peggio di un pulsante.
- Gli eventi passano dal cloud: un'interruzione di rete li perde.

## Crediti

- [RenierM26/pyEzvizApi](https://github.com/RenierM26/pyEzvizApi) — la libreria
  che fa il lavoro vero (login, relè, relay video).
- [Bobsilvio/ezviz_hp7](https://github.com/Bobsilvio/ezviz_hp7) — reverse
  engineering di riferimento sulla famiglia HP7.
- Licenze dei progetti di terze parti: [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

## Licenza

[MIT](LICENSE).
