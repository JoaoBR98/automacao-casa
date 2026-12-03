"""Luzes: um rele por circuito de iluminacao."""
from __future__ import annotations

from homeassistant.components.light import ColorMode, LightEntity

from . import DOMAIN
from .entity import KinconyRelay


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None) -> None:
    if discovery_info is None:
        return
    data = hass.data[DOMAIN]
    async_add_entities(
        KinconyLight(data["hub"], c["number"], item["channel"], item["name"], item.get("icon"))
        for c in data["controllers"]
        for item in c["lights"]
    )


class KinconyLight(KinconyRelay, LightEntity):
    _attr_color_mode = ColorMode.ONOFF
    _attr_supported_color_modes = {ColorMode.ONOFF}
