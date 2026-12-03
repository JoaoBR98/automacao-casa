import sys, pathlib, os
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
os.chdir(pathlib.Path(__file__).resolve().parents[1])
from mapa import *
from slugify import slugify
import yaml

def eid(nome): return "light." + slugify(nome, separator="_")

# ---------------- modbus.yaml ----------------
L = []
L += ["# modbus.yaml - iluminacao pelas KinCony (controladora 1 = E16v3, controladora 4 = E8v3)",
"# Chamado pelo configuration.yaml com a linha:   modbus: !include modbus.yaml",
"#",
"# ANTES DE USAR, troque 3 coisas:",
"#  1) 'port': o caminho do seu adaptador USB-RS485",
"#     (Configuracoes > Sistema > Hardware > Todo o hardware, procure por ttyUSB e copie o /dev/serial/by-id/...)",
"#  2) 'slave: 11' = ID Modbus da controladora 1 (16 canais)",
"#  3) 'slave: 14' = ID Modbus da controladora 4 (8 canais)",
"#     Os IDs reais saem do 'scan' do kincony_teste.py. Se forem outros, troque todos de uma vez",
"#     (localizar e substituir 'slave: 11' e 'slave: 14').",
"#",
"# address = canal - 1  (canal 1 = address 0)",
"",
"- name: kincony",
"  type: serial",
"  port: /dev/serial/by-id/COLE_AQUI_O_CAMINHO_DO_ADAPTADOR",
"  baudrate: 38400",
"  bytesize: 8",
"  method: rtu",
"  parity: N",
"  stopbits: 1",
"  timeout: 1",
"  message_wait_milliseconds: 50",
"  lights:"]
atual = None
for ctrl, canal, circ, amb, nome, desc, contato in CANAIS:
    if nome is None or contato != "NO":
        continue
    if ctrl != atual:
        atual = ctrl
        L += ["", f"    # ===== Controladora {ctrl} ({'E16v3, 16 canais' if ctrl==1 else 'E8v3, 8 canais'}) ====="]
    L += [f"    # {ctrl}.{canal} | circuito {circ} | {desc}",
          f"    - name: \"{nome}\"",
          f"      unique_id: kincony_{ctrl}_{canal:02d}",
          f"      slave: {SLAVE[ctrl]}",
          f"      address: {canal-1}",
          "      write_type: coil",
          "      scan_interval: 2",
          "      verify:"]
L += ["",
"  # 1.15 (circuito 5d, armarios da suite) fica FORA do Home Assistant por enquanto:",
"  # ele esta no contato NC, entao tem energia sempre que o rele esta desligado.",
"",
"  switches:",
"    # 1.16 | contator geral KG, bobina pelo COM e NC do rele 16",
"    # LIGADO aqui = rele energizado = KG aberto = CASA INTEIRA SEM ENERGIA (menos a automacao)",
"    - name: \"Desliga geral\"",
"      unique_id: kincony_1_16_kg",
f"      slave: {SLAVE[1]}",
"      address: 15",
"      write_type: coil",
"      scan_interval: 5",
"      verify:",
""]
open('2_no_home_assistant/modbus.yaml','w').write("\n".join(L))

# ---------------- packages/iluminacao.yaml ----------------
by_amb = {}
for ctrl, canal, circ, amb, nome, desc, contato in CANAIS:
    if nome and contato == "NO":
        by_amb.setdefault(amb, []).append(eid(nome))
social = [a for a in ("Hall de entrada","Sala de estar","Sala de jantar","Cozinha","Sacada")]
P = ["# packages/iluminacao.yaml - grupos, cenas e botoes prontos",
"# Entra sozinho se o configuration.yaml tiver:",
"#   homeassistant:",
"#     packages: !include_dir_named packages",
"",
"light:"]
def grupo(nome, uid, ents):
    out = ["  - platform: group", f"    name: \"{nome}\"", f"    unique_id: {uid}", "    entities:"]
    out += [f"      - {e}" for e in ents]
    return out
