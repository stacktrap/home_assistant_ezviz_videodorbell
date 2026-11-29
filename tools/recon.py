#!/usr/bin/env python3
"""Ricognizione del videocitofono EZVIZ, senza toccare Home Assistant.

Serve a scoprire cosa riporta davvero il tuo dispositivo (HP5, HP7, ...):
categoria cloud, risorse, porta RTSP locale, disponibilità del relay video e,
su richiesta esplicita, quale relè corrisponde a quale apertura.

Le credenziali non vengono mai scritte su disco: si passano via variabili
d'ambiente o si digitano al prompt. L'output viene oscurato (serial, IP, MAC,
SSID, token) prima di essere stampato o salvato, così può finire in una issue.

Uso:
    python3 -m venv .venv && .venv/bin/pip install pyezvizapi
    EZVIZ_USER=tua@email EZVIZ_PASS='...' .venv/bin/python tools/recon.py

    # prova di apertura: APRE DAVVERO un cancello, una sola volta
    ... tools/recon.py --serial AA0000000 --unlock 1
"""

from __future__ import annotations

import argparse
from getpass import getpass
import json
import os
import re
import sys
from typing import Any

REGIONS = {
    "eu": "apiieu.ezvizlife.com",
    "us": "apiius.ezvizlife.com",
    "sa": "apiisa.ezvizlife.com",
    "as": "apiias.ezvizlife.com",
    "cn": "apiicn.ezvizlife.com",
    "ru": "apirus.ezvizru.com",
}

SENSITIVE_KEYS = {
    "deviceSerial",
    "serial",
    "mac",
    "macAddress",
    "mac_address",
    "local_ip",
    "localIp",
    "wan_ip",
    "netIp",
    "ssid",
    "sessionId",
    "rfSessionId",
    "encryptPwd",
    "encrypted_pwd_hash",
    "encryptkey",
    "validateCode",
    "bindCode",
    "streamToken",
    "userId",
    "username",
    "password",
    "picUrl",
    "last_alarm_pic",
    "featureCode",
    "feature_code",
}

IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")


def redact(value: Any) -> Any:
    """Return a copy of ``value`` with identifying fields replaced."""
    if isinstance(value, dict):
        return {
            key: ("<redatto>" if key in SENSITIVE_KEYS else redact(item))
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, str):
        return IP_RE.sub("<ip>", value)
    return value


def sanitise(device: dict, known_sound_modes: set) -> dict:
    """Neutralise values that make pyezvizapi raise while composing the status.

    Real HP5 units report ``alarmSoundMode: 5``, which the library's SoundMode
    enum does not know, so ``status()`` raises ValueError on a perfectly
    healthy device. The raw value is kept in the report.
    """
    status = device.get("STATUS")
    if not isinstance(status, dict):
        return device
    raw = status.get("alarmSoundMode")
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = raw
    if value in known_sound_modes:
        return device
    patched = dict(device)
    patched_status = dict(status)
    patched_status["alarmSoundMode"] = -1
    patched["STATUS"] = patched_status
    return patched


