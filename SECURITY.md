# Sicurezza

## Cosa non deve finire in una issue pubblica

Il cloud EZVIZ identifica il dispositivo e l'account con dati che permettono
abusi. Non pubblicare mai:

- il **serial completo** del citofono (nelle issue usa `AA0000***`);
- l'**email** o la **password** dell'account EZVIZ;
- il **codice di verifica** a 6 caratteri del dispositivo;
- **token di sessione** (`sessionId`, `rfSessionId`), `bindCode`, `streamToken`;
- URL **RTSP** completi: contengono le credenziali;
- URL degli **snapshot** cloud: sono immagini di casa tua, raggiungibili da chi
  ha il link;
- indirizzi IP, MAC, SSID della rete.

La diagnostica dell'integrazione rimuove già tutto questo. Usa quella invece di
incollare log grezzi. Se non sei sicuro, oscura e chiedi.

## Segnalare una vulnerabilità

Non aprire una issue pubblica. Usa la funzione **Security → Report a
vulnerability** di GitHub su questo repository, descrivendo:

- cosa è esposto e come si riproduce;
- versione dell'integrazione, di Home Assistant e modello del citofono.

Rispondo appena possibile; essendo un progetto hobbistico non ci sono tempi di
risposta garantiti.

## Note sul modello di sicurezza

- Le credenziali EZVIZ sono conservate **solo** nel config entry di Home
  Assistant, insieme al token di sessione. Non vengono mai scritte in file del
  repository né in chiaro nei log.
- Il relay video locale ascolta su **127.0.0.1**: non è raggiungibile dalla
  rete. Non cambiare questo comportamento esponendolo su `0.0.0.0`.
- I pulsanti di apertura non richiedono conferma: è Home Assistant a decidere
  chi può premerli. Considera utenti non amministratori, ospiti e assistenti
  vocali prima di esporli.
- Se un dato privato ti è finito in un commit, non basta un commit correttivo:
  va riscritta la storia (`git filter-repo`) e, se si tratta della password
  EZVIZ, va cambiata.
