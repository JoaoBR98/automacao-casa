"""Teclas: uma entidade de evento por entrada de cada placa."""
from __future__ import annotations

from homeassistant.components.event import EventDeviceClass, EventEntity
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from . import DOMAIN, SIGNAL_BUTTON, SIGNAL_ONLINE


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None) -> None:
    if discovery_info is None:
        return
    data = hass.data[DOMAIN]
    if not data["inputs"]:
        return
    async_add_entities(
        KinconyButton(data["hub"], c["number"], channel)
        for c in data["controllers"]
        for channel in range(1, c["channels"] + 1)
    )


class KinconyButton(EventEntity):
    _attr_should_poll = False
    _attr_device_class = EventDeviceClass.BUTTON
    _attr_event_types = ["press", "long", "double", "release"]

    def __init__(self, hub, number: int, channel: int) -> None:
        self._hub = hub
        self._number = number
        self._channel = channel
        self._attr_name = f"Tecla {number}.{channel}"
        self._attr_unique_id = f"kincony_tecla_{number}_{channel:02d}"

    @property
    def available(self) -> bool:
        return self._hub.is_online(self._number)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, SIGNAL_BUTTON.format(self._number, self._channel), self._on_button
            )
        )
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_ONLINE.format(self._number), self._on_online)
        )

    @callback
    def _on_button(self, kind: str, duration: float) -> None:
        self._trigger_event(kind, {"canal": f"{self._number}.{self._channel}", "duration": duration})
        self.async_write_ha_state()

    @callback
    def _on_online(self, _online: bool) -> None:
        self.async_write_ha_state()
