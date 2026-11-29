"""Constants for the EZVIZ Intercom integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "ezviz_intercom"
MANUFACTURER: Final = "EZVIZ"

# --- Config entry keys -------------------------------------------------------
CONF_SERIAL: Final = "serial"
CONF_REGION: Final = "region"
CONF_TOKEN_DATA: Final = "token_data"
CONF_MFA_CODE: Final = "mfa_code"

# --- Option keys -------------------------------------------------------------
# EZVIZ numbers the two relays of the intercom. Upstream pyezvizapi calls
# lockNo 2 "door" (pedestrian door / cancello) and lockNo 1 "gate"
# (driveway gate / cancellone). Wiring differs between installations, so both
# are user-configurable and can simply be swapped.
CONF_LOCK_NO_GATE: Final = "lock_no_gate"
CONF_LOCK_NO_MAIN_GATE: Final = "lock_no_main_gate"
CONF_VIDEO_SOURCE: Final = "video_source"
CONF_VERIFICATION_CODE: Final = "verification_code"
CONF_RELAY_PORT: Final = "relay_port"
CONF_RELAY_WRAPPER: Final = "relay_wrapper"
CONF_CHANNEL: Final = "channel"
CONF_ENABLE_PUSH: Final = "enable_push"
CONF_FFMPEG_ARGUMENTS: Final = "ffmpeg_arguments"

DEFAULT_LOCK_NO_GATE: Final = 2
DEFAULT_LOCK_NO_MAIN_GATE: Final = 1
# 0 means: derive the channel from the device's own Video resource.
DEFAULT_CHANNEL: Final = 0
# 0 lets the system pick a free port: two config entries must not fight
# over the same one.
DEFAULT_RELAY_PORT: Final = 0
DEFAULT_FFMPEG_ARGUMENTS: Final = "/Streaming/Channels/102"

# Video source selection.
VIDEO_SOURCE_AUTO: Final = "auto"
VIDEO_SOURCE_CLOUD: Final = "cloud"
VIDEO_SOURCE_RTSP: Final = "rtsp"
VIDEO_SOURCE_DISABLED: Final = "disabled"
VIDEO_SOURCES: Final = [
    VIDEO_SOURCE_AUTO,
    VIDEO_SOURCE_CLOUD,
    VIDEO_SOURCE_RTSP,
    VIDEO_SOURCE_DISABLED,
]

# How the cloud relay URL is handed to the stream provider.
#
# Home Assistant's own "stream" integration opens the URL with ffmpeg, which
# understands tcp:// but not a "ffmpeg:" prefix: given one it fails with
# "Protocol not found". go2rtc, on the other hand, refuses a bare tcp:// source
# and wants exactly that prefix. The bare URL is the default because it is what
# a stock installation uses.
RELAY_WRAPPER_FFMPEG: Final = "ffmpeg"
RELAY_WRAPPER_RAW: Final = "raw"
RELAY_WRAPPERS: Final = [RELAY_WRAPPER_RAW, RELAY_WRAPPER_FFMPEG]
DEFAULT_RELAY_WRAPPER: Final = RELAY_WRAPPER_RAW

# --- Regions ----------------------------------------------------------------
# API host per region, as used by pyezvizapi. The cloud may still redirect the
# session to another host after login; that is handled by the library.
REGIONS: Final[dict[str, str]] = {
    "eu": "apiieu.ezvizlife.com",
    "us": "apiius.ezvizlife.com",
    "sa": "apiisa.ezvizlife.com",
    "as": "apiias.ezvizlife.com",
    "cn": "apiicn.ezvizlife.com",
    "ru": "apirus.ezvizru.com",
}
DEFAULT_REGION: Final = "eu"

# --- Device model support ----------------------------------------------------
# Cloud device category reported by the HP5/HP7 family of intercoms.
INTERCOM_CATEGORIES: Final = ("BDoorBell", "DBScreen")

# --- Polling -----------------------------------------------------------------
SCAN_INTERVAL: Final = timedelta(seconds=30)
EVENT_SCAN_INTERVAL: Final = timedelta(seconds=30)

# --- Home Assistant bus events ----------------------------------------------
EVENT_DOORBELL: Final = f"{DOMAIN}_doorbell"
EVENT_UNLOCK: Final = f"{DOMAIN}_unlock"

# Event entity types.
EVENT_TYPE_RING: Final = "ring"
EVENT_TYPE_UNLOCK: Final = "lock_unlocked"

# --- Services ----------------------------------------------------------------
SERVICE_UNLOCK: Final = "unlock"
SERVICE_SET_VIDEO_ENCRYPTION: Final = "set_video_encryption"
ATTR_LOCK_NO: Final = "lock_no"
ATTR_ENABLE: Final = "enable"

# Keys that must never leave the installation in diagnostics or logs.
TO_REDACT: Final = {
    "username",
    "password",
    "serial",
    "deviceSerial",
    "device_serial",
    "sessionId",
    "session_id",
    "rfSessionId",
    "rf_session_id",
    "encryptkey",
    "encryptPwd",
    "encrypted_pwd_hash",
    "validateCode",
    "verification_code",
    "bindCode",
    "streamToken",
    "stream_token",
    "token_data",
    "feature_code",
    "featureCode",
    "mac",
    "mac_address",
    "local_ip",
    "wan_ip",
    "netIp",
    "ssid",
    "userId",
    "user_id",
    "picUrl",
    "last_alarm_pic",
}
