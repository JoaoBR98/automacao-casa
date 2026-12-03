import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
HA = str(ROOT / '2_no_home_assistant')
import subprocess, sys, threading, time
sys.path.insert(0, str(ROOT / 'testes'))
from simlib import Sim
def caso(titulo, mode, local, apertar=True, slave=11):
    sim = Sim(inputs_mode=mode, local=local); sim.start()
    p = subprocess.Popen([sys.executable, '-u', str(ROOT / '1_no_macbook' / 'kincony_teste.py'), '--porta', sim.path, 'entradas', str(slave)],
                         stdout=subprocess.PIPE, text=True)
    out = []
    for line in p.stdout:
        out.append(line)
        if 'ENTRADA' in line and apertar:
            ch = 1 if 'ENTRADA 1' in line else 2
            threading.Timer(0.4, sim.press, (slave, ch, 2.5)).start()
    p.wait()
    txt = ''.join(out); i = txt.find('VEREDITO')
    print(f"##### {titulo}\n" + txt[txt.find('O QUE A PLACA'):].strip() if '--full' in sys.argv else f"##### {titulo}\n" + txt[i+9:].strip().lstrip('=').strip(), '\n')
caso('entradas pela funcao 02, placa nao age sozinha', 'fc02', None)
caso('entradas num registrador (funcao 03, end. 16)', 'fc03word', None, slave=14)
caso('entradas pela funcao 01 a partir do endereco 32', 'coils_after', None)
caso('funcao 02 + placa alterna sozinha', 'fc02', 'toggle')
caso('sem leitura, placa alterna sozinha', 'none', 'toggle')
caso('sem leitura, rele segue a entrada', 'none', 'follow')
