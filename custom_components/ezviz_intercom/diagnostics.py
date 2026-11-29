"""Diagnostics support for the EZVIZ Intercom integration.

The cloud payload is full of identifying data (serial, MAC, IPs, Wi-Fi SSID,
session tokens, snapshot URLs). Diagnostics are meant to be pasted into public
issues, so everything in TO_REDACT is removed before the dump is handed over.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import EzvizIntercomConfigEntry
from .const import TO_REDACT


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: EzvizIntercomConfigEntry
) -> dict[str, Any]:
    """Return a redacted dump of what the integration knows."""
    coordinator = entry.runtime_data.coordinator
    state = coordinator.data
    last_event = state.last_event if state else None

    return {
        "entry": {
            "options": dict(entry.options) | {"verification_code": "**REDACTED**"},
            "version": entry.version,
        },
        "status": async_redact_data(dict(state.status) if state else {}, TO_REDACT),
        "device": async_redact_data(dict(state.device) if state else {}, TO_REDACT),
        "last_event": (
            {
                "event_type": last_event.event_type,
                "code": last_event.code,
                "channel": last_event.channel,
                "method": last_event.method,
            }
            if last_event
            else None
        ),
        "update_success": coordinator.last_update_success,
    }
