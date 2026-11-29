"""Base entity for the EZVIZ Intercom integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import EzvizIntercomCoordinator


class EzvizIntercomEntity(CoordinatorEntity[EzvizIntercomCoordinator]):
    """Common device info and availability for all intercom entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EzvizIntercomCoordinator, key: str) -> None:
        """Bind the entity to the intercom of its coordinator."""
        super().__init__(coordinator)
        self._serial = coordinator.serial
        self._attr_unique_id = f"{coordinator.serial}_{key}"
        self._attr_translation_key = key

    @property
    def device_info(self) -> DeviceInfo:
        """Return the one device every entity of this entry belongs to."""
        status = self.coordinator.data.status if self.coordinator.data else {}
        return DeviceInfo(
            identifiers={(DOMAIN, self._serial)},
            manufacturer=MANUFACTURER,
            name=status.get("name") or "EZVIZ Intercom",
            model=status.get("device_sub_category") or status.get("device_category"),
            sw_version=status.get("version"),
            serial_number=self._serial,
        )

    @property
    def available(self) -> bool:
        """Return whether the cloud answered and reports the device online."""
        if not super().available or self.coordinator.data is None:
            return False
        return self.coordinator.data.online
