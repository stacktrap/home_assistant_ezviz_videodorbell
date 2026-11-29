# Changelog

Il formato segue [Keep a Changelog](https://keepachangelog.com/it/1.1.0/) e il
versionamento segue [SemVer](https://semver.org/lang/it/).

## [Non rilasciato]

### Aggiunto
- Primo scheletro dell'integrazione `ezviz_intercom`: config flow con login,
  verifica in due passaggi e scelta del citofono.
- Due pulsanti indipendenti per cancello e cancellone, con numero di relè
  configurabile dalle opzioni e nessun fallback sull'altro relè.
- Servizio `ezviz_intercom.unlock` per aprire un relè arbitrario.
- Entità camera con due sorgenti: RTSP locale quando il dispositivo lo riporta,
  altrimenti relay cloud EZVIZ servito su una porta TCP locale.
- Entità `event` per campanello e apertura, con push MQTT opzionale e
  cronologia cloud di riserva.
- Sensori diagnostici, snapshot dell'ultimo evento, diagnostica redatta.
- Script `tools/recon.py` per la ricognizione anonimizzata del dispositivo.
- Icone del brand in `custom_components/ezviz_intercom/brand/`, richieste da
  HACS finché il dominio non è nel repository `home-assistant/brands`.
- Documentazione: README (it/en), guide di installazione, configurazione,
  video, automazioni, troubleshooting, architettura e note sulle API.

### Aggiunto
- Azione `ezviz_intercom.set_video_encryption` per attivare o disattivare la
  crittografia video del dispositivo da Home Assistant.

### Corretto
- Lo snapshot dell'ultimo evento viene scaricato dalla sessione EZVIZ e
  decifrato con il codice di verifica, invece di passare a Home Assistant un
  URL che non è raggiungibile pubblicamente: niente più errori ricorrenti
  `Image from https://apiieu.ezvizlife.com/... ERROR`.
- Nessuna entità camera viene creata quando la crittografia video è attiva:
  mostrerebbe soltanto un player rotto. Ricompare da sé quando la crittografia
  viene disattivata, perché l'azione dedicata ricarica la voce.
- Con la crittografia video attiva la diretta non viene nemmeno tentata: la
  decifratura di `pyezvizapi` è una cattura di durata finita e rifiuta un
  flusso continuo. Invece di un riquadro nero, ora i log dicono cosa fare.
- Il video non partiva su un'installazione reale per tre motivi, tutti risolti:
  l'URL del relay usava per default il prefisso `ffmpeg:`, che il motore
  `stream` di Home Assistant rifiuta con *Protocol not found* (ora il default è
  l'URL `tcp://` diretto); la porta fissa 8555 andava in conflitto fra due
  dispositivi (ora `0`, cioè porta libera, con ripiego automatico se quella
  scelta è occupata); e veniva proposto anche il dispositivo privo di risorsa
  `Video`, la cui camera non può funzionare (ora viene escluso dalla scelta e
  non crea alcuna entità camera).
- Riconosciuta e segnalata esplicitamente la libreria `pyezvizapi` troppo
  vecchia o in stato misto, invece di fallire con un ImportError oscuro che in
  interfaccia appare come "Invalid handler specified". Causa tipica: Home
  Assistant fino alla 2026.1 installa la 1.0.0.7 per la propria integrazione
  EZVIZ, incompatibile con i videocitofoni.
- Il listener push viene importato solo quando serve: un problema in quel
  modulo non impedisce più il caricamento dell'integrazione.
- Lo stato non va più in errore sui dispositivi che riportano un
  `alarmSoundMode` sconosciuto alla libreria (osservato su HP5, che riporta
  `5`): il valore viene neutralizzato e, in caso di altri campi illeggibili,
  si ripiega su uno stato ridotto invece di rendere il dispositivo
  non disponibile. Segnalato a monte come RenierM26/pyEzvizApi#497.

### Verificato su hardware
- Ricognizione su un HP5 reale (HPD5, firmware V5.3.6): categoria `BDoorBell`,
  una sola risorsa `Video` con `localIndex` 1, nessun RTSP locale, video
  cifrato, relay cloud dichiarato, codice evento apertura `10242`. Dettagli in
  [docs/recon-hp5.md](docs/recon-hp5.md).
- Mappatura dei relè provata sul campo: il relè 2 apre il cancello pedonale.
  I default restano quelli della convenzione della libreria, ora confermati.

### Da fare prima della 0.1.0
- Prova end-to-end del flusso video attraverso il relay cloud.
- Verifica del relè 1 quando l'uscita carrabile sarà cablata.
- Prima installazione in un'istanza Home Assistant reale.
