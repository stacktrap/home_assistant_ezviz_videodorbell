"""Data update coordinator for the EZVIZ Intercom integration."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import logging
from typing import TYPE_CHECKING, Any

from pyezvizapi.exceptions import (
    EzvizAuthTokenExpired,
    EzvizAuthVerificationCode,
    HTTPError,
    InvalidURL,
    PyEzvizError,
)

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import EzvizIntercomApi, mask_serial
from .const import (
    CONF_ENABLE_PUSH,
    DOMAIN,
    EVENT_DOORBELL,
    EVENT_TYPE_RING,
    EVENT_UNLOCK,
    SCAN_INTERVAL,
)

if TYPE_CHECKING:
    from pyezvizapi.devices.intercom_events import IntercomEvent

_LOGGER = logging.getLogger(__name__)


@dataclass
class IntercomState:
    """Everything the entities of one intercom render from."""

    device: dict[str, Any] = field(default_factory=dict)
    status: dict[str, Any] = field(default_factory=dict)
    last_event: IntercomEvent | None = None

    @property
    def name(self) -> str | None:
        """Return the device name as set in the EZVIZ app."""
        value = self.status.get("name")
        return value if isinstance(value, str) and value else None

    @property
    def online(self) -> bool:
        """Return whether the cloud reports the intercom as reachable."""
        return self.status.get("status") == 1


class EzvizIntercomCoordinator(DataUpdateCoordinator[IntercomState]):
    """Poll the EZVIZ cloud for one intercom and fan out its events."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        api: EzvizIntercomApi,
        serial: str,
    ) -> None:
        """Initialise the coordinator for a single serial."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {mask_serial(serial)}",
            update_interval=SCAN_INTERVAL,
        )
        self.api = api
        self.serial = serial
        self._seen_events: set[str] = set()
        self._primed = False

    async def _async_update_data(self) -> IntercomState:
        """Fetch status and recent events from the cloud."""
        try:
            device, status = await self.api.async_get_state(self.serial)
        except (EzvizAuthTokenExpired, EzvizAuthVerificationCode) as err:
            raise ConfigEntryAuthFailed(
                "The EZVIZ cloud rejected the stored session"
            ) from err
        except (PyEzvizError, HTTPError, InvalidURL) as err:
            raise UpdateFailed(f"Error talking to the EZVIZ cloud: {err}") from err

        state = IntercomState(device=device, status=status)
        if self.data is not None:
            state.last_event = self.data.last_event

        if self.config_entry is not None and self.config_entry.options.get(
            CONF_ENABLE_PUSH, True
        ):
            # Event history is a convenience; a failure here must not take the
            # whole device offline, so it is intentionally non-fatal.
            for event in await self.api.async_get_events(self.serial):
                if self.process_event(event):
                    state.last_event = event

        return state

    def process_event(self, event: IntercomEvent) -> bool:
        """Fire the matching bus event once per cloud event id.

        Returns True when the event was new. The first poll only primes the
        de-duplication set, so restarting Home Assistant cannot replay an old
        doorbell ring as if it just happened.
        """
        if event.serial != self.serial or event.event_id in self._seen_events:
            return False

        self._seen_events.add(event.event_id)
        if len(self._seen_events) > 200:
            # Bounded memory; ids are only needed for recent history.
            self._seen_events = set(list(self._seen_events)[-100:])

        if not self._primed:
            return False

        bus_event = (
            EVENT_DOORBELL if event.event_type == EVENT_TYPE_RING else EVENT_UNLOCK
        )
        self.hass.bus.async_fire(
            bus_event,
            {
                "entry_id": self.config_entry.entry_id if self.config_entry else None,
                "event_type": event.event_type,
                "code": event.code,
                "channel": event.channel,
                "method": event.method,
                "occurred_at": _isoformat(event.occurred_at),
            },
        )
        return True

    def prime(self) -> None:
        """Mark the de-duplication set as warm after the first refresh."""
        self._primed = True

    @callback
    def handle_push_event(self, event: IntercomEvent) -> None:
        """Handle an event pushed over MQTT, ahead of the next poll."""
        if not self.process_event(event):
            return
        if self.data is None:
            return
        self.data.last_event = event
        self.async_set_updated_data(self.data)


def _isoformat(value: datetime | None) -> str | None:
    """Return an ISO timestamp, or None when the vendor time was unusable."""
    return value.isoformat() if value is not None else None
