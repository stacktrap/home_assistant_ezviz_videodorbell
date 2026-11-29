"""Local TCP relay for the EZVIZ cloud (VTM) video stream.

The HP5/HP7 intercoms do not expose RTSP or ONVIF. The only general way to see
their live video is the EZVIZ cloud relay, which pyezvizapi can read and remux
to MPEG-TS. Home Assistant's stream provider, however, wants a URL it can open.

This module bridges the two: a tiny TCP listener on localhost that, for each
client that connects, opens a fresh cloud stream and copies the remuxed
MPEG-TS into the socket. ffmpeg/go2rtc then simply reads tcp://127.0.0.1:<port>.

Only one viewer at a time is served, which matches the device: the cloud relay
hands out a single session per stream token.
"""

from __future__ import annotations

import contextlib
import logging
import socket
import threading
from typing import Any

from pyezvizapi.exceptions import PyEzvizError

from homeassistant.core import HomeAssistant

from .api import mask_serial

_LOGGER = logging.getLogger(__name__)

ACCEPT_TIMEOUT = 1.0


class CloudStreamRelay:
    """Serve the cloud stream of one intercom on a local TCP port."""

    def __init__(
        self,
        hass: HomeAssistant,
        client_factory: Any,
        serial: str,
        *,
        host: str = "127.0.0.1",
        port: int,
        channel: int,
        media_key: str | None,
    ) -> None:
        """Store the relay configuration; nothing is bound yet."""
        self._hass = hass
        self._client_factory = client_factory
        self._serial = serial
        self._host = host
        self._port = port
        self._channel = channel
        self._media_key = media_key
        self._socket: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self.last_error: str | None = None

    @property
    def port(self) -> int:
        """Return the port the relay listens on."""
        return self._port

    @property
    def url(self) -> str:
        """Return the bare TCP URL of the relay."""
        return f"tcp://{self._host}:{self._port}"

    def start(self) -> None:
        """Bind the port and start accepting viewers.

        A busy port must not cost the user their video: every intercom runs its
        own relay, so a fixed port collides as soon as there is more than one.
        When the configured port is taken, fall back to a free one.
        """
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((self._host, self._port))
        except OSError as err:
            if self._port == 0:
                sock.close()
                raise
            _LOGGER.warning(
                "Local video relay port %s is not available (%s); using a free "
                "port instead",
                self._port,
                err,
            )
            sock.bind((self._host, 0))
        sock.listen(1)
        sock.settimeout(ACCEPT_TIMEOUT)
        self._socket = sock
        self._port = sock.getsockname()[1]
        self._thread = threading.Thread(
            target=self._serve, name=f"ezviz_intercom_relay_{self._port}", daemon=True
        )
        self._thread.start()
        _LOGGER.debug(
            "Cloud relay for %s listening on %s", mask_serial(self._serial), self.url
        )

    def stop(self) -> None:
        """Stop accepting viewers and close the port."""
        self._stop.set()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=5)
        sock = self._socket
        self._socket = None
        if sock is not None:
            # Closing a socket that is already gone is not worth reporting.
            with contextlib.suppress(OSError):
                sock.close()

    # ------------------------------------------------------------------
    def _serve(self) -> None:
        """Accept one viewer at a time until stopped."""
        sock = self._socket
        if sock is None:  # pragma: no cover - defensive
            return
        while not self._stop.is_set():
            try:
                conn, _ = sock.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            with conn:
                self._pump(conn)

    def _pump(self, conn: socket.socket) -> None:
        """Copy one cloud stream session into a connected viewer."""
        from pyezvizapi.streaming.cloud.bootstrap import copy_cloud_stream_to_mpegts

        try:
            client = self._client_factory()
        except (PyEzvizError, OSError) as err:
            self.last_error = str(err)
            _LOGGER.error("Cannot open the EZVIZ session for live video: %s", err)
            return

        try:
            with conn.makefile("wb") as output:
                copy_cloud_stream_to_mpegts(
                    client,
                    self._serial,
                    output,
                    channel=self._channel,
                    decrypt_video=bool(self._media_key),
                    media_key=self._media_key or None,
                )
        except (BrokenPipeError, ConnectionResetError):
            # The viewer went away; that is the normal way a stream ends.
            _LOGGER.debug("Live video viewer disconnected from the relay")
        except (PyEzvizError, OSError, ValueError) as err:
            self.last_error = str(err)
            _LOGGER.warning(
                "Live video from %s stopped: %s", mask_serial(self._serial), err
            )
        else:
            self.last_error = None
