"""KinCony Bridge: placas KinCony ExxV3 por Modbus RTU com leitura rapida das teclas.

Configurada por YAML (chave `kincony_bridge:`). Cria:
  - uma luz por canal listado em `lights`
  - uma chave por canal listado em `switches`
  - uma entidade de evento por entrada ("Tecla 1.3")
e dispara no barramento do Home Assistant:
  - `kincony_button`  {id, controller, channel, type: press | long | double | release, duration}
  - `kincony_relay`   {id, controller, channel, state}  quando um rele muda sem ordem do Home Assistant
"""
from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv, discovery
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.typing import ConfigType

from .hub import LAYOUT_BITS, LAYOUT_REGISTERS, LAYOUT_WORD, LAYOUT_WORD_MSB, Board, Hub

_LOGGER = logging.getLogger(__name__)

DOMAIN = "kincony_bridge"
EVENT_BUTTON = "kincony_button"
EVENT_RELAY = "kincony_relay"

SIGNAL_COIL = "kincony_bridge_coil_{}_{}"
SIGNAL_ONLINE = "kincony_bridge_online_{}"
SIGNAL_BUTTON = "kincony_bridge_button_{}_{}"

CHANNEL_SCHEMA = vol.Schema(
    {
        vol.Required("channel"): vol.All(vol.Coerce(int), vol.Range(min=1, max=32)),
        vol.Required("name"): cv.string,
        vol.Optional("icon"): cv.icon,
    }
)

CONTROLLER_SCHEMA = vol.Schema(
    {
        vol.Required("number"): vol.All(vol.Coerce(int), vol.Range(min=1, max=99)),
        vol.Required("slave"): vol.All(vol.Coerce(int), vol.Range(min=1, max=247)),
        vol.Required("channels"): vol.All(vol.Coerce(int), vol.Range(min=1, max=32)),
        vol.Optional("lights", default=[]): vol.All(cv.ensure_list, [CHANNEL_SCHEMA]),
        vol.Optional("switches", default=[]): vol.All(cv.ensure_list, [CHANNEL_SCHEMA]),
    }
)

INPUTS_SCHEMA = vol.Schema(
    {
        vol.Optional("enabled", default=True): cv.boolean,
        vol.Optional("function", default=2): vol.In([1, 2, 3, 4]),
        vol.Optional("address", default=0): vol.All(vol.Coerce(int), vol.Range(min=0, max=65535)),
        vol.Optional("layout", default=LAYOUT_BITS): vol.In(
            [LAYOUT_BITS, LAYOUT_WORD, LAYOUT_WORD_MSB, LAYOUT_REGISTERS]
        ),
        vol.Optional("invert", default=False): cv.boolean,
    }
)

CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.Schema(
            {
                vol.Required("port"): cv.string,
                vol.Optional("baudrate", default=38400): cv.positive_int,
                vol.Optional("pause_ms", default=10): vol.All(vol.Coerce(int), vol.Range(min=0, max=500)),
                vol.Optional("timeout_ms", default=150): vol.All(vol.Coerce(int), vol.Range(min=30, max=3000)),
                vol.Optional("long_press_ms", default=800): vol.All(vol.Coerce(int), vol.Range(min=200, max=10000)),
                vol.Optional("double_press_ms", default=400): vol.All(vol.Coerce(int), vol.Range(min=100, max=2000)),
                vol.Optional("coil_poll_every", default=3): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
                vol.Optional("inputs", default={}): INPUTS_SCHEMA,
                vol.Required("controllers"): vol.All(cv.ensure_list, [CONTROLLER_SCHEMA]),
            }
        )
    },
    extra=vol.ALLOW_EXTRA,
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    conf = config[DOMAIN]
    inputs = conf["inputs"]
    if inputs["layout"] == LAYOUT_BITS and inputs["function"] not in (1, 2):
        _LOGGER.error("inputs: layout 'bits' pede function 1 ou 2")
        return False
    if inputs["layout"] != LAYOUT_BITS and inputs["function"] not in (3, 4):
        _LOGGER.error("inputs: layout '%s' pede function 3 ou 4", inputs["layout"])
        return False

    boards = [Board(c["number"], c["slave"], c["channels"]) for c in conf["controllers"]]
    loop = hass.loop

    def on_coil(number: int, channel: int, state: bool, local: bool) -> None:
        loop.call_soon_threadsafe(async_dispatcher_send, hass, SIGNAL_COIL.format(number, channel), state)
        if local:
            loop.call_soon_threadsafe(
                hass.bus.async_fire,
                EVENT_RELAY,
                {"id": f"{number}.{channel}", "controller": number, "channel": channel, "state": state},
            )

    def on_button(number: int, channel: int, kind: str, duration: float) -> None:
        data = {
            "id": f"{number}.{channel}",
            "controller": number,
            "channel": channel,
            "type": kind,
            "duration": round(duration, 2),
        }
        loop.call_soon_threadsafe(hass.bus.async_fire, EVENT_BUTTON, data)
        loop.call_soon_threadsafe(
            async_dispatcher_send, hass, SIGNAL_BUTTON.format(number, channel), kind, round(duration, 2)
        )

    def on_online(number: int, online: bool) -> None:
        loop.call_soon_threadsafe(async_dispatcher_send, hass, SIGNAL_ONLINE.format(number), online)

    hub = Hub(
        conf["port"],
        conf["baudrate"],
        boards,
        pause=conf["pause_ms"] / 1000,
        timeout=conf["timeout_ms"] / 1000,
        inputs_enabled=inputs["enabled"],
        input_function=inputs["function"],
        input_address=inputs["address"],
        input_layout=inputs["layout"],
        input_invert=inputs["invert"],
        long_press=conf["long_press_ms"] / 1000,
        double_press=conf["double_press_ms"] / 1000,
        coil_poll_every=conf["coil_poll_every"],
        on_coil=on_coil,
        on_button=on_button,
        on_online=on_online,
    )
    hass.data[DOMAIN] = {"hub": hub, "controllers": conf["controllers"], "inputs": inputs["enabled"]}

    for platform in (Platform.LIGHT, Platform.SWITCH, Platform.EVENT):
        hass.async_create_task(discovery.async_load_platform(hass, platform, DOMAIN, {}, config))

    hub.start()

    async def _stop(_event) -> None:
        hub.stop()
        await hass.async_add_executor_job(hub.join, 3)

    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, _stop)
    return True
