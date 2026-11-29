"""Thin async wrapper around the blocking pyezvizapi client.

Every call into pyezvizapi performs blocking network I/O, so it must run in an
executor thread. A single client (and therefore a single cloud session) is
shared per config entry, and an asyncio lock serialises the calls so that a
session refresh triggered by one request cannot race another.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError, version as package_version
import logging
from typing import TYPE_CHECKING, Any

from pyezvizapi.client import EzvizClient
from pyezvizapi.constants import SoundMode
from pyezvizapi.exceptions import (
    EzvizAuthTokenExpired,
    EzvizAuthVerificationCode,
    HTTPError,
    InvalidURL,
    PyEzvizError,
)

from .const import INTERCOM_CATEGORIES

if TYPE_CHECKING:
    from pyezvizapi.devices.intercom_events import IntercomEvent

_LOGGER = logging.getLogger(__name__)

TERMINAL_NAME = "Hassio"


def resource_route(device: dict[str, Any]) -> tuple[str, str, str | None, str | None]:
    """Return the feature route used by the relay actions of an intercom.

    Mirrors the route the EZVIZ app uses: the ``Video`` resource of the device,
    not whichever resource the cloud happens to list first. Falls back to the
    documented default (``Video`` / ``1``) when the payload is unusable, so a
    missing field degrades to the known-good route instead of an error.
    """
    raw = device.get("resourceInfos") or []
    if isinstance(raw, dict):
        resources = [item for item in raw.values() if isinstance(item, dict)]
    elif isinstance(raw, list):
        resources = [item for item in raw if isinstance(item, dict)]
    else:
        resources = []

    video = [item for item in resources if item.get("resourceIdentifier") == "Video"]
    if video:
        resources = video

    info = next(iter(resources), None)
    resource_id = "Video"
    local_index = "1"
    stream_token: str | None = None
    lock_type: str | None = None

    if info:
        identifier = info.get("resourceIdentifier")
        if isinstance(identifier, str) and identifier:
            resource_id = identifier
        index = info.get("localIndex")
        if isinstance(index, (int, str)):
            local_index = str(index)
        token = info.get("streamToken")
        if isinstance(token, str) and token:
            stream_token = token
        if isinstance(info.get("type"), str):
            lock_type = info["type"]

    return resource_id, local_index, stream_token, lock_type


def mask_serial(serial: str | None) -> str:
    """Return a serial safe to put in a log line."""
    if not serial:
        return "unknown"
    return f"{serial[:6]}***" if len(serial) > 6 else "***"


MIN_LIBRARY_VERSION = "2.6.0"


def library_problem() -> str | None:
    """Return why the installed pyezvizapi cannot be used, or None if it can.

    Home Assistant releases up to 2026.1 pin ``pyezvizapi==1.0.0.7`` for their
    own EZVIZ integration. That release predates everything the intercoms need:
    no ``remote_unlock``, no ``devices`` package, no cloud streaming. Worse, if
    both versions end up installed one over the other, the package is left in a
    mixed state whose import errors say nothing useful.

    The installed metadata can lie about such a mix, so the capability itself is
    checked as well.
    """
    try:
        installed = package_version("pyezvizapi")
    except PackageNotFoundError:
        return "The pyezvizapi library is not installed"

    if not hasattr(EzvizClient, "remote_unlock"):
        return (
            f"The installed pyezvizapi ({installed}) cannot open the intercom "
            f"relays. Version {MIN_LIBRARY_VERSION} or later is required"
        )

    try:
        import pyezvizapi.devices.intercom_events
        import pyezvizapi.streaming.cloud.bootstrap  # noqa: F401
    except ImportError as err:
        return (
            f"The installed pyezvizapi ({installed}) is incomplete or mixed "
            f"between versions ({err}). Version {MIN_LIBRARY_VERSION} or later "
            "is required"
        )

    return None


def has_video_resource(device: dict[str, Any]) -> bool:
    """Return whether the device exposes a Video resource.

    An HP5 shows up on the account twice: the station's own serial and the
    composite serial of the intercom. Only the latter carries a ``Video``
    resource, and only it can stream or open relays. Offering the other one
    produces an entry whose camera fails with "Could not find VTM resource".
    """
    raw = device.get("resourceInfos") or []
    resources = (
        list(raw.values())
        if isinstance(raw, dict)
        else (raw if isinstance(raw, list) else [])
    )
    return any(
        isinstance(resource, dict) and resource.get("resourceIdentifier") == "Video"
        for resource in resources
    )


def video_channel(device: dict[str, Any], override: int = 0) -> int:
    """Return the stream channel of the device's Video resource.

    pyezvizapi looks the VTM server up by resource. Called without a channel it
    picks the device's *first* resource, which on these intercoms is the
    ``global`` one, and that has no VTM server attached: the stream then fails
    with "Could not find VTM server for resource ...". The channel to ask for
    is the ``localIndex`` of the ``Video`` resource.

    ``override`` wins when it is non-zero, for installations that need to force
    a different channel.
    """
    if override:
        return override

    raw = device.get("resourceInfos") or []
    resources = (
        list(raw.values())
        if isinstance(raw, dict)
        else (raw if isinstance(raw, list) else [])
    )
    for resource in resources:
        if not isinstance(resource, dict):
            continue
        if resource.get("resourceIdentifier") != "Video":
            continue
        index = str(resource.get("localIndex", ""))
        if index.isdigit():
            return int(index)
    return 1


def sanitise_device(device: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of the cloud payload that upstream can parse.

    pyezvizapi maps some numeric fields onto strict enums and raises when the
    device reports a value the enum does not know. Real HP5 units report
    ``alarmSoundMode: 5``, which no released version of the library accepts, so
    composing the status crashes on an otherwise healthy device. Reported
    upstream as RenierM26/pyEzvizApi#497; this workaround can go once that is
    fixed and Home Assistant ships the fixed version. Unknown values
    are replaced with the library's own "unknown" member; nothing else in the
    payload is touched, and the raw value stays available in the device dict.
    """
    status = device.get("STATUS")
    if not isinstance(status, dict):
        return device

    known = {member.value for member in SoundMode}
    raw = status.get("alarmSoundMode")
    try:
        value: Any = int(raw)
    except (TypeError, ValueError):
        value = raw
    if value in known:
        return device

    _LOGGER.debug(
        "Device reports an unknown alarm sound mode (%s); using the library's "
        "unknown value so the status can still be read",
        raw,
    )
    patched = dict(device)
    patched_status = dict(status)
    patched_status["alarmSoundMode"] = SoundMode.UNKNOWN.value
    patched["STATUS"] = patched_status
    return patched


