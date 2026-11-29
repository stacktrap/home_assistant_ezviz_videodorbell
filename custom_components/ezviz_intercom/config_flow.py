"""Config flow for the EZVIZ Intercom integration."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from pyezvizapi.exceptions import (
    EzvizAuthTokenExpired,
    EzvizAuthVerificationCode,
    HTTPError,
    InvalidHost,
    InvalidURL,
    PyEzvizError,
)
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_PASSWORD, CONF_URL, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import EzvizIntercomApi
from .const import (
    CONF_CHANNEL,
    CONF_ENABLE_PUSH,
    CONF_FFMPEG_ARGUMENTS,
    CONF_LOCK_NO_GATE,
    CONF_LOCK_NO_MAIN_GATE,
    CONF_MFA_CODE,
    CONF_REGION,
    CONF_RELAY_PORT,
    CONF_RELAY_WRAPPER,
    CONF_SERIAL,
    CONF_TOKEN_DATA,
    CONF_VERIFICATION_CODE,
    CONF_VIDEO_SOURCE,
    DEFAULT_CHANNEL,
    DEFAULT_FFMPEG_ARGUMENTS,
    DEFAULT_LOCK_NO_GATE,
    DEFAULT_LOCK_NO_MAIN_GATE,
    DEFAULT_REGION,
    DEFAULT_RELAY_PORT,
    DEFAULT_RELAY_WRAPPER,
    DOMAIN,
    REGIONS,
    RELAY_WRAPPERS,
    VIDEO_SOURCE_AUTO,
    VIDEO_SOURCES,
)

_LOGGER = logging.getLogger(__name__)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): TextSelector(
            TextSelectorConfig(type=TextSelectorType.EMAIL)
        ),
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
        vol.Required(CONF_REGION, default=DEFAULT_REGION): SelectSelector(
            SelectSelectorConfig(
                options=sorted(REGIONS), mode=SelectSelectorMode.DROPDOWN
            )
        ),
    }
)

STEP_MFA_SCHEMA = vol.Schema({vol.Required(CONF_MFA_CODE): str})


class EzvizIntercomConfigFlow(ConfigFlow, domain=DOMAIN):
    """Walk the user through account login and device selection."""

    VERSION = 1

    def __init__(self) -> None:
        """Start with no credentials collected."""
        self._api: EzvizIntercomApi | None = None
        self._data: dict[str, Any] = {}
        self._intercoms: dict[str, dict[str, Any]] = {}

    # ------------------------------------------------------------------
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Collect the EZVIZ account credentials."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._data = {
                CONF_USERNAME: user_input[CONF_USERNAME],
                CONF_PASSWORD: user_input[CONF_PASSWORD],
                CONF_URL: REGIONS[user_input[CONF_REGION]],
                CONF_REGION: user_input[CONF_REGION],
            }
            self._api = self._build_api()
            try:
                await self._api.async_login()
            except EzvizAuthVerificationCode:
                return await self.async_step_mfa()
            except (EzvizAuthTokenExpired, PyEzvizError) as err:
                _LOGGER.debug("EZVIZ login refused: %s", err)
                errors["base"] = "invalid_auth"
            except (HTTPError, InvalidURL, InvalidHost) as err:
                _LOGGER.debug("EZVIZ cloud unreachable: %s", err)
                errors["base"] = "cannot_connect"
            else:
                return await self.async_step_device()

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_SCHEMA, errors=errors
        )

    async def async_step_mfa(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Answer the account's two-step verification challenge."""
        errors: dict[str, str] = {}
        assert self._api is not None

        if user_input is not None:
            try:
                await self._api.async_login(sms_code=user_input[CONF_MFA_CODE])
            except EzvizAuthVerificationCode:
                errors["base"] = "invalid_code"
            except (EzvizAuthTokenExpired, PyEzvizError):
                errors["base"] = "invalid_auth"
            except (HTTPError, InvalidURL, InvalidHost):
                errors["base"] = "cannot_connect"
            else:
                return await self.async_step_device()

        return self.async_show_form(
            step_id="mfa", data_schema=STEP_MFA_SCHEMA, errors=errors
        )

    async def async_step_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick which intercom of the account this entry controls."""
        assert self._api is not None
        errors: dict[str, str] = {}

        if not self._intercoms:
            try:
                self._intercoms = await self._api.async_get_intercoms()
            except (PyEzvizError, HTTPError, InvalidURL, InvalidHost) as err:
                _LOGGER.debug("Listing EZVIZ devices failed: %s", err)
                return self.async_abort(reason="cannot_connect")
            if not self._intercoms:
                return self.async_abort(reason="no_intercom")

        if user_input is not None:
            serial = user_input[CONF_SERIAL]
            await self.async_set_unique_id(serial)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=self._device_label(serial),
                data={
                    CONF_USERNAME: self._data[CONF_USERNAME],
                    CONF_PASSWORD: self._data[CONF_PASSWORD],
                    CONF_URL: self._data[CONF_URL],
                    CONF_SERIAL: serial,
                    CONF_TOKEN_DATA: self._api.token,
                },
            )

        schema = vol.Schema(
            {
                vol.Required(CONF_SERIAL): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            {"value": serial, "label": self._device_label(serial)}
                            for serial in self._intercoms
                        ],
                        mode=SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(step_id="device", data_schema=schema, errors=errors)

    # ------------------------------------------------------------------
    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start re-authentication after the cloud rejected the session."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the password again and refresh the stored session."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            api = EzvizIntercomApi(
                self.hass,
                entry.data[CONF_USERNAME],
                user_input[CONF_PASSWORD],
                entry.data[CONF_URL],
            )
            try:
                token = await api.async_login()
            except EzvizAuthVerificationCode:
                errors["base"] = "mfa_not_supported_here"
            except (EzvizAuthTokenExpired, PyEzvizError):
                errors["base"] = "invalid_auth"
            except (HTTPError, InvalidURL, InvalidHost):
                errors["base"] = "cannot_connect"
            else:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                        CONF_TOKEN_DATA: token,
                    },
                )
            finally:
                await api.async_close()

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PASSWORD): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    )
                }
            ),
            errors=errors,
        )

    # ------------------------------------------------------------------
    def _build_api(self) -> EzvizIntercomApi:
        """Create a throwaway API wrapper for the flow."""
        return EzvizIntercomApi(
            self.hass,
            self._data[CONF_USERNAME],
            self._data[CONF_PASSWORD],
            self._data[CONF_URL],
        )

    def _device_label(self, serial: str) -> str:
        """Return a human label for a serial, without exposing it in full."""
        device = self._intercoms.get(serial, {})
        info = device.get("deviceInfos") if isinstance(device, dict) else {}
        name = info.get("name") if isinstance(info, dict) else None
        model = info.get("deviceSubCategory") if isinstance(info, dict) else None
        parts = [part for part in (name, model) if part]
        return " - ".join(parts) if parts else serial

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        """Return the options flow."""
        return EzvizIntercomOptionsFlow()


class EzvizIntercomOptionsFlow(OptionsFlow):
    """Let the user map the relays and choose how video is fetched."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show and store the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        options = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_LOCK_NO_GATE,
                    default=options.get(CONF_LOCK_NO_GATE, DEFAULT_LOCK_NO_GATE),
                ): NumberSelector(
                    NumberSelectorConfig(min=1, max=8, mode=NumberSelectorMode.BOX)
                ),
                vol.Required(
                    CONF_LOCK_NO_MAIN_GATE,
                    default=options.get(
                        CONF_LOCK_NO_MAIN_GATE, DEFAULT_LOCK_NO_MAIN_GATE
                    ),
                ): NumberSelector(
                    NumberSelectorConfig(min=1, max=8, mode=NumberSelectorMode.BOX)
                ),
                vol.Required(
                    CONF_VIDEO_SOURCE,
                    default=options.get(CONF_VIDEO_SOURCE, VIDEO_SOURCE_AUTO),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=VIDEO_SOURCES,
                        mode=SelectSelectorMode.DROPDOWN,
                        translation_key="video_source",
                    )
                ),
                vol.Optional(
                    CONF_VERIFICATION_CODE,
                    default=options.get(CONF_VERIFICATION_CODE, ""),
                ): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                vol.Required(
                    CONF_RELAY_WRAPPER,
                    default=options.get(CONF_RELAY_WRAPPER, DEFAULT_RELAY_WRAPPER),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=RELAY_WRAPPERS,
                        mode=SelectSelectorMode.DROPDOWN,
                        translation_key="relay_wrapper",
                    )
                ),
                vol.Required(
                    CONF_RELAY_PORT,
                    default=options.get(CONF_RELAY_PORT, DEFAULT_RELAY_PORT),
                ): NumberSelector(
                    NumberSelectorConfig(min=0, max=65535, mode=NumberSelectorMode.BOX)
                ),
                vol.Required(
                    CONF_CHANNEL,
                    default=options.get(CONF_CHANNEL, DEFAULT_CHANNEL),
                ): NumberSelector(
                    NumberSelectorConfig(min=0, max=8, mode=NumberSelectorMode.BOX)
                ),
                vol.Required(
                    CONF_ENABLE_PUSH,
                    default=options.get(CONF_ENABLE_PUSH, True),
                ): bool,
                vol.Optional(
                    CONF_FFMPEG_ARGUMENTS,
                    default=options.get(
                        CONF_FFMPEG_ARGUMENTS, DEFAULT_FFMPEG_ARGUMENTS
                    ),
                ): str,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
