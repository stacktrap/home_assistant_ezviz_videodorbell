# Contribuire

Grazie dell'interesse. Questo progetto è piccolo e l'hardware di test è poco:
i contributi più utili sono i **report da modelli diversi** (HP7, CP7, DP…).

## Prima di aprire una issue

1. Attiva il log di debug e allega le righe pertinenti:

   ```yaml
   logger:
     default: warning
     logs:
       custom_components.ezviz_intercom: debug
       pyezvizapi: debug
   ```

2. Allega la **diagnostica** dell'integrazione (Impostazioni → Dispositivi e
   servizi → EZVIZ Intercom → ⋮ → Scarica diagnostica). È già redatta.
3. **Non** incollare serial completo, email, password, codice di verifica,
   token o URL RTSP: vedi [SECURITY.md](SECURITY.md).

## Ambiente di sviluppo

```bash
python3 -m venv .venv
.venv/bin/pip install pyezvizapi homeassistant ruff
```

Controlli che la CI esegue e che puoi riprodurre in locale:

```bash
.venv/bin/ruff check custom_components tools
```

```bash
.venv/bin/ruff format --check custom_components tools
```

Validazione del manifest e della struttura: `hassfest` e `HACS validation`
girano su ogni push tramite GitHub Actions.

## Convenzioni

- Codice, docstring e commenti **in inglese** (convenzione Home Assistant);
  documentazione utente in italiano, con il README tradotto anche in inglese.
- Tutte le chiamate a `pyezvizapi` sono bloccanti: devono passare per
  `hass.async_add_executor_job`, mai girare nel loop.
- Nessun dato personale nel repository: niente serial, email, IP o token,
  nemmeno nelle fixture o negli screenshot.
- Aggiungi una voce in [CHANGELOG.md](CHANGELOG.md) nella sezione
  *Non rilasciato*.

## Pull request

Una PR per argomento, con una descrizione di cosa hai verificato e su quale
modello/firmware. Se tocca l'apertura dei relè, scrivi **esplicitamente** su
quale hardware l'hai provata.
