"""Diagnostic sensors for the EZVIZ Intercom integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import EzvizIntercomConfigEntry
from .coordinator import EzvizIntercomCoordinator
from .entity import EzvizIntercomEntity


@dataclass(frozen=True, kw_only=True)
class EzvizSensorDescription(SensorEntityDescription):
    """Describe a sensor and how to read it out of the status mapping."""

    value_fn: Callable[[dict[str, Any]], Any]


def _wifi_signal(status: dict[str, Any]) -> Any:
    wifi = status.get("WIFI")
    return wifi.get("signal") if isinstance(wifi, dict) else None


def _wifi_ssid(status: dict[str, Any]) -> Any:
    wifi = status.get("WIFI")
    return wifi.get("ssid") if isinstance(wifi, dict) else None


SENSORS: tuple[EzvizSensorDescription, ...] = (
    EzvizSensorDescription(
        key="firmware_version",
        translation_key="firmware_version",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda status: status.get("version"),
    ),
    EzvizSensorDescription(
        key="wifi_signal",
        translation_key="wifi_signal",
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_wifi_signal,
    ),
    EzvizSensorDescription(
        key="wifi_ssid",
        translation_key="wifi_ssid",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=_wifi_ssid,
    ),
    EzvizSensorDescription(
        key="last_alarm_time",
        translation_key="last_alarm_time",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda status: status.get("last_alarm_time"),
    ),
    EzvizSensorDescription(
        key="last_alarm_type",
        translation_key="last_alarm_type",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda status: status.get("last_alarm_type_name"),
    ),
    EzvizSensorDescription(
        key="local_ip",
        translation_key="local_ip",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda status: status.get("local_ip"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EzvizIntercomConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the diagnostic sensors."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        EzvizIntercomSensor(coordinator, description) for description in SENSORS
    )


class EzvizIntercomSensor(EzvizIntercomEntity, SensorEntity):
    """One value read straight out of the cloud status payload."""

    entity_description: EzvizSensorDescription

    def __init__(
        self,
        coordinator: EzvizIntercomCoordinator,
        description: EzvizSensorDescription,
    ) -> None:
        """Bind the description to the entity."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Return the current value, or None when the cloud omitted it."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data.status)
