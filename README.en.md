# EZVIZ Intercom for Home Assistant (HP5 / HP7)

Custom integration for **EZVIZ HP5 / HP7** video intercoms: live video, the two
gate relays, and ring/unlock events. Installable through **HACS** as a custom
repository.

🇮🇹 Versione italiana: [README.md](README.md)

> [!WARNING]
> **Unofficial integration.** It uses the EZVIZ cloud API, which is neither
> documented nor supported: an EZVIZ-side change can break it at any time. Not
> affiliated with EZVIZ or Hikvision. Use at your own risk.

> [!IMPORTANT]
> **It cannot coexist with Home Assistant's own EZVIZ integration.** Core
> releases up to 2026.1 pin `pyezvizapi` **1.0.0.7**, which cannot open the
> relays and lacks everything the intercoms need; this integration requires
> **2.6.0 or newer**. The two fight over the same library and leave it in a
> mixed state that works for neither. See the troubleshooting guide.

> [!CAUTION]
> **The buttons open real gates.** Think about what happens if they are pressed
> by mistake before exposing them to voice assistants, shared dashboards or
> automations.

## Entities

| Entity | Platform | Notes |
| --- | --- | --- |
| `camera.<name>_live` | camera | live video (LAN RTSP or cloud relay) |
| `button.<name>_open_gate` | button | opens one relay |
| `button.<name>_open_main_gate` | button | opens the other relay |
| `event.<name>_doorbell` | event | doorbell ring |
| `event.<name>_unlock` | event | an unlock was recorded |
| `image.<name>_last_event_snapshot` | image | picture attached to the last event |
| `binary_sensor.<name>_motion` | binary_sensor | motion detection |
| diagnostic sensors | sensor | firmware, Wi-Fi, last event, local IP |

Plus the `ezviz_intercom.unlock` service, which opens a relay by number — the
escape hatch when the two buttons do not match the wiring.

## Supported models

| Model | State |
| --- | --- |
| HP5 (HPD5) | **verified on hardware** — pedestrian gate opened in the field, API and resources confirmed ([findings](docs/recon-hp5.md)); end-to-end video still unproven |
| HP7 / HP7 Pro | **beta** — same protocol, untested by the author |
| CP5 / CP7 / DP1 / DP2 | untested, may work |
| EZVIZ cameras (not intercoms) | unsupported — use the official EZVIZ integration |

## Requirements

- Home Assistant **2025.3** or newer.
- An EZVIZ account with **email and password** (social logins do not work).
- The device **verification code** (6 characters, printed next to the QR code),
  needed for encrypted video and LAN RTSP.
- `ffmpeg`, already present in Home Assistant OS / Container.

## Install

1. HACS → ⋮ → **Custom repositories**.
2. Add `https://github.com/stacktrap/home_assistant_ezviz_videodorbell`
   as an **Integration**.
3. Install **EZVIZ Intercom**, restart Home Assistant.
4. **Settings → Devices & services → Add integration → EZVIZ Intercom**.

## Relay numbering

EZVIZ identifies each output by a `lockNo`. By the convention of the underlying
library, **relay 2 is the door (pedestrian)** and **relay 1 the driveway gate**,
but wiring differs per installation. If a button opens the wrong output, swap
the two numbers in the integration options. The two buttons are strictly
independent: a failed unlock is reported, never retried on the other relay.

On the HP5 this was developed against, **relay 2 opens the pedestrian gate**,
confirmed in the field; relay 1 is most likely the driveway gate, not wired on
that installation.

## Live video

HP5/HP7 intercoms do not reliably expose RTSP or ONVIF, so the default source is
the **EZVIZ cloud relay**, remuxed to MPEG-TS and served on a local TCP port
that Home Assistant's stream provider opens through ffmpeg. If your firmware
does expose LAN RTSP, the integration prefers it. See [docs/video.md](docs/video.md).

## Known limitations

- **No two-way audio.**
- An EZVIZ account tolerates roughly **10 active devices**; running the official
  EZVIZ integration on the same account can drop the session.
- Firmware **V5.3.6+** encrypts video by default: without the verification code
  the live view will not start.
- Relay state cannot be read back, which is why the integration exposes buttons
  rather than locks.

## Credits

- [RenierM26/pyEzvizApi](https://github.com/RenierM26/pyEzvizApi)
- [Bobsilvio/ezviz_hp7](https://github.com/Bobsilvio/ezviz_hp7)

MIT licensed. See [LICENSE](LICENSE).
