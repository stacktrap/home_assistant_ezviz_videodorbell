"""Event entities for the EZVIZ Intercom integration.

A doorbell ring and a remote unlock are moments, not states, so they are
modelled as event entities rather than binary sensors that have to be turned
off again on a timer.
"""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import EzvizIntercomConfigEntry
from .const import EVENT_TYPE_RING, EVENT_TYPE_UNLOCK
from .coordinator import EzvizIntercomCoordinator
from .entity import EzvizIntercomEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EzvizIntercomConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the doorbell and unlock event entities."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        [
            EzvizIntercomEventEntity(coordinator, "doorbell", (EVENT_TYPE_RING,)),
            EzvizIntercomEventEntity(coordinator, "unlock", (EVENT_TYPE_UNLOCK,)),
        ]
    )


class EzvizIntercomEventEntity(EzvizIntercomEntity, EventEntity):
    """Report ring or unlock events as they are seen."""

    def __init__(
        self,
        coordinator: EzvizIntercomCoordinator,
        key: str,
        event_types: tuple[str, ...],
    ) -> None:
        """Bind the entity to the event types it reports."""
        super().__init__(coordinator, key)
        self._attr_event_types = list(event_types)
        self._handled: str | None = None

    @property
    def available(self) -> bool:
        """Stay available while the cloud answers, even if the device sleeps."""
        return self.coordinator.last_update_success

    @callback
    def _handle_coordinator_update(self) -> None:
        """Trigger the entity when a matching event arrives."""
        state = self.coordinator.data
        event = state.last_event if state else None
        if (
            event is not None
            and event.event_id != self._handled
            and event.event_type in self._attr_event_types
        ):
            self._handled = event.event_id
            self._trigger_event(
                event.event_type,
                {
                    "code": event.code,
                    "channel": event.channel,
                    "method": event.method,
                    "occurred_at": (
                        event.occurred_at.isoformat() if event.occurred_at else None
                    ),
                },
            )
        super()._handle_coordinator_update()
