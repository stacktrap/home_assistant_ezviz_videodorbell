# Risoluzione dei problemi

## Attivare i log

In `configuration.yaml`:

```yaml
logger:
  default: warning
  logs:
    custom_components.ezviz_intercom: debug
    pyezvizapi: debug
```

Riavvia, riproduci il problema, poi **Impostazioni → Sistema → Log → Carica log
completo**. I serial vengono scritti troncati (`AA0000***`) e password, token e
URL RTSP non vengono mai registrati.

Scarica anche la diagnostica: **Impostazioni → Dispositivi e servizi → EZVIZ
Intercom → ⋮ → Scarica diagnostica**. È già redatta.

## L'integrazione non compare dopo l'installazione

Non hai riavviato Home Assistant, o la cartella è nel posto sbagliato: deve
esistere `config/custom_components/ezviz_intercom/manifest.json`. Controlla anche
la versione di Home Assistant: serve **2025.3** o successiva.

## "Email o password errate"

- L'account usa un **accesso social** (Google, Facebook, Apple, TikTok): l'API
  cloud non lo accetta. Crea un account EZVIZ con email e password e condividi
  il citofono.
- **Regione sbagliata**: per l'Italia è `eu`.
- Password cambiata di recente: aggiorna anche l'integrazione (riautenticazione).

## "Nessun videocitofono trovato su questo account"

L'integrazione mostra solo i dispositivi che il cloud classifica come citofono
(`BDoorBell` o `DBScreen`). Se il tuo citofono non compare:

1. Verifica che sia visibile nell'app EZVIZ con **questo** account (se è
   condiviso, accetta la condivisione).
2. Esegui la ricognizione e guarda il `deviceCategory` riportato:

   ```bash
   EZVIZ_USER=tua@email .venv/bin/python tools/recon.py
   ```

3. Se la categoria è diversa da quelle previste, aprila in una issue (categoria e
   modello, **non** il serial completo): va aggiunta alla lista.

## Le entità sono "non disponibili"

