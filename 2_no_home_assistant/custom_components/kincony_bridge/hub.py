"""Laco serial rapido para as placas KinCony ExxV3 (Modbus RTU).

Este arquivo nao depende do Home Assistant: so do pyserial. Ele roda numa
thread propria, le as entradas e os reles de todas as placas varias vezes por
segundo e avisa, por funcoes de retorno, quando algo muda.
"""
from __future__ import annotations

import collections
import logging
import threading
import time

import serial

_LOGGER = logging.getLogger(__name__)

LAYOUT_BITS = "bits"            # funcao 01/02: uma entrada por endereco
LAYOUT_WORD = "word"            # funcao 03/04: registradores de 16 bits, entrada 1 = bit 0
LAYOUT_WORD_MSB = "word_msb"    # funcao 03/04: registradores de 16 bits, entrada 1 = bit 15
LAYOUT_REGISTERS = "registers"  # funcao 03/04: um registrador por entrada (diferente de zero = ativa)


def crc16(data: bytes) -> bytes:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return bytes([crc & 0xFF, crc >> 8])


class Board:
    """Uma placa no barramento."""

    def __init__(self, number: int, slave: int, channels: int) -> None:
        self.number = number
        self.slave = slave
        self.channels = channels
        self.coils: list[int] | None = None
        self.inputs: list[int] | None = None
        self.online = False
        self.fails = 0
        self.next_try = 0.0
        self.dirty = True
        self.inputs_ok = True
        # estado das teclas
        self.t_down = [0.0] * channels
        self.t_last_press = [0.0] * channels
        self.long_fired = [False] * channels


