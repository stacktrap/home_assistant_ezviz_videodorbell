"""The EZVIZ Intercom integration for Home Assistant.

Supports the EZVIZ HP5/HP7 family of video intercoms: live video, the two gate
relays, and ring/unlock events. Everything goes through the EZVIZ cloud, which
is not a documented API; see the repository README for what that implies.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import TYPE_CHECKING

from pyezvizapi.exceptions import (
    EzvizAuthTokenExpired,
    EzvizAuthVerificationCode,
    HTTPError,
    InvalidURL,
    PyEzvizError,
)
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_URL, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    HomeAssistantError,
)
from homeassistant.helpers import config_validation as cv
import homeassistant.helpers.device_registry as dr

from .api import EzvizIntercomApi, library_problem
from .const import (
    ATTR_ENABLE,
    ATTR_LOCK_NO,
    CONF_ENABLE_PUSH,
    CONF_SERIAL,
    CONF_TOKEN_DATA,
    CONF_VERIFICATION_CODE,
    DOMAIN,
    SERVICE_SET_VIDEO_ENCRYPTION,
    SERVICE_UNLOCK,
)
from .coordinator import EzvizIntercomCoordinator

if TYPE_CHECKING:
    from .push import EzvizPushListener

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CAMERA,
    Platform.EVENT,
    Platform.IMAGE,
    Platform.SENSOR,
]

ENCRYPTION_SCHEMA = vol.Schema(
    {
        vol.Required("device_id"): cv.string,
        vol.Required(ATTR_ENABLE): cv.boolean,
        vol.Optional(CONF_VERIFICATION_CODE): cv.string,
    }
)

UNLOCK_SCHEMA = vol.Schema(
    {
        vol.Required("device_id"): cv.string,
        vol.Required(ATTR_LOCK_NO): vol.All(vol.Coerce(int), vol.Range(min=1, max=8)),
    }
)


@dataclass
class EzvizIntercomRuntime:
    """What an active config entry owns at runtime."""

    api: EzvizIntercomApi
    coordinator: EzvizIntercomCoordinator
    push: EzvizPushListener | None = None


type EzvizIntercomConfigEntry = ConfigEntry[EzvizIntercomRuntime]


async def async_setup_entry(
    hass: HomeAssistant, entry: EzvizIntercomConfigEntry
) -> bool:
    """Set up one intercom from a config entry."""
    if (problem := library_problem()) is not None:
        # Say which library is wrong and why, instead of letting an obscure
        # ImportError surface as "Invalid handler specified".
        raise ConfigEntryNotReady(
            f"{problem}. See the integration's troubleshooting guide: this "
            "usually means Home Assistant's own EZVIZ integration pinned an "
            "older version of the library"
        )

    serial: str = entry.data[CONF_SERIAL]

    @callback
    def _store_token(token: dict) -> None:
        """Persist a refreshed session token in the config entry."""
        if token != entry.data.get(CONF_TOKEN_DATA):
            hass.config_entries.async_update_entry(
                entry, data={**entry.data, CONF_TOKEN_DATA: token}
            )

    api = EzvizIntercomApi(
        hass,
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
        entry.data[CONF_URL],
        token=entry.data.get(CONF_TOKEN_DATA),
        on_token_updated=_store_token,
    )

    if entry.data.get(CONF_TOKEN_DATA) is None:
        try:
            await api.async_login()
        except EzvizAuthVerificationCode as err:
            raise ConfigEntryAuthFailed(
                "The EZVIZ account needs a verification code again"
            ) from err
        except (PyEzvizError, HTTPError, InvalidURL) as err:
            raise ConfigEntryNotReady(f"Cannot reach the EZVIZ cloud: {err}") from err

    coordinator = EzvizIntercomCoordinator(hass, entry, api, serial)
    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryAuthFailed:
        await api.async_close()
        raise
    coordinator.prime()

    runtime = EzvizIntercomRuntime(api=api, coordinator=coordinator)

    if entry.options.get(CONF_ENABLE_PUSH, True) and api.token is not None:
        # Imported here, not at module level: real-time push is a convenience,
        # and the library's MQTT module pulls in a lot. If it cannot be
        # imported, polling still gives a working integration, so this must
        # never stop the whole thing from loading.
        try:
            from .push import EzvizPushListener

            runtime.push = EzvizPushListener(hass, coordinator, api.token)
            runtime.push.start()
        except ImportError as err:
            _LOGGER.warning(
                "Real-time push is unavailable in this installation of the "
                "EZVIZ library (%s); the integration will poll instead",
                err,
            )

    entry.runtime_data = runtime
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    _async_register_services(hass)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: EzvizIntercomConfigEntry
) -> bool:
    """Tear down an entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    runtime = entry.runtime_data
    if runtime.push is not None:
        await hass.async_add_executor_job(runtime.push.stop)
    await runtime.api.async_close()
    return unloaded


async def async_reload_entry(
    hass: HomeAssistant, entry: EzvizIntercomConfigEntry
) -> None:
    """Reload the entry when its options change."""
    await hass.config_entries.async_reload(entry.entry_id)


def _resolve_entry(
    hass: HomeAssistant, device_id: str
) -> tuple[ConfigEntry, EzvizIntercomRuntime]:
    """Return the loaded config entry a device id belongs to."""
    device = dr.async_get(hass).async_get(device_id)
    if device is None:
        raise HomeAssistantError(f"Unknown device id {device_id}")

    for entry_id in device.config_entries:
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is not None and entry.domain == DOMAIN:
            return entry, entry.runtime_data

    raise HomeAssistantError(
        f"Device {device_id} does not belong to an EZVIZ Intercom entry"
    )


@callback
def _async_register_services(hass: HomeAssistant) -> None:
    """Register the integration-wide services once."""
    if hass.services.has_service(DOMAIN, SERVICE_UNLOCK):
        return

    async def _handle_unlock(call: ServiceCall) -> None:
        """Open an arbitrary relay number on a configured intercom.

        This is the escape hatch for installations whose relays are not wired
        the way the two buttons assume.
        """
        _entry, runtime = _resolve_entry(hass, call.data["device_id"])
        try:
            await runtime.api.async_unlock(
                runtime.coordinator.serial,
                call.data[ATTR_LOCK_NO],
                runtime.coordinator.data.device,
            )
        except (PyEzvizError, HTTPError, InvalidURL, EzvizAuthTokenExpired) as err:
            raise HomeAssistantError(f"Unlock failed: {err}") from err

    async def _handle_encryption(call: ServiceCall) -> None:
        """Turn the device's video encryption on or off."""
        entry, runtime = _resolve_entry(hass, call.data["device_id"])
        code = call.data.get(CONF_VERIFICATION_CODE) or entry.options.get(
            CONF_VERIFICATION_CODE
        )
        try:
            await runtime.api.async_set_video_encryption(
                runtime.coordinator.serial, call.data[ATTR_ENABLE], code
            )
        except (PyEzvizError, HTTPError, InvalidURL, EzvizAuthTokenExpired) as err:
            raise HomeAssistantError(
                f"Could not change video encryption: {err}"
            ) from err
        # Reload so the camera entity appears or disappears to match.
        await hass.config_entries.async_reload(entry.entry_id)

    hass.services.async_register(
        DOMAIN, SERVICE_UNLOCK, _handle_unlock, schema=UNLOCK_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_VIDEO_ENCRYPTION,
        _handle_encryption,
        schema=ENCRYPTION_SCHEMA,
    )
