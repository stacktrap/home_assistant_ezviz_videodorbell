"""Binary sensors for the EZVIZ Intercom integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import EzvizIntercomConfigEntry
from .coordinator import EzvizIntercomCoordinator, IntercomState
from .entity import EzvizIntercomEntity


@dataclass(frozen=True, kw_only=True)
class EzvizBinarySensorDescription(BinarySensorEntityDescription):
    """Describe a binary sensor and how to derive it."""

    value_fn: Callable[[IntercomState], bool | None]


BINARY_SENSORS: tuple[EzvizBinarySensorDescription, ...] = (
    EzvizBinarySensorDescription(
        key="motion",
        translation_key="motion",
        device_class=BinarySensorDeviceClass.MOTION,
        value_fn=lambda state: bool(state.status.get("Motion_Trigger")),
    ),
    EzvizBinarySensorDescription(
        key="encrypted",
        translation_key="encrypted",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda state: bool(state.status.get("encrypted")),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EzvizIntercomConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        EzvizIntercomBinarySensor(coordinator, description)
        for description in BINARY_SENSORS
    )


class EzvizIntercomBinarySensor(EzvizIntercomEntity, BinarySensorEntity):
    """A boolean derived from the polled state."""

    entity_description: EzvizBinarySensorDescription

    def __init__(
        self,
        coordinator: EzvizIntercomCoordinator,
        description: EzvizBinarySensorDescription,
    ) -> None:
        """Bind the description to the entity."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        """Return the current value."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)