- Il cloud riporta il dispositivo offline: controllalo nell'app.
- Il cloud risponde con errori 504 o scollega la sessione: capita quando troppi
  client usano lo stesso account. Vedi
  [l'account secondario](installazione.md#un-account-ezviz-secondario-consigliato).
- Nei log compare un errore di autenticazione: usa **Riconfigura** per
  reinserire la password.

## Il pulsante apre l'uscita sbagliata

È il caso più comune: i numeri dei relè variano da impianto a impianto. Apri
**Configura** e scambia i due numeri. Procedura completa in
[configurazione.md](configurazione.md#capire-quale-rel%C3%A8-%C3%A8-quale).

## L'apertura dà errore

Il messaggio riporta la risposta del cloud. Cause tipiche:

- **Relè inesistente**: quel `lockNo` non è cablato. Prova l'altro numero.
- **Permessi insufficienti**: con un account a cui il citofono è *condiviso*,
  alcuni firmware non concedono lo sblocco. Prova con l'account proprietario.
- **Sessione scaduta**: riautentica.
- **Dispositivo offline**: nessun comando arriva.

## "Invalid handler specified" quando aggiungi l'integrazione

Home Assistant non è riuscita a **caricare** il componente, quindi non trova il
flusso di configurazione. Due cause, in ordine di frequenza.

**Manca il riavvio.** HACS copia i file, ma le integrazioni si caricano solo
all'avvio. Riavvia Home Assistant e riprova.

**L'import della libreria fallisce.** Cerca `ezviz_intercom` nei log completi.
Se vedi qualcosa come:

```text
Error occurred loading flow for integration ezviz_intercom:
cannot import name 'PROFILE' from 'pyezvizapi.constants'
```

allora l'installazione di `pyezvizapi` nel tuo Home Assistant è **mista**:
`constants.py` proviene dalla serie 1.x (dove quel nome non esiste) mentre
altri moduli sono della 2.x. Non è un problema di questa integrazione: in quello
stato **anche l'integrazione EZVIZ ufficiale** smette di funzionare, perché ogni
import della libreria passa dagli stessi moduli.

Succede quando una 2.x viene installata sopra una 1.x senza rimuovere la
precedente. Le vie d'uscita, dalla più semplice:

1. **Aggiorna Home Assistant.** Le versioni recenti installano `pyezvizapi`
   2.6.0 e ricostruiscono l'ambiente, sanando la situazione. È anche la
   versione su cui questa integrazione è sviluppata.
2. **Reinstalla la libreria** nell'ambiente di Home Assistant, con accesso a una
   shell nel container di core:

   ```bash
   pip install --force-reinstall --no-deps "pyezvizapi>=2.6.0"
   ```

   poi riavvia Home Assistant.
3. Se hai una cartella `deps` nella configurazione, cancella al suo interno
   `pyezvizapi` e `pyezvizapi-*.dist-info` e riavvia: Home Assistant li
   riscarica puliti.

## "5 is not a valid SoundMode" o stato parziale

Alcuni dispositivi (osservato su HP5) riportano un valore che la libreria
`pyezvizapi` non conosce per il campo `alarmSoundMode`, e la composizione dello
stato va in errore. L'integrazione lo neutralizza da sé: sostituisce il valore
sconosciuto con quello "ignoto" della libreria e, se qualcosa va comunque
storto, ripiega su uno stato ridotto ricavato direttamente dalla risposta del
cloud, segnalandolo nei log con un avviso.

Conseguenze pratiche: i pulsanti e il video continuano a funzionare, perché non
dipendono dallo stato; alcuni sensori diagnostici possono restare vuoti. Se
vedi l'avviso nei log, allega la diagnostica a una issue: il valore grezzo va
segnalato a monte, alla libreria.

Il caso dell'HP5 è segnalato come
[RenierM26/pyEzvizApi#497](https://github.com/RenierM26/pyEzvizApi/issues/497).

## Il video non parte

Nell'ordine:

1. **Codice di verifica**: dal firmware V5.3.6 il flusso è cifrato. Senza codice
   nelle opzioni la diretta non parte. Sono i 6 caratteri accanto al QR code.
2. **Modalità URL relay**: se usi go2rtc (default nelle versioni recenti) deve
   essere `ffmpeg`. Con `raw`, go2rtc rifiuta l'URL `tcp://`.
3. **Porta occupata**: nei log compare un errore nell'avvio del relay locale.
   Cambia la porta nelle opzioni, o mettila a `0` per lasciar scegliere al
   sistema (incompatibile con una configurazione go2rtc manuale, che richiede
   una porta fissa).
4. **Sorgente `rtsp` forzata** su un dispositivo che non espone RTSP: rimetti
   `auto` o `cloud`.
5. **Un altro spettatore**: il relay serve una sessione per volta. Chiudi l'app
   EZVIZ sul telefono e riprova.
6. **"Could not find VTM server for resource ..."**: il canale video indicato
   non corrisponde alla risorsa `Video` del dispositivo. Con l'opzione *Canale
   video* a `0` l'integrazione lo ricava da sé: rimettila a `0` se l'avevi
   forzata.
7. **Timeout del cloud**: se nei log c'è un errore sul relay VTM, riprova più
   tardi. È un servizio EZVIZ e a volte è semplicemente lento.

## Il campanello non genera eventi

- Verifica che **Eventi in tempo reale** sia attivo nelle opzioni.
- Il push MQTT è best effort: se non si connette, l'integrazione resta sulla
  cronologia cloud, con un ritardo fino a 30 secondi.
- Gli eventi vengono riconosciuti solo se il cloud li classifica come squillo
  (codice `2701`) o apertura (`10242`). Modelli diversi possono usare codici
  diversi: allega i log in debug in una issue.
- Dopo un riavvio di Home Assistant il primo giro di polling **non** rilancia gli
  eventi già passati: è voluto, per non far scattare automazioni sul passato.

## Vorrei parlare dal citofono

Non è supportato: l'audio bidirezionale su questi modelli non è stato
decodificato da nessuno finora. Usa il citofono o l'app EZVIZ.
