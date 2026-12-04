"""Constants for Brewtools Cloud."""

from homeassistant.const import Platform

DOMAIN = "brewtools_cloud"
NAME = "Brewtools Cloud"
PLATFORMS = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.SWITCH,
    Platform.SELECT,
]
CONF_DEVICE_ID = "system_id"
CONF_DEVICE_URL = "system_url"
CONF_DEVICE_NAME = "system_name"
CONF_ENABLE_CONTROL = "enable_control"
CONF_SCAN_INTERVAL = "scan_interval"
DEFAULT_SCAN_INTERVAL = 20
MIN_SCAN_INTERVAL = 10
MAX_SCAN_INTERVAL = 120
