"""Optional real-time push listener (EZVIZ MQTT channel).

Polling the cloud every 30 seconds is fine for status, but a doorbell ring is
only useful immediately. The EZVIZ app receives those over MQTT, and
pyezvizapi exposes the same transport. The listener is best effort: if it
cannot connect, the integration keeps working on polling alone.
"""

from __future__ import annotations

import logging
import threading
from typing import Any

from pyezvizapi.devices.intercom_events import normalize_intercom_event
from pyezvizapi.exceptions import PyEzvizError
from pyezvizapi.push.mqtt import MQTTClient

from homeassistant.core import HomeAssistant

from .coordinator import EzvizIntercomCoordinator

_LOGGER = logging.getLogger(__name__)


class EzvizPushListener:
    """Run the MQTT client in its own thread and feed the coordinator."""

    def __init__(
        self,
        hass: HomeAssistant,
        coordinator: EzvizIntercomCoordinator,
        token: dict[str, Any],
    ) -> None:
        """Store what the MQTT client needs; nothing connects yet."""
        self._hass = hass
        self._coordinator = coordinator
        self._token = token
        self._client: MQTTClient | None = None
        self._thread: threading.Thread | None = None
        self._stopped = threading.Event()

    def start(self) -> None:
        """Start the listener thread."""
        self._thread = threading.Thread(
            target=self._run, name="ezviz_intercom_push", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        """Ask the listener to shut down and wait briefly for it."""
        self._stopped.set()
        client = self._client
        if client is not None:
            try:
                client.stop()
            except (PyEzvizError, OSError) as err:  # pragma: no cover
                _LOGGER.debug("Stopping the EZVIZ push listener failed: %s", err)
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=5)

    # ------------------------------------------------------------------
    def _run(self) -> None:
        """Connect and keep receiving until asked to stop."""
        import requests

        session = requests.Session()
        try:
            self._client = MQTTClient(
                self._token,
                session,
                on_message_callback=self._on_message,
            )
            self._client.connect()
        except (PyEzvizError, OSError) as err:
            _LOGGER.info(
                "Real-time push unavailable, falling back to polling only: %s", err
            )
        finally:
            session.close()

    def _on_message(self, message: dict[str, Any]) -> None:
        """Convert a push message into an intercom event, in the push thread."""
        if self._stopped.is_set():
            return
        try:
            event = normalize_intercom_event(message)
        except (PyEzvizError, ValueError, TypeError) as err:  # pragma: no cover
            _LOGGER.debug("Unusable push message discarded: %s", err)
            return
        if event is None or event.serial != self._coordinator.serial:
            return
        # Hop from the MQTT thread back onto the event loop.
        self._hass.loop.call_soon_threadsafe(self._coordinator.handle_push_event, event)
