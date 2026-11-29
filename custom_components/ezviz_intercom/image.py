"""Last event snapshot for the EZVIZ Intercom integration."""

from __future__ import annotations

import logging

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import EzvizIntercomConfigEntry
from .const import CONF_VERIFICATION_CODE
from .coordinator import EzvizIntercomCoordinator
from .entity import EzvizIntercomEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EzvizIntercomConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the last-event snapshot image."""
    async_add_entities([EzvizIntercomImage(hass, entry)])


class EzvizIntercomImage(EzvizIntercomEntity, ImageEntity):
    """The picture the cloud attached to the most recent event.

    The snapshot is fetched through the EZVIZ session rather than by handing
    Home Assistant the URL: that URL is not publicly fetchable, and on recent
    firmware the image is encrypted with the device verification code.
    """

    def __init__(self, hass: HomeAssistant, entry: EzvizIntercomConfigEntry) -> None:
        """Initialise the image entity."""
        coordinator: EzvizIntercomCoordinator = entry.runtime_data.coordinator
        EzvizIntercomEntity.__init__(self, coordinator, "last_event_snapshot")
        ImageEntity.__init__(self, hass)
        self._entry = entry
        self._source_url: str | None = self._snapshot_url()
        self._cached_bytes: bytes | None = None
        if self._source_url:
            self._attr_image_last_updated = dt_util.utcnow()

    def _snapshot_url(self) -> str | None:
        """Return the snapshot URL the cloud reported, if it looks usable."""
        state = self.coordinator.data
        url = state.status.get("last_alarm_pic") if state else None
        if not isinstance(url, str) or not url.startswith("http"):
            return None
        return url

    @callback
    def _handle_coordinator_update(self) -> None:
        """Follow the snapshot as new events come in."""
        url = self._snapshot_url()
        if url != self._source_url:
            self._source_url = url
            self._cached_bytes = None
            self._attr_image_last_updated = dt_util.utcnow()
        super()._handle_coordinator_update()

    async def async_image(self) -> bytes | None:
        """Return the snapshot bytes, downloading them once per event."""
        if self._cached_bytes is not None:
            return self._cached_bytes
        if not self._source_url:
            return None

        code = self._entry.options.get(CONF_VERIFICATION_CODE)
        self._cached_bytes = (
            await self._entry.runtime_data.api.async_download_alarm_image(
                self._serial, self._source_url, str(code) if code else None
            )
        )
        return self._cached_bytes
