"""Gate relay buttons for the EZVIZ Intercom integration."""

from __future__ import annotations

from dataclasses import dataclass

from pyezvizapi.exceptions import (
    EzvizAuthTokenExpired,
    HTTPError,
    InvalidURL,
    PyEzvizError,
)

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import EzvizIntercomConfigEntry
from .const import (
    CONF_LOCK_NO_GATE,
    CONF_LOCK_NO_MAIN_GATE,
    DEFAULT_LOCK_NO_GATE,
    DEFAULT_LOCK_NO_MAIN_GATE,
)
from .coordinator import EzvizIntercomCoordinator
from .entity import EzvizIntercomEntity


@dataclass(frozen=True, kw_only=True)
class EzvizUnlockDescription(ButtonEntityDescription):
    """Describe one relay button and where its relay number comes from."""

    option_key: str
    default_lock_no: int


UNLOCK_BUTTONS: tuple[EzvizUnlockDescription, ...] = (
    EzvizUnlockDescription(
        key="unlock_gate",
        translation_key="unlock_gate",
        option_key=CONF_LOCK_NO_GATE,
        default_lock_no=DEFAULT_LOCK_NO_GATE,
    ),
    EzvizUnlockDescription(
        key="unlock_main_gate",
        translation_key="unlock_main_gate",
        option_key=CONF_LOCK_NO_MAIN_GATE,
        default_lock_no=DEFAULT_LOCK_NO_MAIN_GATE,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EzvizIntercomConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the two relay buttons."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        EzvizUnlockButton(coordinator, description, entry)
        for description in UNLOCK_BUTTONS
    )


class EzvizUnlockButton(EzvizIntercomEntity, ButtonEntity):
    """Open one relay of the intercom."""

    entity_description: EzvizUnlockDescription

    def __init__(
        self,
        coordinator: EzvizIntercomCoordinator,
        description: EzvizUnlockDescription,
        entry: EzvizIntercomConfigEntry,
    ) -> None:
        """Remember which relay this button drives."""
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self._entry = entry

    @property
    def lock_no(self) -> int:
        """Return the configured relay number."""
        value = self._entry.options.get(
            self.entity_description.option_key,
            self.entity_description.default_lock_no,
        )
        try:
            return int(value)
        except (TypeError, ValueError):
            return self.entity_description.default_lock_no

    @property
    def extra_state_attributes(self) -> dict[str, int]:
        """Expose the relay number, so a wrong mapping is easy to spot."""
        return {"lock_no": self.lock_no}

    async def async_press(self) -> None:
        """Open this relay, and only this relay."""
        api = self._entry.runtime_data.api
        device = self.coordinator.data.device if self.coordinator.data else {}
        try:
            await api.async_unlock(self._serial, self.lock_no, device)
        except (
            PyEzvizError,
            HTTPError,
            InvalidURL,
            EzvizAuthTokenExpired,
        ) as err:
            raise HomeAssistantError(
                f"The EZVIZ cloud refused to open relay {self.lock_no}: {err}"
            ) from err
