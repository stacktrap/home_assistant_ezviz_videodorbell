# Licenze di terze parti

Questa integrazione non include codice di terzi nel repository, ma dipende da e
si è basata sul lavoro dei progetti seguenti.

## pyezvizapi (dipendenza a runtime)

- Progetto: <https://github.com/RenierM26/pyEzvizApi>
- Licenza: Apache License 2.0
- Uso: dichiarata in `manifest.json` e installata da Home Assistant. Fornisce
  login, sessione, apertura relè (`remote_unlock`), relay video cloud (VTM),
  push MQTT e normalizzazione degli eventi intercom.

## Bobsilvio/ezviz_hp7 (riferimento)

- Progetto: <https://github.com/Bobsilvio/ezviz_hp7>
- Licenza: MIT
- Uso: letto come riferimento per capire come la famiglia HP7 espone i relè e
  il video. Nessun file copiato.

## Home Assistant

- Progetto: <https://github.com/home-assistant/core>
- Licenza: Apache License 2.0
- Uso: le API di integrazione; i pattern del componente seguono quelli
  dell'integrazione EZVIZ ufficiale (autore @RenierM26).

Se ritieni che un file di questo repository derivi da codice altrui senza
attribuzione, apri una issue: viene corretto.