def main() -> int:
    """Run the reconnaissance."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--region", default=os.environ.get("EZVIZ_REGION", "eu"))
    parser.add_argument("--serial", help="limita l'analisi a un solo dispositivo")
    parser.add_argument(
        "--unlock",
        type=int,
        metavar="LOCK_NO",
        help="APRE DAVVERO il relè indicato (1 o 2) e stampa l'esito",
    )
    parser.add_argument(
        "--out", help="file in cui salvare il dump oscurato (JSON)", default=None
    )
    parser.add_argument(
        "--show-serials",
        action="store_true",
        help="stampa a schermo i serial in chiaro, per sapere cosa passare a "
        "--serial (non finiscono nel file e non vanno incollati altrove)",
    )
    args = parser.parse_args()

    try:
        from pyezvizapi.client import EzvizClient
        from pyezvizapi.constants import SoundMode
        from pyezvizapi.devices.camera import EzvizCamera
        from pyezvizapi.exceptions import EzvizAuthVerificationCode, PyEzvizError
    except ImportError:
        print("pyezvizapi non è installato: pip install pyezvizapi", file=sys.stderr)
        return 2

    account = os.environ.get("EZVIZ_USER") or input("Email account EZVIZ: ").strip()
    password = os.environ.get("EZVIZ_PASS") or getpass("Password: ")
    url = REGIONS.get(args.region, REGIONS["eu"])

    client = EzvizClient(account=account, password=password, url=url)
    try:
        client.login()
    except EzvizAuthVerificationCode:
        code = input("Codice di verifica ricevuto via SMS/email: ").strip()
        client.login(sms_code=code)
    except PyEzvizError as err:
        print(f"Login rifiutato: {err}", file=sys.stderr)
        return 1

    report: dict[str, Any] = {"devices": []}
    serials_in_chiaro: list[tuple[str, str]] = []

    try:
        devices = client.get_device_infos()
        for serial, device in devices.items():
            if args.serial and serial != args.serial:
                continue
            info = device.get("deviceInfos", {}) if isinstance(device, dict) else {}
            entry: dict[str, Any] = {
                "serial_masked": f"{serial[:4]}***{serial[-3:]}",
                "name": info.get("name"),
                "deviceCategory": info.get("deviceCategory"),
                "deviceSubCategory": info.get("deviceSubCategory"),
                "version": info.get("version"),
                "supportExt": redact(info.get("supportExt")),
                "resourceInfos": redact(device.get("resourceInfos")),
                "connection": redact(device.get("CONNECTION")),
                "feature_info": redact(device.get("FEATURE_INFO")),
            }
            raw_status = device.get("STATUS")
            entry["alarm_sound_mode_raw"] = (
                raw_status.get("alarmSoundMode")
                if isinstance(raw_status, dict)
                else None
            )
            known = {member.value for member in SoundMode}
            try:
                camera = EzvizCamera(client, serial, sanitise(device, known))
                status = dict(camera.status())
                entry["status"] = redact(status)
                entry["reported_local_rtsp_port"] = status.get(
                    "reported_local_rtsp_port"
                )
                entry["encrypted"] = status.get("encrypted")
            except (PyEzvizError, ValueError, KeyError, TypeError) as err:
                # One unreadable device must not abort the whole reconnaissance.
                entry["status_error"] = f"{type(err).__name__}: {err}"
                print(
                    f"  ! stato non leggibile per {entry['serial_masked']}: {err}",
                    file=sys.stderr,
                )

            if args.serial:
                # Il canale deve essere il localIndex della risorsa Video: con
                # channel=None la libreria prende la prima risorsa del
                # dispositivo, che su questi citofoni è "global" e non ha un
                # server VTM associato.
                channel = 1
                for res in device.get("resourceInfos") or []:
                    if (
                        isinstance(res, dict)
                        and res.get("resourceIdentifier") == "Video"
                        and str(res.get("localIndex", "")).isdigit()
                    ):
                        channel = int(res["localIndex"])
                        break
                entry["video_channel"] = channel
                try:
                    from pyezvizapi.streaming.cloud.bootstrap import (
                        get_cloud_stream_info,
                    )

                    stream = get_cloud_stream_info(
                        client, serial, channel=channel, refresh_vtm=True
                    )
                    url = stream.get("stream_url") if isinstance(stream, dict) else None
                    entry["cloud_stream"] = {
                        "available": bool(url),
                        # L'URL contiene il token di streaming: mai nel report.
                        "url_scheme": url.split("://", 1)[0] if url else None,
                        "keys": sorted(stream) if isinstance(stream, dict) else None,
                    }
                except (PyEzvizError, ValueError, KeyError, TypeError) as err:
                    entry["cloud_stream"] = {
                        "available": False,
                        "error": f"{type(err).__name__}: {err}",
                    }

            # Una lista, non un dizionario per serial mascherato: due
            # dispositivi dello stesso impianto condividono il prefisso e si
            # sovrascriverebbero a vicenda.
            report["devices"].append(entry)
            serials_in_chiaro.append((serial, info.get("name") or "senza nome"))

        if args.unlock is not None:
            if not args.serial:
                print("--unlock richiede anche --serial", file=sys.stderr)
                return 2
            answer = input(
                f"Sto per APRIRE il relè {args.unlock}. Scrivi APRI per confermare: "
            )
            if answer.strip() != "APRI":
                print("Annullato.")
            else:
                camera = EzvizCamera(client, args.serial)
                try:
                    ok = (
                        camera.gate_unlock()
                        if args.unlock == 1
                        else camera.door_unlock()
                    )
                    print(f"Relè {args.unlock}: esito {ok}")
                    report["unlock"] = {"lock_no": args.unlock, "result": bool(ok)}
                except PyEzvizError as err:
                    print(f"Relè {args.unlock}: errore {err}")
                    report["unlock"] = {"lock_no": args.unlock, "error": str(err)}
    finally:
        client.close_session()

    intercoms = [
        dev for dev in report["devices"] if dev.get("deviceCategory") == "BDoorBell"
    ]
    if intercoms:
        print(
            "\nDispositivi riconosciuti come videocitofono (quelli che "
            "l'integrazione mostrer\u00e0):",
            file=sys.stderr,
        )
        for dev in intercoms:
            print(
                f"  {dev['serial_masked']}  {dev.get('name')}  "
                f"[{dev.get('deviceSubCategory')}]",
                file=sys.stderr,
            )

    if args.show_serials and serials_in_chiaro:
        print("\nSerial in chiaro (solo a schermo, non nel file):", file=sys.stderr)
        for serial, name in serials_in_chiaro:
            print(f"  {serial}  {name}", file=sys.stderr)
        print(
            "Servono per --serial. Non incollarli in issue, forum o chat.\n",
            file=sys.stderr,
        )

    text = json.dumps(report, indent=2, ensure_ascii=False, default=str)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text)
        print(f"Dump oscurato salvato in {args.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
