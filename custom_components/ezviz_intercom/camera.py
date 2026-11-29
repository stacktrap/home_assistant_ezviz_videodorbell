"""Live video for the EZVIZ Intercom integration.

Two sources are possible:

* ``rtsp`` - some firmware exposes a LAN RTSP server. When the cloud reports a
  local IP and RTSP port and the verification code is known, this is the best
  option: local, low latency, no cloud dependency.
* ``cloud`` - the EZVIZ VTM relay, remuxed to MPEG-TS and served on a local TCP
  port by :mod:`.stream_relay`. This is what the HP5/HP7 normally need, because
  their firmware does not expose RTSP or ONVIF.

``auto`` prefers RTSP when the device reports it and falls back to the cloud.
"""

from __future__ import annotations

import logging

from homeassistant.components import ffmpeg
from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import EzvizIntercomConfigEntry
from .api import has_video_resource, video_channel
from .const import (
    CONF_CHANNEL,
    CONF_FFMPEG_ARGUMENTS,
    CONF_RELAY_PORT,
    CONF_RELAY_WRAPPER,
    CONF_VERIFICATION_CODE,
    CONF_VIDEO_SOURCE,
    DEFAULT_CHANNEL,
    DEFAULT_FFMPEG_ARGUMENTS,
    DEFAULT_RELAY_PORT,
    DEFAULT_RELAY_WRAPPER,
    RELAY_WRAPPER_FFMPEG,
    VIDEO_SOURCE_AUTO,
    VIDEO_SOURCE_CLOUD,
    VIDEO_SOURCE_DISABLED,
    VIDEO_SOURCE_RTSP,
)
from .coordinator import EzvizIntercomCoordinator
from .entity import EzvizIntercomEntity
from .stream_relay import CloudStreamRelay

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EzvizIntercomConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the live camera entity."""
    if entry.options.get(CONF_VIDEO_SOURCE, VIDEO_SOURCE_AUTO) == VIDEO_SOURCE_DISABLED:
        return

    coordinator = entry.runtime_data.coordinator
    status = coordinator.data.status if coordinator.data else {}
    if status.get("encrypted"):
        # Live view cannot work while the device encrypts its video, so a
        # camera entity would only ever show a broken player. The entity
        # appears as soon as encryption is turned off and the entry reloads.
        _LOGGER.warning(
            "No camera entity is created because video encryption is enabled "
            "on this device: live view is not possible in that state. Turn it "
            "off with the ezviz_intercom.set_video_encryption action to get "
            "the camera"
        )
        return

    device = coordinator.data.device if coordinator.data else {}
    if not has_video_resource(device):
        # Without a Video resource there is no stream to serve: creating the
        # entity would only start a relay that cannot find its VTM server.
        _LOGGER.warning(
            "This device exposes no video resource, so no camera entity is "
            "created. On an HP5 the intercom is the entry with the composite "
            "serial; the other one cannot stream"
        )
        return

    async_add_entities([EzvizIntercomCamera(coordinator, entry)])


class EzvizIntercomCamera(EzvizIntercomEntity, Camera):
    """The live view of the intercom."""

    _attr_supported_features = CameraEntityFeature.STREAM

    def __init__(
        self,
        coordinator: EzvizIntercomCoordinator,
        entry: EzvizIntercomConfigEntry,
    ) -> None:
        """Initialise the camera without opening anything yet."""
        EzvizIntercomEntity.__init__(self, coordinator, "live")
        Camera.__init__(self)
        self._entry = entry
        self._relay: CloudStreamRelay | None = None

    # ------------------------------------------------------------------
    # configuration helpers
    # ------------------------------------------------------------------
    @property
    def _options(self) -> dict:
        return dict(self._entry.options)

    @property
    def _verification_code(self) -> str | None:
        code = self._options.get(CONF_VERIFICATION_CODE)
        return str(code) if code else None

    def _rtsp_url(self) -> str | None:
        """Return the LAN RTSP URL, when the device and options allow one."""
        status = self.coordinator.data.status if self.coordinator.data else {}
        local_ip = status.get("local_ip")
        code = self._verification_code
        if not local_ip or local_ip in ("0.0.0.0", None) or not code:
            return None
        if not status.get("reported_local_rtsp_port"):
            # The library defaults the port to 554 even when the device never
            # reported one, so trust the reported value only.
            return None
        port = status.get("local_rtsp_port") or "554"
        path = self._options.get(CONF_FFMPEG_ARGUMENTS, DEFAULT_FFMPEG_ARGUMENTS)
        return f"rtsp://admin:{code}@{local_ip}:{port}{path}"

    async def _async_relay_url(self) -> str | None:
        """Return the local relay URL, starting the relay on first use."""
        status = self.coordinator.data.status if self.coordinator.data else {}
        if status.get("encrypted"):
            # Decryption in pyezvizapi is a bounded capture: it collects the
            # whole clip before decoding, so it refuses an open-ended stream
            # ("Encrypted cloud stream decrypt requires a positive finite
            # duration_seconds or max_packets"). Live view is therefore only
            # possible with encryption switched off on the device. Starting a
            # relay anyway would just produce a black picture.
            _LOGGER.error(
                "Live video is not possible while video encryption is enabled "
                "on this device. Turn it off from the EZVIZ app, or call the "
                "ezviz_intercom.set_video_encryption action with enable: false"
            )
            return None

        if self._relay is None:
            api = self._entry.runtime_data.api
            relay = CloudStreamRelay(
                self.hass,
                lambda: api.raw_client,
                self._serial,
                port=int(self._options.get(CONF_RELAY_PORT, DEFAULT_RELAY_PORT) or 0),
                channel=video_channel(
                    self.coordinator.data.device if self.coordinator.data else {},
                    int(self._options.get(CONF_CHANNEL, DEFAULT_CHANNEL)),
                ),
                # Decryption cannot work on a live stream (see above), so
                # the relay never attempts it.
                media_key=None,
            )
            try:
                await self.hass.async_add_executor_job(relay.start)
            except OSError as err:
                _LOGGER.error(
                    "Cannot start the local video relay on port %s: %s",
                    self._options.get(CONF_RELAY_PORT, DEFAULT_RELAY_PORT),
                    err,
                )
                return None
            self._relay = relay

        url = self._relay.url
        if self._options.get(CONF_RELAY_WRAPPER, DEFAULT_RELAY_WRAPPER) == (
            RELAY_WRAPPER_FFMPEG
        ):
            # Only go2rtc understands this form; Home Assistant's own stream
            # engine would report "Protocol not found".
            return f"ffmpeg:{url}#video=copy#audio=copy"
        return url

    # ------------------------------------------------------------------
    # Camera API
    # ------------------------------------------------------------------
    async def stream_source(self) -> str | None:
        """Return the URL the stream provider should open."""
        source = self._options.get(CONF_VIDEO_SOURCE, VIDEO_SOURCE_AUTO)
        if source == VIDEO_SOURCE_DISABLED:
            return None
        if source in (VIDEO_SOURCE_AUTO, VIDEO_SOURCE_RTSP):
            rtsp = self._rtsp_url()
            if rtsp:
                return rtsp
            if source == VIDEO_SOURCE_RTSP:
                _LOGGER.debug(
                    "No usable LAN RTSP stream reported; set the video source to "
                    "'cloud' to use the EZVIZ relay instead"
                )
                return None
        if source in (VIDEO_SOURCE_AUTO, VIDEO_SOURCE_CLOUD):
            return await self._async_relay_url()
        return None

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        """Return a still frame, grabbed from whatever stream is available."""
        source = await self.stream_source()
        if not source:
            return None
        if source.startswith("ffmpeg:"):
            # Strip the go2rtc-only prefix and options before handing the URL
            # to ffmpeg directly.
            source = source[len("ffmpeg:") :].split("#", 1)[0]
        return await ffmpeg.async_get_image(
            self.hass, source, width=width, height=height
        )

    async def async_will_remove_from_hass(self) -> None:
        """Close the local relay when the entity goes away."""
        relay = self._relay
        self._relay = None
        if relay is not None:
            await self.hass.async_add_executor_job(relay.stop)
        await super().async_will_remove_from_hass()
