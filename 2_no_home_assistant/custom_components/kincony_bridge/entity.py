"""Base comum das luzes e chaves: um rele de uma placa."""
from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from . import SIGNAL_COIL, SIGNAL_ONLINE


class KinconyRelay(Entity):
    _attr_should_poll = False

    def __init__(self, hub, number: int, channel: int, name: str, icon: str | None) -> None:
        self._hub = hub
        self._number = number
        self._channel = channel
        self._attr_name = name
        self._attr_unique_id = f"kincony_{number}_{channel:02d}"
        self._attr_icon = icon
        self._attr_is_on = None
        self._attr_extra_state_attributes = {"canal": f"{number}.{channel}"}

    @property
    def available(self) -> bool:
        return self._hub.is_online(self._number)

    async def async_added_to_hass(self) -> None:
        self._attr_is_on = self._hub.coil(self._number, self._channel)
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, SIGNAL_COIL.format(self._number, self._channel), self._on_coil
            )
        )
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_ONLINE.format(self._number), self._on_online)
        )

    @callback
    def _on_coil(self, state: bool) -> None:
        self._attr_is_on = state
        self.async_write_ha_state()

    @callback
    def _on_online(self, _online: bool) -> None:
        self._attr_is_on = self._hub.coil(self._number, self._channel)
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs) -> None:
        self._hub.write(self._number, self._channel, True)
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        self._hub.write(self._number, self._channel, False)
        self._attr_is_on = False
        self.async_write_ha_state()
