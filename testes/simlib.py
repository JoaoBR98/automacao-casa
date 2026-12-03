import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
HA = str(ROOT / '2_no_home_assistant')
"""Placas KinCony simuladas num pty (so para teste)."""
import os, pty, sys, threading, time, tty
sys.path.insert(0, HA + '/custom_components/kincony_bridge')

def crc16(data):
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return bytes([crc & 0xFF, crc >> 8])

def pack(bits):
    out = bytearray((len(bits) + 7) // 8)
    for i, b in enumerate(bits):
        if b: out[i // 8] |= 1 << (i % 8)
    return bytes(out)

class Sim(threading.Thread):
    """inputs_mode: 'fc02' | 'fc03word' (registrador 0x10) | 'coils_after' (FC01 a partir do 32) | 'none'
       local: None | 'toggle' | 'follow'  (a placa age sozinha no rele quando a entrada muda)"""
    def __init__(self, slaves=None, inputs_mode='fc02', local=None, delay=0.003):
        super().__init__(daemon=True)
        self.m, s = pty.openpty(); tty.setraw(self.m); tty.setraw(s)
        self.path = os.ttyname(s)
        self.slaves = {u: {'n': n, 'coils': [0] * n, 'inp': [0] * n} for u, n in (slaves or {11: 16, 14: 8}).items()}
        self.inputs_mode, self.local, self.delay = inputs_mode, local, delay
        self.frames = 0; self.dead = set(); self.log = []
    def set_input(self, u, ch, v):
        sl = self.slaves[u]; old = sl['inp'][ch - 1]; sl['inp'][ch - 1] = v
        if self.local == 'toggle' and v and not old: sl['coils'][ch - 1] ^= 1
        if self.local == 'follow': sl['coils'][ch - 1] = v
    def press(self, u, ch, dur):
        self.set_input(u, ch, 1)
        threading.Timer(dur, self.set_input, (u, ch, 0)).start()
    def run(self):
        buf = b''
        while True:
            buf += os.read(self.m, 256)
            while len(buf) >= 8:
                fr, buf = buf[:8], buf[8:]
                if crc16(fr[:6]) != fr[6:8]: buf = b''; break
                self.frames += 1
                u, fc = fr[0], fr[1]
                if u not in self.slaves or u in self.dead: continue
                sl = self.slaves[u]; addr = fr[2] << 8 | fr[3]; val = fr[4] << 8 | fr[5]
                time.sleep(self.delay)
                def send(body, u=u):
                    r = bytes([u]) + body; os.write(self.m, r + crc16(r))
                def exc(code): send(bytes([fc | 0x80, code]))
                n = sl['n']
                if fc == 1:
                    space = sl['coils'] + ([0] * (32 - n) + sl['inp'] if self.inputs_mode == 'coils_after' else [])
                    if addr + val > len(space) or val == 0: exc(2); continue
                    d = pack(space[addr:addr + val]); send(bytes([fc, len(d)]) + d)
                elif fc == 2:
                    if self.inputs_mode != 'fc02': exc(1); continue
                    if addr + val > n or val == 0: exc(2); continue
                    d = pack(sl['inp'][addr:addr + val]); send(bytes([fc, len(d)]) + d)
                elif fc in (3, 4):
                    if self.inputs_mode != 'fc03word' or fc != 3: exc(1); continue
                    regs = {2: 38400 // 100, 0x10: int.from_bytes(pack(sl['inp'] + [0] * (16 - n))[:2], 'little')}
                    if any(a not in regs for a in range(addr, addr + val)): exc(2); continue
                    send(bytes([fc, 2 * val]) + b''.join(regs[a].to_bytes(2, 'big') for a in range(addr, addr + val)))
                elif fc == 5:
                    if addr >= n: exc(2); continue
                    sl['coils'][addr] = 1 if val == 0xFF00 else 0
                    self.log.append((time.monotonic(), u, addr + 1, sl['coils'][addr])); send(fr[1:6])
                else:
                    exc(1)
