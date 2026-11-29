# Automazioni di esempio

Sostituisci `citofono` con il nome reale delle tue entità.

## Notifica con foto quando suonano

```yaml
alias: Citofono - notifica con foto
triggers:
  - trigger: state
    entity_id: event.citofono_campanello
actions:
  - action: notify.mobile_app_telefono
    data:
      title: Hanno suonato al citofono
      message: "{{ now().strftime('%H:%M') }}"
      data:
        image: /api/image_proxy/image.citofono_ultimo_scatto
        actions:
          - action: APRI_CANCELLO
            title: Apri il cancello
mode: single
```

L'entità `event` cambia stato a ogni squillo, quindi un semplice trigger di
stato è sufficiente: non serve confrontare `from`/`to`.

## Rispondere all'azione della notifica

```yaml
alias: Citofono - apertura da notifica
triggers:
  - trigger: event
    event_type: mobile_app_notification_action
    event_data:
      action: APRI_CANCELLO
actions:
  - action: button.press
    target:
      entity_id: button.citofono_apri_cancello
mode: single
```

## Apertura condizionata (solo se qualcuno è in casa e di giorno)

```yaml
alias: Citofono - apertura condizionata
triggers:
  - trigger: state
    entity_id: event.citofono_campanello
conditions:
  - condition: state
    entity_id: person.giovanni
    state: home
  - condition: sun
    after: sunrise
    before: sunset
actions:
  - action: button.press
    target:
      entity_id: button.citofono_apri_cancello
mode: single
```

> [!CAUTION]
> Un'automazione che apre un cancello da sola è comoda e rischiosa. Qualsiasi
> squillo la fa scattare: non sai chi c'è. Valuta un `input_boolean` come
> interruttore di consenso, da attivare solo quando stai aspettando qualcuno.

```yaml
conditions:
  - condition: state
    entity_id: input_boolean.attendo_ospite
    state: "on"
```

## Registrare chi ha aperto

```yaml
alias: Citofono - log aperture
triggers:
  - trigger: state
    entity_id: event.citofono_apertura
actions:
  - action: logbook.log
    data:
      name: Citofono
      message: >-
        Apertura registrata
        ({{ state_attr('event.citofono_apertura', 'method') or 'metodo ignoto' }})
mode: queued
```

L'attributo `method` è valorizzato solo quando il cloud lo dichiara (per esempio
`rfid` per un tag): spesso resta vuoto.

## Usare il bus eventi

Oltre alle entità `event`, l'integrazione lancia due eventi sul bus:
`ezviz_intercom_doorbell` e `ezviz_intercom_unlock`, con `entry_id`,
`event_type`, `code`, `channel`, `method`, `occurred_at`.

```yaml
triggers:
  - trigger: event
    event_type: ezviz_intercom_doorbell
```

Comodo quando hai più citofoni e vuoi distinguerli per `entry_id`.

## Aprire un relè diverso dai due pulsanti

```yaml
actions:
  - action: ezviz_intercom.unlock
    data:
      device_id: <id del dispositivo>
      lock_no: 3
```