class Hub(threading.Thread):
    """Dono da porta serial. Uma unica thread fala com todas as placas."""

    def __init__(
        self,
        port: str,
        baudrate: int,
        boards: list[Board],
        *,
        pause: float = 0.010,
        timeout: float = 0.15,
        inputs_enabled: bool = True,
        input_function: int = 2,
        input_address: int = 0,
        input_layout: str = LAYOUT_BITS,
        input_invert: bool = False,
        long_press: float = 0.8,
        double_press: float = 0.4,
        coil_poll_every: int = 3,
        on_coil=None,
        on_button=None,
        on_online=None,
    ) -> None:
        super().__init__(name="kincony_bridge", daemon=True)
        self.port = port
        self.baudrate = baudrate
        self.boards = boards
        self.by_number = {b.number: b for b in boards}
        self.pause = pause
        self.timeout = timeout
        self.inputs_enabled = inputs_enabled
        self.input_function = input_function
        self.input_address = input_address
        self.input_layout = input_layout
        self.input_invert = input_invert
        self.long_press = long_press
        self.double_press = double_press
        self.coil_poll_every = max(1, coil_poll_every)
        self.on_coil = on_coil or (lambda *a: None)
        self.on_button = on_button or (lambda *a: None)
        self.on_online = on_online or (lambda *a: None)
        self._writes: collections.deque = collections.deque()
        self._expect: dict[tuple[int, int], tuple[int, float]] = {}
        self._stop = threading.Event()
        self._ser: serial.Serial | None = None
        self.cycle_time = 0.0

    # ------------------------------------------------------------------ API
    def write(self, number: int, channel: int, state: bool) -> None:
        """Pede para ligar ou desligar um rele (pode ser chamado de qualquer thread)."""
        self._writes.append((number, channel, 1 if state else 0))

    def coil(self, number: int, channel: int) -> bool | None:
        b = self.by_number.get(number)
        if b is None or b.coils is None:
            return None
        return bool(b.coils[channel - 1])

    def is_online(self, number: int) -> bool:
        b = self.by_number.get(number)
        return bool(b and b.online)

    def stop(self) -> None:
        self._stop.set()

    # ------------------------------------------------------------ transporte
    def _open(self) -> bool:
        try:
            self._ser = serial.Serial(
                self.port, self.baudrate, bytesize=8, parity="N", stopbits=1, timeout=self.timeout
            )
            _LOGGER.info("Porta %s aberta a %s bps", self.port, self.baudrate)
            return True
        except (serial.SerialException, OSError) as err:
            _LOGGER.error("Nao consegui abrir a porta %s: %s", self.port, err)
            self._ser = None
            return False

    def _close(self) -> None:
        if self._ser is not None:
            try:
                self._ser.close()
            except Exception:  # noqa: BLE001
                pass
        self._ser = None

    def _xfer(self, slave: int, function: int, body: bytes, n_resp: int) -> bytes | None:
        """Envia um quadro. Devolve o miolo da resposta, None (sem resposta) ou False (a placa recusou)."""
        ser = self._ser
        frame = bytes([slave, function]) + body
        frame += crc16(frame)
        ser.reset_input_buffer()
        ser.write(frame)
        ser.flush()
        resp = ser.read(5)
        if len(resp) == 5 and not resp[1] & 0x80 and n_resp > 5:
            resp += ser.read(n_resp - 5)
        time.sleep(self.pause)
        if len(resp) < 5 or resp[0] != slave:
            return None
        if resp[1] & 0x80:
            _LOGGER.debug("Placa %s recusou a funcao %s (erro %s)", slave, function, resp[2])
            return False
        if len(resp) != n_resp or crc16(resp[:-2]) != resp[-2:]:
            return None
        return resp[2:-2]

    def _read_bits(self, slave: int, function: int, start: int, count: int) -> list[int] | None:
        nbytes = (count + 7) // 8
        body = bytes([start >> 8, start & 0xFF, count >> 8, count & 0xFF])
        r = self._xfer(slave, function, body, 5 + nbytes)
        if not r:
            return r
        data = r[1:]
        return [(data[i // 8] >> (i % 8)) & 1 for i in range(count)]

    def _read_words(self, slave: int, function: int, start: int, count: int) -> list[int] | None:
        body = bytes([start >> 8, start & 0xFF, count >> 8, count & 0xFF])
        r = self._xfer(slave, function, body, 5 + 2 * count)
        if not r:
            return r
        data = r[1:]
        return [data[2 * i] << 8 | data[2 * i + 1] for i in range(count)]

    def _write_coil(self, slave: int, channel: int, state: int) -> bool:
        addr = channel - 1
        body = bytes([addr >> 8, addr & 0xFF, 0xFF if state else 0x00, 0x00])
        return bool(self._xfer(slave, 5, body, 8))

    # ---------------------------------------------------------------- leitura
    def _read_inputs(self, b: Board):
        """Lista de 0/1 por entrada, None (sem resposta) ou False (a placa recusou a leitura)."""
        n = b.channels
        if self.input_layout == LAYOUT_BITS:
            bits = self._read_bits(b.slave, self.input_function, self.input_address, n)
        elif self.input_layout in (LAYOUT_WORD, LAYOUT_WORD_MSB):
            words = self._read_words(b.slave, self.input_function, self.input_address, (n + 15) // 16)
            if not words:
                return words
            if self.input_layout == LAYOUT_WORD:
                bits = [(words[i // 16] >> (i % 16)) & 1 for i in range(n)]
            else:
                bits = [(words[i // 16] >> (15 - i % 16)) & 1 for i in range(n)]
        else:
            words = self._read_words(b.slave, self.input_function, self.input_address, n)
            bits = words if not words else [1 if w else 0 for w in words]
        if bits and self.input_invert:
            bits = [1 - x for x in bits]
        return bits

    def _set_online(self, b: Board, ok: bool) -> None:
        if ok:
            b.fails = 0
            if not b.online:
                b.online = True
                _LOGGER.info("Controladora %s (ID %s) respondendo", b.number, b.slave)
                self.on_online(b.number, True)
            return
        b.fails += 1
        if b.fails >= 3:
            b.next_try = time.monotonic() + 2.0
            if b.online:
                b.online = False
                b.inputs = None
                _LOGGER.warning("Controladora %s (ID %s) parou de responder", b.number, b.slave)
                self.on_online(b.number, False)

    def _poll_coils(self, b: Board) -> None:
        bits = self._read_bits(b.slave, 1, 0, b.channels)
        self._set_online(b, bool(bits))
        if not bits:
            return
        b.dirty = False
        old = b.coils
        b.coils = bits
        now = time.monotonic()
        for i, v in enumerate(bits):
            if old is None:
                self.on_coil(b.number, i + 1, bool(v), False)
            elif old[i] != v:
                exp = self._expect.get((b.number, i + 1))
                local = not (exp and exp[0] == v and now - exp[1] < 1.5)
                self.on_coil(b.number, i + 1, bool(v), local)

    def _poll_inputs(self, b: Board) -> None:
        bits = self._read_inputs(b)
        if bits is False:
            b.inputs_ok = False
            _LOGGER.error(
                "Controladora %s (ID %s) recusou a leitura das entradas (funcao %s, endereco %s). "
                "As teclas dela nao vao gerar eventos; confira o bloco 'inputs' com o comando "
                "'entradas' do kincony_teste.py",
                b.number, b.slave, self.input_function, self.input_address,
            )
            return
        if bits is None:
            self._set_online(b, False)
            return
        now = time.monotonic()
        old = b.inputs
        b.inputs = bits
        for i, v in enumerate(bits):
            ch = i + 1
            if old is None:
                # primeira leitura: so guarda o estado, sem disparar nada
                b.long_fired[i] = bool(v)
                b.t_down[i] = now
                continue
            if v and not old[i]:
                b.t_down[i] = now
                b.long_fired[i] = False
                self.on_button(b.number, ch, "press", 0.0)
                if now - b.t_last_press[i] <= self.double_press:
                    self.on_button(b.number, ch, "double", 0.0)
                    b.t_last_press[i] = 0.0
                else:
                    b.t_last_press[i] = now
            elif v and not b.long_fired[i] and now - b.t_down[i] >= self.long_press:
                b.long_fired[i] = True
                self.on_button(b.number, ch, "long", now - b.t_down[i])
            elif not v and old[i]:
                self.on_button(b.number, ch, "release", now - b.t_down[i])

    def _drain_writes(self) -> None:
        while self._writes:
            number, channel, state = self._writes.popleft()
            b = self.by_number.get(number)
            if b is None or not 1 <= channel <= b.channels:
                continue
            self._expect[(number, channel)] = (state, time.monotonic())
            ok = self._write_coil(b.slave, channel, state) or self._write_coil(b.slave, channel, state)
            if ok:
                if b.coils is not None and b.coils[channel - 1] != state:
                    b.coils[channel - 1] = state
                    self.on_coil(number, channel, bool(state), False)
            else:
                _LOGGER.warning("Controladora %s nao confirmou o rele %s", number, channel)
            b.dirty = True

    # ------------------------------------------------------------------ laco
    def run(self) -> None:
        cycle = 0
        while not self._stop.is_set():
            if self._ser is None and not self._open():
                self._stop.wait(5.0)
                continue
            t0 = time.monotonic()
            try:
                for b in self.boards:
                    self._drain_writes()
                    if not b.online and time.monotonic() < b.next_try:
                        continue
                    if b.online and self.inputs_enabled and b.inputs_ok:
                        self._poll_inputs(b)
                        self._drain_writes()
                        if not b.online:
                            continue
                    if not b.online or b.dirty or cycle % self.coil_poll_every == 0:
                        self._poll_coils(b)
            except (serial.SerialException, OSError) as err:
                _LOGGER.error("Erro na porta serial (%s); tento reabrir em 5 s", err)
                self._close()
                for b in self.boards:
                    if b.online:
                        b.online = False
                        b.inputs = None
                        self.on_online(b.number, False)
                self._stop.wait(5.0)
                continue
            cycle += 1
            self.cycle_time = time.monotonic() - t0
            if not any(b.online for b in self.boards):
                self._stop.wait(0.5)
        self._close()
