import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
HA = str(ROOT / '2_no_home_assistant')
import sys, time
sys.path.insert(0, str(ROOT / 'testes')); sys.path.insert(0, HA + '/custom_components/kincony_bridge')
from simlib import Sim
from hub import Hub, Board
def run(mode, **inp):
    sim = Sim(inputs_mode=mode); sim.start()
    ev, coils, onl = [], [], []
    hub = Hub(sim.path, 38400, [Board(1, 11, 16), Board(4, 14, 8)], pause=0.010,
              on_coil=lambda *a: coils.append(a), on_button=lambda *a: ev.append(a[:3]), on_online=lambda *a: onl.append(a), **inp)
    hub.start(); time.sleep(0.6)
    assert onl == [(1, True), (4, True)], onl
    assert len(coils) == 24 and not any(c[3] for c in coils)   # baseline, nada local
    coils.clear()
    print(f"[{mode}] ciclo completo das 2 placas: {hub.cycle_time*1000:.0f} ms")
    sim.press(11, 3, 0.12); time.sleep(0.4)                      # toque curto
    sim.press(14, 8, 1.2); time.sleep(1.5)                       # toque longo
    sim.press(11, 5, 0.1); time.sleep(0.25); sim.press(11, 5, 0.1); time.sleep(0.4)   # duplo
    print('  eventos:', ev)
    assert ev == [(1,3,'press'),(1,3,'release'),(4,8,'press'),(4,8,'long'),(4,8,'release'),
                  (1,5,'press'),(1,5,'release'),(1,5,'press'),(1,5,'double'),(1,5,'release')], ev
    hub.write(1, 2, True); hub.write(4, 1, True); time.sleep(0.3)
    assert sim.slaves[11]['coils'][1] == 1 and sim.slaves[14]['coils'][0] == 1
    assert (1,2,True,False) in coils and (4,1,True,False) in coils, coils
    coils.clear(); sim.slaves[11]['coils'][6] = 1; time.sleep(0.4)   # rele mudou sozinho (botao da placa)
    assert coils == [(1,7,True,True)], coils
    onl.clear(); sim.dead.add(14); time.sleep(1.2); assert onl == [(4, False)], onl
    ev.clear(); sim.press(11, 1, 0.12); time.sleep(0.5); assert ev[0] == (1,1,'press'), ev   # a outra placa segue viva
    sim.dead.clear(); time.sleep(2.6); assert onl[-1] == (4, True), onl
    hub.stop(); hub.join(2); print('  ok')
run('fc02')
run('fc03word', input_function=3, input_address=0x10, input_layout='word')
run('coils_after', input_function=1, input_address=32, input_layout='bits')
# toques muito curtos: quantos se perdem?
sim = Sim(); sim.start(); ev = []
hub = Hub(sim.path, 38400, [Board(1, 11, 16), Board(4, 14, 8)], on_button=lambda *a: ev.append(a[:3])); hub.start(); time.sleep(0.5)
for dur in (0.03, 0.05, 0.08, 0.12):
    ev.clear()
    for i in range(20): sim.press(11, 1, dur); time.sleep(dur + 0.11)
    print(f"toque de {int(dur*1000)} ms: {sum(1 for e in ev if e[2]=='press')}/20 detectados")
hub.stop()
