# Ricognizione del dispositivo (modello da compilare)

Questo file raccoglie cosa riporta davvero l'hardware, per non lavorare a
indovinelli. **Non è ancora stato compilato**: va riempito eseguendo
`tools/recon.py` sul proprio citofono e riscrivendo qui i risultati **senza
dati identificativi**.

> [!IMPORTANT]
> Non incollare l'output grezzo. Il serial va troncato (`AA0000***`), IP, MAC,
> SSID, token e URL degli snapshot vanno sostituiti da segnaposto. Lo script
> oscura già la maggior parte dei campi, ma il controllo finale è umano.

## Come eseguirla

```bash
python3 -m venv .venv && .venv/bin/pip install pyezvizapi
```

```bash
EZVIZ_USER=tua@email .venv/bin/python tools/recon.py --show-serials --out recon/hp5.json
```

La cartella `recon/` è in `.gitignore`: l'output resta sul tuo computer. I
serial in chiaro che `--show-serials` stampa servono solo a sapere cosa passare
al passo successivo: non finiscono nel file e non vanno incollati altrove.

Per approfondire un singolo dispositivo (aggiunge la prova del relay video):

```bash
EZVIZ_USER=tua@email .venv/bin/python tools/recon.py --serial <SERIAL> --out recon/hp5.json
```

Per capire quale relè apre cosa — **apre davvero un cancello**, chiede conferma
digitando `APRI`:

```bash
EZVIZ_USER=tua@email .venv/bin/python tools/recon.py --serial <SERIAL> --unlock 1
```

## Scheda da compilare

| Voce | Valore osservato |
| --- | --- |
| Modello (`deviceSubCategory`) | _da compilare_ |
| Categoria (`deviceCategory`) | _da compilare — attesa `BDoorBell`_ |
| Firmware (`version`) | _da compilare_ |
| Video cifrato (`encrypted`) | _da compilare_ |
| Porta RTSP dichiarata (`reported_local_rtsp_port`) | _da compilare — attesa: nessuna_ |
| Risorse `Video` in `resourceInfos` (quante, `localIndex`) | _da compilare_ |
| Relay cloud (VTM) raggiungibile | _da compilare_ |
| `lockNo` 1 apre | _da compilare_ |
| `lockNo` 2 apre | _da compilare_ |
| Altri `lockNo` che rispondono | _da compilare_ |
| Codice evento allo squillo | _da compilare — atteso 2701_ |
| Codice evento all'apertura | _da compilare — atteso 10242_ |

## Conclusioni da trarne

1. Se non c'è porta RTSP dichiarata → la sorgente video resta il relay cloud, e
   l'opzione `rtsp` non serve su questo modello.
2. I `lockNo` osservati diventano i **default** da impostare nelle opzioni
   (`lock_no_gate`, `lock_no_main_gate`).
3. Se i codici evento differiscono da 2701/10242, va aperta una issue sulla
   libreria `pyezvizapi`: la mappatura degli eventi è lì.
4. Se `deviceCategory` non è tra quelle previste, va aggiunta a
   `INTERCOM_CATEGORIES` in `const.py`.