GR = [("Sala de estar (todas)", "grupo_sala_estar", by_amb["Sala de estar"]),
      ("Sala de jantar (todas)", "grupo_sala_jantar", by_amb["Sala de jantar"]),
      ("Cozinha (todas)", "grupo_cozinha", by_amb["Cozinha"]),
      ("Lavanderia (todas)", "grupo_lavanderia", by_amb["Lavanderia"]),
      ("Suíte (todas)", "grupo_suite", by_amb["Suíte principal"]),
      ("Banho suíte (todas)", "grupo_banho_suite", by_amb["Banho suíte"]),
      ("Área social (todas)", "grupo_area_social", sum((by_amb[a] for a in social), [])),
      ("Casa inteira", "grupo_casa_inteira", sum(by_amb.values(), []))]
for g in GR:
    P += grupo(*g); P.append("")
e = {c[2]: eid(c[4]) for c in CANAIS if c[4]}
P += ["script:",
"  apagar_tudo:",
"    alias: \"Apagar tudo\"",
"    icon: mdi:lightbulb-off",
"    sequence:",
"      - action: light.turn_off",
"        target:",
"          entity_id: light.casa_inteira",
"",
"  apagar_area_social:",
"    alias: \"Apagar área social\"",
"    icon: mdi:sofa",
"    sequence:",
"      - action: light.turn_off",
"        target:",
"          entity_id: light.area_social_todas",
"",
"  boa_noite:",
"    alias: \"Boa noite\"",
"    icon: mdi:weather-night",
"    sequence:",
"      - action: light.turn_off",
"        target:",
"          entity_id:",
"            - light.area_social_todas",
"            - light.lavabo",
"            - light.lavanderia_todas",
"            - light.banho_suite_todas",
f"            - {e['5a']}",
f"            - {e['5b']}",
f"            - {e['5c']}",
"      - action: light.turn_on",
"        target:",
"          entity_id:",
f"            - {e['5e']}",
f"            - {e['5f']}",
"",
"scene:",
"  - name: \"Jantar\"",
"    icon: mdi:silverware-fork-knife",
"    entities:",
f"      {e['1d']}: \"on\"",
f"      {e['1f']}: \"on\"",
f"      {e['1e']}: \"off\"",
f"      {e['1b']}: \"off\"",
f"      {e['1j']}: \"on\"",
"",
"  - name: \"TV\"",
"    icon: mdi:television",
"    entities:",
f"      {e['1c']}: \"on\"",
f"      {e['1j']}: \"on\"",
f"      {e['1b']}: \"off\"",
f"      {e['1d']}: \"off\"",
f"      {e['1e']}: \"off\"",
f"      {e['1g']}: \"off\"",
""]
open('2_no_home_assistant/packages/iluminacao.yaml','w').write("\n".join(P))



# ---------- validação ----------
class L2(yaml.SafeLoader): pass
L2.add_constructor('!include', lambda l,n: 'INC:'+n.value)
L2.add_constructor('!include_dir_named', lambda l,n: 'INCDIR:'+n.value)
m = yaml.load(open('2_no_home_assistant/modbus.yaml'), L2)
p = yaml.load(open('2_no_home_assistant/packages/iluminacao.yaml'), L2)
lights = m[0]['lights']
print('lights', len(lights))
ids = [eid(l['name']) for l in lights]
assert len(set(ids)) == len(ids)
assert len({(l['slave'], l['address']) for l in lights}) == len(lights)
assert len({l['unique_id'] for l in lights}) == len(lights)
for l in lights:
    assert l['verify'] is None and l['write_type']=='coil'
    ctrl = {11:1,14:4}[l['slave']]
    row = [x for x in CANAIS if x[0]==ctrl and x[1]==l['address']+1][0]
    assert row[4]==l['name'], (row, l)
groups = {eid(g['name']) for g in p['light']}
known = set(ids) | groups
def walk(o):
    if isinstance(o, dict):
        for k,v in o.items():
            if isinstance(k,str) and k.startswith('light.'): yield k
            yield from walk(v)
    elif isinstance(o, list):
        for v in o: yield from walk(v)
    elif isinstance(o, str) and o.startswith('light.'): yield o
refs = set(walk(p))
print('refs', len(refs), 'unknown:', refs - known)
print('groups', sorted(groups))
