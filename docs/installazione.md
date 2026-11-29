# Installazione

## Requisiti

- Home Assistant **2025.3** o successivo (l'integrazione usa API di quella
  versione; su versioni precedenti non si carica).
- `ffmpeg`, già incluso in Home Assistant OS, Supervised e Container.
- Un account EZVIZ con email e password. Gli accessi tramite Google, Facebook,
  Apple o TikTok **non** funzionano: l'API cloud non li accetta.

## Via HACS (consigliato)

1. Apri **HACS** → menu ⋮ in alto a destra → **Repository personalizzati**.
2. In *Repository* incolla:
   `https://github.com/stacktrap/home_assistant_ezviz_videodorbell`
3. In *Tipo* scegli **Integration**, poi **Aggiungi**.
4. Cerca **EZVIZ Intercom** nella lista HACS, apri la scheda e premi
   **Scarica**.
5. **Riavvia Home Assistant.** Senza riavvio l'integrazione non compare.
6. Prosegui con [configurazione.md](configurazione.md).

## Installazione manuale

Se non usi HACS:

1. Scarica l'ultima release (o clona il repository).
2. Copia la cartella `custom_components/ezviz_intercom` dentro la cartella
   `config/custom_components/` della tua istanza. Il risultato deve essere
   `config/custom_components/ezviz_intercom/manifest.json`.
3. Riavvia Home Assistant.

Alla prima configurazione Home Assistant installa da sé la dipendenza Python
`pyezvizapi`: serve connessione a internet e il primo avvio può richiedere un
minuto in più.

## Aggiornamenti

Con HACS: la scheda dell'integrazione segnala la nuova versione, premi
**Aggiorna** e riavvia. Manualmente: sostituisci la cartella
`custom_components/ezviz_intercom` e riavvia.

## Rimozione

**Impostazioni → Dispositivi e servizi → EZVIZ Intercom → ⋮ → Elimina**, poi
rimuovi l'integrazione da HACS. Credenziali e token sono salvati nel config
entry: eliminandolo spariscono.

## Un account EZVIZ secondario (consigliato)

EZVIZ limita le sessioni attive per account e l'app sul telefono, l'integrazione
EZVIZ ufficiale e questa integrazione competono per la stessa sessione. Per
convivere senza disconnessioni:

1. Crea un secondo account EZVIZ (un'altra email).
2. Dall'app, con l'account principale, **condividi** il videocitofono con il
   secondo account, concedendo i permessi di visione e apertura.
3. Configura l'integrazione con il secondo account.

> [!NOTE]
> Alcuni permessi, incluso lo sblocco, possono non essere concessi ai dispositivi
> condivisi a seconda del firmware. Se le aperture non funzionano con l'account
> secondario, riprova con quello principale: è la prima cosa da verificare.
