"""Chaves: reles que nao sao luz (por exemplo, o contator geral)."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity

from . import DOMAIN
from .entity import KinconyRelay


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None) -> None:
    if discovery_info is None:
        return
    data = hass.data[DOMAIN]
    async_add_entities(
        KinconySwitch(data["hub"], c["number"], item["channel"], item["name"], item.get("icon"))
        for c in data["controllers"]
        for item in c["switches"]
    )


class KinconySwitch(KinconyRelay, SwitchEntity):
    pass