def fallback_status(serial: str, device: dict[str, Any]) -> dict[str, Any]:
    """Compose a minimal status straight from the cloud payload.

    Used when the library cannot compose the full status for this device. It
    keeps the integration usable - the relays and the live video do not depend
    on the status - instead of taking the whole device offline.
    """
    info = device.get("deviceInfos")
    info = info if isinstance(info, dict) else {}
    connection = device.get("CONNECTION")
    connection = connection if isinstance(connection, dict) else {}
    status = device.get("STATUS")
    status = status if isinstance(status, dict) else {}

    return {
        "serial": serial,
        "name": info.get("name"),
        "version": info.get("version"),
        "status": info.get("status"),
        "device_category": info.get("deviceCategory"),
        "device_sub_category": info.get("deviceSubCategory"),
        "local_ip": connection.get("localIp"),
        "wan_ip": connection.get("netIp"),
        "reported_local_rtsp_port": connection.get("localRtspPort"),
        "local_rtsp_port": str(connection.get("localRtspPort") or "554"),
        "encrypted": bool(status.get("isEncrypt")),
        "Motion_Trigger": False,
        "WIFI": device.get("WIFI"),
        "partial": True,
    }


class EzvizIntercomApi:
    """Own the pyezvizapi client for one config entry."""

    def __init__(
        self,
        hass: Any,
        account: str,
        password: str,
        url: str,
        token: dict[str, Any] | None = None,
        *,
        on_token_updated: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        """Store credentials; the client itself is built on first use."""
        self._hass = hass
        self._account = account
        self._password = password
        self._url = url
        self._token = token
        self._on_token_updated = on_token_updated
        self._client: EzvizClient | None = None
        self._lock = asyncio.Lock()

    # ------------------------------------------------------------------
    # plumbing
    # ------------------------------------------------------------------
    def _build_client(self) -> EzvizClient:
        """Create the client. Runs in an executor thread."""
        return EzvizClient(
            account=self._account,
            password=self._password,
            url=self._url,
            token=self._token,
            on_token_updated=self._handle_token_updated,
        )

    def _handle_token_updated(self, token: dict[str, Any]) -> None:
        """Receive a refreshed session token from a worker thread."""
        self._token = token
        if self._on_token_updated is not None:
            # Called from the library's thread: hop back onto the event loop.
            self._hass.loop.call_soon_threadsafe(self._on_token_updated, token)

    async def _async_client(self) -> EzvizClient:
        """Return the shared client, creating it if needed."""
        if self._client is None:
            self._client = await self._hass.async_add_executor_job(self._build_client)
        return self._client

    async def _async_run(self, func: Callable[..., Any], *args: Any) -> Any:
        """Run one blocking library call under the entry-wide lock."""
        async with self._lock:
            return await self._hass.async_add_executor_job(func, *args)

    @property
    def raw_client(self) -> EzvizClient:
        """Return the live client for callers that must run in their own thread.

        Used by the video relay, which blocks for the whole stream and therefore
        cannot hold the entry-wide lock.
        """
        if self._client is None:
            raise PyEzvizError("The EZVIZ client is not initialised yet")
        return self._client

    @property
    def token(self) -> dict[str, Any] | None:
        """Return the last known session token."""
        return self._token

    # ------------------------------------------------------------------
    # authentication
    # ------------------------------------------------------------------
    async def async_login(self, sms_code: str | None = None) -> dict[str, Any]:
        """Log in, optionally answering a multi-factor challenge.

        Raises EzvizAuthVerificationCode when the cloud wants an SMS code.
        """
        client = await self._async_client()

        def _login() -> dict[str, Any]:
            client.login(sms_code=sms_code)
            return client.export_token()

        token = await self._async_run(_login)
        self._token = token
        if self._on_token_updated is not None:
            self._on_token_updated(token)
        return token

    async def async_send_mfa_code(self) -> bool:
        """Ask the cloud to send a new verification code."""
        client = await self._async_client()
        return bool(await self._async_run(client.send_mfa_code))

    async def async_close(self) -> None:
        """Release the HTTP session. Never logs out the shared cloud account."""
        if self._client is None:
            return
        client = self._client
        self._client = None
        try:
            await self._hass.async_add_executor_job(client.close_session)
        except (PyEzvizError, OSError) as err:  # pragma: no cover - best effort
            _LOGGER.debug("Closing EZVIZ session failed: %s", err)

    # ------------------------------------------------------------------
    # devices
    # ------------------------------------------------------------------
    async def async_get_devices(self) -> dict[str, Any]:
        """Return every device on the account, keyed by serial."""
        client = await self._async_client()
        result = await self._async_run(client.get_device_infos)
        return result if isinstance(result, dict) else {}

    async def async_get_intercoms(self) -> dict[str, dict[str, Any]]:
        """Return only the HP5/HP7-style intercoms of the account."""
        devices = await self.async_get_devices()
        intercoms: dict[str, dict[str, Any]] = {}
        for serial, device in devices.items():
            if not isinstance(device, dict):
                continue
            info = device.get("deviceInfos")
            if not isinstance(info, dict):
                continue
            if info.get("deviceCategory") in INTERCOM_CATEGORIES:
                intercoms[serial] = device

        # Prefer the entries that can actually stream and unlock. The fallback
        # keeps unknown layouts selectable rather than showing nothing.
        streamable = {
            serial: device
            for serial, device in intercoms.items()
            if has_video_resource(device)
        }
        return streamable or intercoms

    async def async_get_state(
        self, serial: str
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Return (raw device payload, composed status) with one cloud fetch.

        The device payload is handed to EzvizCamera so that it does not fetch
        the device list a second time.
        """
        client = await self._async_client()

        def _state() -> tuple[dict[str, Any], dict[str, Any]]:
            from pyezvizapi.devices.camera import EzvizCamera

            device = client.get_device_infos(serial)
            if not isinstance(device, dict) or not device:
                raise PyEzvizError(
                    f"Device {mask_serial(serial)} is not on this EZVIZ account"
                )
            try:
                camera = EzvizCamera(client, serial, sanitise_device(device))
                return device, dict(camera.status())
            except (ValueError, KeyError, TypeError) as err:
                # A field the library cannot interpret must not cost us the
                # relays and the live video, which do not need the status.
                _LOGGER.warning(
                    "Could not compose the full status of %s (%s); falling back "
                    "to the values the cloud payload provides directly",
                    mask_serial(serial),
                    err,
                )
                return device, fallback_status(serial, device)

        return await self._async_run(_state)

    # ------------------------------------------------------------------
    # actions
    # ------------------------------------------------------------------
    async def async_unlock(
        self, serial: str, lock_no: int, device: dict[str, Any] | None = None
    ) -> bool:
        """Open exactly one relay of the intercom.

        No fallback to the other relay: opening the wrong gate is worse than
        reporting a failure the user can retry.
        """
        client = await self._async_client()
        resource_id, local_index, stream_token, lock_type = resource_route(device or {})
        token = client.export_token() if self._token is None else self._token
        user_id = str((token or {}).get("username") or self._account)

        def _unlock() -> bool:
            return bool(
                client.remote_unlock(
                    serial,
                    user_id,
                    lock_no,
                    resource_id=resource_id,
                    local_index=local_index,
                    stream_token=stream_token,
                    lock_type=lock_type,
                    terminal_filter_name=TERMINAL_NAME,
                    use_terminal_bind=True,
                )
            )

        _LOGGER.debug("Unlocking relay %s on %s", lock_no, mask_serial(serial))
        return bool(await self._async_run(_unlock))

    async def async_set_video_encryption(
        self, serial: str, enable: bool, verification_code: str | None
    ) -> bool:
        """Turn the device's video encryption on or off.

        Encrypted live view cannot work: decryption in the library is a bounded
        capture, so it refuses an open-ended stream. Turning encryption off is
        what makes the live picture possible at all.
        """
        client = await self._async_client()

        def _set() -> bool:
            return bool(
                client.set_video_enc(
                    serial,
                    enable=1 if enable else 0,
                    camera_verification_code=verification_code or None,
                )
            )

        return bool(await self._async_run(_set))

    # ------------------------------------------------------------------
    # events
    # ------------------------------------------------------------------
    async def async_get_events(self, serial: str) -> tuple[IntercomEvent, ...]:
        """Return the recent ring/unlock history of one intercom."""
        client = await self._async_client()

        def _events() -> tuple[IntercomEvent, ...]:
            from pyezvizapi.devices.intercom_events import get_intercom_events

            return get_intercom_events(client, (serial,))

        try:
            return tuple(await self._async_run(_events))
        except (EzvizAuthTokenExpired, EzvizAuthVerificationCode):
            raise
        except (PyEzvizError, ImportError) as err:
            _LOGGER.debug("Intercom event history unavailable: %s", err)
            return ()

    async def async_download_alarm_image(
        self, serial: str, image_url: str, verification_code: str | None
    ) -> bytes | None:
        """Download the snapshot of an event, decrypting it when needed.

        The URL the cloud reports is not publicly fetchable: Home Assistant
        gets an error if it tries, and on recent firmware the picture is
        encrypted with the device verification code anyway. The library knows
        how to do both steps.
        """
        client = await self._async_client()

        def _download() -> bytes | None:
            return client.download_alarm_image(
                image_url,
                serial,
                encryption_key=verification_code or None,
                decrypt=bool(verification_code),
            )

        try:
            return await self._async_run(_download)
        except (PyEzvizError, HTTPError, InvalidURL, OSError, ValueError) as err:
            _LOGGER.debug(
                "Could not fetch the event snapshot for %s: %s",
                mask_serial(serial),
                err,
            )
            return None

    # ------------------------------------------------------------------
    # video
    # ------------------------------------------------------------------
    async def async_cloud_stream_relay(
        self, serial: str, output: Any, *, channel: int, media_key: str | None
    ) -> None:
        """Copy the cloud (VTM) stream of one intercom into ``output``.

        Blocks for as long as the stream lasts, so callers run it in a thread of
        their own rather than through the shared lock.
        """
        client = await self._async_client()
        from pyezvizapi.streaming.cloud.bootstrap import copy_cloud_stream_to_mpegts

        def _copy() -> None:
            copy_cloud_stream_to_mpegts(
                client,
                serial,
                output,
                channel=channel,
                decrypt_video=bool(media_key),
                media_key=media_key or None,
            )

        await self._hass.async_add_executor_job(_copy)
