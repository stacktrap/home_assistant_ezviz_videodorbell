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

allora l'installazione di `pyezvizapi` è **mista**: `constants.py` viene dalla
serie 1.x (dove quel nome non esiste) mentre altri moduli sono della 2.x.

### Perché succede

Home Assistant, **fino alla 2026.1 compresa**, installa `pyezvizapi` 1.0.0.7
per la propria integrazione EZVIZ. Quella versione è anteriore a tutto ciò che
serve a un videocitofono: non ha `remote_unlock`, né il pacchetto `devices`, né
lo streaming cloud. Questa integrazione richiede la 2.6.0 o successiva.

Se entrambe sono presenti, ognuna fa installare la propria versione sopra
l'altra e la libreria resta in uno stato misto che non funziona per nessuna
delle due. In quello stato **anche l'integrazione EZVIZ ufficiale si rompe**.

### Come uscirne

1. **Rimuovi l'integrazione EZVIZ ufficiale** se la usi: finché resta
   configurata, Home Assistant reinstallerà la 1.0.0.7 a ogni avvio e il
   problema tornerà. Questa integrazione non dipende da quella.
2. **Reinstalla la libreria pulita.** Con Home Assistant in Docker:

   ```bash
   docker exec homeassistant pip install --force-reinstall --no-deps "pyezvizapi>=2.6.0"
   ```

   Su Home Assistant OS serve l'add-on *Advanced SSH & Web Terminal* con la
   modalità protetta disattivata, e il comando diventa
   `docker exec homeassistant pip install ...`.
3. **Riavvia Home Assistant** e riaggiungi l'integrazione.
4. Se nella configurazione esiste una cartella `deps`, cancella al suo interno
   `pyezvizapi` e `pyezvizapi-*.dist-info` prima di riavviare: Home Assistant
   li riscarica puliti.

Dalla versione 0.1.0 l'integrazione se ne accorge da sé e, invece di un
ImportError oscuro, scrive quale libreria ha trovato e quale serve.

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

1. **Crittografia video attiva**: è la causa più comune. Con la crittografia
   accesa la diretta non è realizzabile, perché la decifratura della libreria
   funziona solo su catture di durata finita. Disattivala con l'azione
   `ezviz_intercom.set_video_encryption` (`enable: false`) o dall'app EZVIZ.
   Nei log trovi *Live video is not possible while video encryption is
   enabled*.
2. **Modalità URL relay**: se usi go2rtc (default nelle versioni recenti) deve
   essere `ffmpeg`. Con `raw`, go2rtc rifiuta l'URL `tcp://`.
3. **Porta occupata**: nei log compare un errore nell'avvio del relay locale.
   Cambia la porta nelle opzioni, o mettila a `0` per lasciar scegliere al
   sistema (incompatibile con una configurazione go2rtc manuale, che richiede
   una porta fissa).
4. **Sorgente `rtsp` forzata** su un dispositivo che non espone RTSP: rimetti
   `auto` o `cloud`.
5. **`Protocol not found` nei log**: l'opzione *Modalità URL relay* è su
   `ffmpeg` ma la tua Home Assistant usa il proprio motore `stream`, che non
   conosce quel prefisso. Rimettila su `raw`.
6. **`Address in use` sulla porta del relay**: due dispositivi stanno usando la
   stessa porta fissa. Metti la porta a `0`, così ognuno ne prende una libera.
7. **`Could not find VTM resource for serial ...`**: quella voce non è il
   videocitofono. Su un HP5 l'account ne espone due: solo quella con il serial
   *composto* ha il video e i relè. Elimina l'altra.
8. **Un altro spettatore**: il relay serve una sessione per volta. Chiudi l'app
   EZVIZ sul telefono e riprova.
6. **"Could not find VTM server for resource ..."**: il canale video indicato
   non corrisponde alla risorsa `Video` del dispositivo. Con l'opzione *Canale
   video* a `0` l'integrazione lo ricava da sé: rimettila a `0` se l'avevi
   forzata.
9. **Timeout del cloud**: se nei log c'è un errore sul relay VTM, riprova più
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
