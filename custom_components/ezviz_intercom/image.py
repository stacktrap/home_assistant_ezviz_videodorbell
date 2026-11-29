"""Last event snapshot for the EZVIZ Intercom integration."""

from __future__ import annotations

import logging

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import EzvizIntercomConfigEntry
from .coordinator import EzvizIntercomCoordinator
from .entity import EzvizIntercomEntity

_LOGGER = logging.getLogger(__name__)

PLACEHOLDER_HOSTS = ("ezvizlife.com", "ys7.com", "ezvizru.com")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EzvizIntercomConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the last-event snapshot image."""
    async_add_entities([EzvizIntercomImage(hass, entry.runtime_data.coordinator)])


class EzvizIntercomImage(EzvizIntercomEntity, ImageEntity):
    """The picture the cloud attached to the most recent event."""

    def __init__(
        self, hass: HomeAssistant, coordinator: EzvizIntercomCoordinator
    ) -> None:
        """Initialise the image entity with the current snapshot, if any."""
        EzvizIntercomEntity.__init__(self, coordinator, "last_event_snapshot")
        ImageEntity.__init__(self, hass)
        self._attr_image_url = self._snapshot_url()
        if self._attr_image_url:
            self._attr_image_last_updated = dt_util.utcnow()

    def _snapshot_url(self) -> str | None:
        """Return the snapshot URL reported by the cloud, if it looks usable."""
        state = self.coordinator.data
        url = state.status.get("last_alarm_pic") if state else None
        if not isinstance(url, str) or not url.startswith("http"):
            return None
        return url

    @callback
    def _handle_coordinator_update(self) -> None:
        """Follow the snapshot URL as new events come in."""
        url = self._snapshot_url()
        if url != self._attr_image_url:
            self._attr_image_url = url
            self._cached_image = None
            self._attr_image_last_updated = dt_util.utcnow()
        super()._handle_coordinator_update()
