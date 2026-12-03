import sys, pathlib, os
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
os.chdir(pathlib.Path(__file__).resolve().parents[1])
from mapa import *
from slugify import slugify
import yaml
def eid(nome): return "light." + slugify(nome, separator="_")

K = ["# kincony.yaml - integracao KinCony Bridge (leitura rapida das teclas + reles)",
"# Chamado pelo configuration.yaml com a linha:   kincony_bridge: !include kincony.yaml",
"#",
"# TROQUE NO DIA:",
"#  1) port   = caminho do adaptador USB-RS485",
"#              (Configuracoes > Sistema > Hardware > Todo o hardware, procure por tty)",
"#  2) slave  = ID Modbus de cada placa (sai do comando 'scan' do kincony_teste.py)",
"#  3) inputs = como a placa entrega as entradas (sai do comando 'entradas' do kincony_teste.py,",
"#              que imprime este bloco pronto para colar)",
"",
"port: /dev/serial/by-id/COLE_AQUI_O_CAMINHO_DO_ADAPTADOR",
"baudrate: 38400",
"pause_ms: 10          # silencio entre mensagens; suba para 20 ou 30 se houver falhas",
"long_press_ms: 800    # a partir de quanto tempo segurando vira toque longo",
"double_press_ms: 400  # intervalo maximo entre dois toques para valer como duplo",
"",
"inputs:",
"  enabled: true",
"  function: 2",
"  address: 0",
"  layout: bits",
"  invert: false",
"",
"controllers:"]
for ctrl in (1, 4):
    n = 16 if ctrl == 1 else 8
    K += [f"  # ===== Controladora {ctrl} ({'E16v3, 16 canais' if ctrl==1 else 'E8v3, 8 canais'}) =====",
          f"  - number: {ctrl}", f"    slave: {SLAVE[ctrl]}", f"    channels: {n}", "    lights:"]
    for c, canal, circ, amb, nome, desc, contato in CANAIS:
        if c != ctrl or nome is None or contato != "NO": continue
        K += [f"      - {{channel: {canal}, name: \"{nome}\"}}".ljust(58) + f"# {ctrl}.{canal} | {circ} | {desc}"]
    if ctrl == 1:
        K += ["    # 1.15 (5d, armarios da suite) fica no contato NC e fora do Home Assistant",
              "    switches:",
              "      # 1.16 = contator geral. LIGADA = rele energizado = CASA INTEIRA SEM ENERGIA (menos a automacao)",
              "      - {channel: 16, name: \"Desliga geral\", icon: \"mdi:power-plug-off\"}"]
    K.append("")
open('2_no_home_assistant/kincony.yaml','w').write("\n".join(K))

# ---- packages/pulsadores.yaml
canal = {c[2]: f"{c[0]}.{c[1]}" for c in CANAIS}
P = ["# packages/pulsadores.yaml - o que cada tecla faz",
"#",
"# Cada toque numa tecla chega ao Home Assistant como evento 'kincony_button' com:",
"#   id   = controladora.canal da entrada onde a tecla esta ligada (ex.: \"1.3\")",
"#   type = press (apertou, imediato) | long (segurou) | double (dois toques) | release (soltou)",
"#",
"# A automacao abaixo faz o basico: um toque alterna a luz do mesmo canal.",
"# Para mudar o que uma tecla faz, troque a entidade na linha dela.",
"# Para uma tecla nao fazer nada aqui (porque voce criou outra automacao para ela), apague a linha.",
"",
"automation:",
"  - id: kincony_pulsadores_toque",
"    alias: \"Pulsadores: toque alterna a luz\"",
"    mode: parallel",
"    max: 30",
"    triggers:",
"      - trigger: event",
"        event_type: kincony_button",
"        event_data:",
"          type: press",
"    variables:",
"      mapa:"]
for c, cn, circ, amb, nome, desc, contato in CANAIS:
    if nome and contato == "NO":
        P.append(f"        \"{c}.{cn}\": {eid(nome)}".ljust(52) + f"# circuito {circ}")
P += ["      alvo: \"{{ mapa.get(trigger.event.data.id, '') }}\"",
"    conditions:",
"      - condition: template",
"        value_template: \"{{ alvo != '' }}\"",
"    actions:",
"      - action: light.toggle",
"        target:",
"          entity_id: \"{{ alvo }}\"",
"",
"  # Exemplo pronto: segurar qualquer tecla da suite por 0,8 s apaga a suite inteira.",
"  - id: kincony_suite_toque_longo",
"    alias: \"Pulsadores: toque longo na suíte apaga a suíte\"",
"    mode: single",
"    triggers:",
"      - trigger: event",
"        event_type: kincony_button",
"        event_data:",
"          type: long",
"          controller: 4",
"    conditions:",
"      - condition: template",
"        value_template: \"{{ trigger.event.data.channel <= 5 }}\"",
"    actions:",
"      - action: light.turn_off",
"        target:",
"          entity_id: light.suite_todas",
""]
open('2_no_home_assistant/packages/pulsadores.yaml','w').write("\n".join(P))

open('2_no_home_assistant/configuration_adicionar.yaml','w').write("""# Cole estas linhas no fim do configuration.yaml do Home Assistant.
# Se ja existir um bloco 'homeassistant:', acrescente so a linha 'packages:' dentro dele.

homeassistant:
  packages: !include_dir_named packages

kincony_bridge: !include kincony.yaml

# PLANO B (so se a integracao KinCony Bridge nao carregar):
# apague a linha 'kincony_bridge:' acima e use esta no lugar. As luzes funcionam
# pelo aplicativo, sem os eventos das teclas.
# modbus: !include modbus.yaml
""")
class L2(yaml.SafeLoader): pass
L2.add_constructor('!include', lambda l,n: 'INC:'+n.value)
L2.add_constructor('!include_dir_named', lambda l,n: 'INCDIR:'+n.value)
k = yaml.load(open('2_no_home_assistant/kincony.yaml'), L2); p = yaml.load(open('2_no_home_assistant/packages/pulsadores.yaml'), L2)
print(sum(len(c['lights']) for c in k['controllers']), 'luzes;', k['controllers'][0]['switches'])
print(len(p['automation'][0]['variables']['mapa']), 'teclas mapeadas')
