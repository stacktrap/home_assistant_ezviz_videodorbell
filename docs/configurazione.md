# Configurazione

## Prima configurazione

**Impostazioni → Dispositivi e servizi → Aggiungi integrazione → EZVIZ
Intercom**.

1. **Account**: email, password e regione del tuo account EZVIZ (`eu` per
   l'Italia).
2. **Codice di verifica** (solo se l'account ha la verifica in due passaggi):
   EZVIZ invia un codice via SMS o email, inseriscilo. Il codice è a uso
   singolo; se scade, annulla e ricomincia.
3. **Dispositivo**: scegli il videocitofono. Vengono elencati solo i dispositivi
   che il cloud classifica come citofono; le telecamere EZVIZ non compaiono —
   per quelle esiste l'integrazione ufficiale.

Al termine trovi un dispositivo con camera, due pulsanti, le entità evento e i
sensori diagnostici.

## Opzioni

**Impostazioni → Dispositivi e servizi → EZVIZ Intercom → Configura.**

| Opzione | Default | A cosa serve |
| --- | --- | --- |
| Numero relè "Apri cancello" | `2` | il `lockNo` che il pulsante cancello invia |
| Numero relè "Apri cancellone" | `1` | il `lockNo` che il pulsante cancellone invia |
| Sorgente video | `auto` | `auto`, `cloud`, `rtsp`, `disabled` — vedi [video.md](video.md) |
| Codice di verifica | vuoto | i 6 caratteri sull'etichetta del dispositivo |
| Modalità URL relay | `ffmpeg` | come l'URL del relay viene dato al provider di streaming |
| Porta relay locale | `8555` | porta su `127.0.0.1`; `0` = porta libera scelta dal sistema |
| Canale video | `1` | lascialo a 1, salvo dispositivi multicanale |
| Eventi in tempo reale | attivo | push MQTT + cronologia eventi dal cloud |
| Percorso RTSP | `/Streaming/Channels/102` | aggiunto dopo la porta nell'URL RTSP |

Salvando le opzioni l'integrazione si ricarica.

## Capire quale relè è quale

EZVIZ numera le uscite. La convenzione della libreria è:

- **`lockNo` 2** → *door*, tipicamente la porta o il cancelletto pedonale;
- **`lockNo` 1** → *gate*, tipicamente il cancello carrabile.

Non è garantito: dipende da come è cablato il tuo impianto. Procedura:

1. Premi `button.<nome>_apri_cancello` e guarda **cosa si apre davvero**.
2. Se si apre l'uscita sbagliata, apri **Configura** e **scambia i due numeri**.
3. Se nessuna delle due combinazioni funziona, prova altri numeri con il
   servizio `ezviz_intercom.unlock` (campo *Numero relè*, da 1 a 8) e poi metti
   nelle opzioni quelli che hanno funzionato.

> [!CAUTION]
> Fai queste prove con qualcuno in vista del cancello, o quando sei sicuro che
> aprirlo non crei problemi. I pulsanti non chiedono conferma.

Ogni pulsante espone l'attributo `lock_no`: utile per verificare a colpo
d'occhio quale numero sta inviando.

## Apertura di un relè arbitrario

```yaml
action: ezviz_intercom.unlock
data:
  device_id: <id del dispositivo citofono>
  lock_no: 3
```

È la via d'uscita per impianti con più di due uscite o cablaggi inusuali.

## Riautenticazione

Se EZVIZ invalida la sessione (cambio password, troppi accessi, sessione
scaduta), Home Assistant mostra **Riconfigura**: reinserisci la password. Se
l'account chiede anche il codice di verifica, rimuovi e riaggiungi
l'integrazione, perché il flusso di riautenticazione non gestisce il codice.
