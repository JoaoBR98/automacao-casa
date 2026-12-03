import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
HA = str(ROOT / '2_no_home_assistant')
import asyncio, sys, time, os, logging
sys.path.insert(0, str(ROOT / 'testes'))
from simlib import Sim
import shutil, tempfile
CFG = tempfile.mkdtemp(prefix='hacfg_')
shutil.copytree(HA + '/custom_components', CFG + '/custom_components')
shutil.copytree(HA + '/packages', CFG + '/packages')
sim = Sim(); sim.start()
src = open(HA + '/kincony.yaml').read().replace('/dev/serial/by-id/COLE_AQUI_O_CAMINHO_DO_ADAPTADOR', sim.path)
open(CFG + '/kincony.yaml', 'w').write(src)
extra = open(HA + '/configuration_adicionar.yaml').read()
open(CFG + '/configuration.yaml', 'w').write("""
automation: !include automations.yaml
script: !include scripts.yaml
scene: !include scenes.yaml
logger:
  default: warning
  logs:
    custom_components.kincony_bridge: info
""" + extra)
for f in ('automations.yaml', 'scripts.yaml', 'scenes.yaml'): open(f'{CFG}/{f}', 'w').write('[]\n' if f != 'scripts.yaml' else '{}\n')

from homeassistant import bootstrap, runner
async def main():
    rc = runner.RuntimeConfig(config_dir=CFG, skip_pip=True, safe_mode=False, recovery_mode=False)
    hass = await bootstrap.async_setup_hass(rc)
    assert hass is not None
    await hass.async_start(); await hass.async_block_till_done()
    await asyncio.sleep(1.5)
    st = lambda e: hass.states.get(e).state if hass.states.get(e) else None
    ents = sorted(s.entity_id for s in hass.states.async_all())
    lights = [e for e in ents if e.startswith('light.')]; events = [e for e in ents if e.startswith('event.tecla_')]
    print('luzes+grupos:', len(lights), '| teclas:', len(events), '| chaves:', [e for e in ents if e.startswith('switch.')])
    print('automacoes:', [(e, st(e)) for e in ents if e.startswith('automation.')])
    print('cenas/scripts:', [e for e in ents if e.startswith(('scene.', 'script.'))])
    assert len(lights) == 30 and len(events) == 24, (len(lights), len(events))
    assert st('light.hall_entrada') == 'off' and st('switch.desliga_geral') == 'off' and st('light.casa_inteira') == 'off'
    got = []
    hass.bus.async_listen('kincony_button', lambda e: got.append(dict(e.data)))
    rel = []
    hass.bus.async_listen('kincony_relay', lambda e: rel.append(dict(e.data)))
    # 1) toque na tecla 1.3 -> automacao alterna Sala - Painel TV
    t0 = time.monotonic(); sim.press(11, 3, 0.15)
    for _ in range(100):
        await asyncio.sleep(0.01)
        if sim.slaves[11]['coils'][2]: break
    print(f"toque 1.3 -> rele 3 ligado em {(time.monotonic()-t0)*1000:.0f} ms; estado HA:", st('light.sala_painel_tv'))
    await asyncio.sleep(0.4)
    assert sim.slaves[11]['coils'][2] == 1 and st('light.sala_painel_tv') == 'on'
    assert [g['type'] for g in got] == ['press', 'release'] and got[0]['id'] == '1.3', got
    print('  evento:', got[0], '| entidade:', st('event.tecla_1_3')[:19], hass.states.get('event.tecla_1_3').attributes.get('event_type'))
    sim.press(11, 3, 0.15); await asyncio.sleep(0.5)
    assert sim.slaves[11]['coils'][2] == 0 and st('light.sala_painel_tv') == 'off'
    # 2) tecla da controladora 4
    sim.press(14, 4, 0.15); await asyncio.sleep(0.5)
    assert sim.slaves[14]['coils'][3] == 1 and st('light.suite_arandela_janela') == 'on'
    # 3) toque longo na suite apaga a suite
    sim.press(14, 1, 1.1); await asyncio.sleep(0.5)
    assert st('light.suite_perfil_teto') == 'on'
    await asyncio.sleep(1.0)
    assert st('light.suite_todas') == 'off' and sum(sim.slaves[14]['coils'][:5]) == 0, sim.slaves[14]['coils']
    # 4) tecla 1.16 (retorno do KG) e 1.15 nao fazem nada
    n = len(sim.log); sim.press(11, 16, 0.15); sim.press(11, 15, 0.15); await asyncio.sleep(0.5)
    assert len(sim.log) == n and sim.slaves[11]['coils'][15] == 0
    # 5) comando pelo aplicativo, cena, script, grupo
    await hass.services.async_call('light', 'turn_on', {'entity_id': 'light.cozinha_todas'}, blocking=True); await asyncio.sleep(0.4)
    assert sim.slaves[11]['coils'][6:9] == [1, 1, 1] and st('light.cozinha_ilha') == 'on'
    await hass.services.async_call('scene', 'turn_on', {'entity_id': 'scene.jantar'}, blocking=True); await asyncio.sleep(0.5)
    c = sim.slaves[11]['coils']; assert (c[3], c[5], c[4], c[1], c[9]) == (1, 1, 0, 0, 1), c
    await hass.services.async_call('script', 'boa_noite', {}, blocking=True); await asyncio.sleep(0.6)
    assert sum(sim.slaves[11]['coils']) == 0 and sim.slaves[14]['coils'] == [0,0,0,1,1,0,0,0], (sim.slaves[11]['coils'], sim.slaves[14]['coils'])
    await hass.services.async_call('script', 'apagar_tudo', {}, blocking=True); await asyncio.sleep(0.5)
    assert sum(sim.slaves[14]['coils']) == 0
    # 6) chave do KG
    await hass.services.async_call('switch', 'turn_on', {'entity_id': 'switch.desliga_geral'}, blocking=True); await asyncio.sleep(0.3)
    assert sim.slaves[11]['coils'][15] == 1
    await hass.services.async_call('switch', 'turn_off', {'entity_id': 'switch.desliga_geral'}, blocking=True); await asyncio.sleep(0.3)
    assert sim.slaves[11]['coils'][15] == 0
    # 7) rele mudou na placa (botao da propria placa) -> HA enxerga + evento kincony_relay
    assert rel == [], rel
    sim.slaves[11]['coils'][0] = 1; await asyncio.sleep(0.4)
    assert st('light.hall_entrada') == 'on' and rel and rel[0]['id'] == '1.1', rel
    # 8) placa cai -> indisponivel; volta -> disponivel
    sim.dead.add(14); await asyncio.sleep(1.5)
    assert st('light.suite_cabeceira') == 'unavailable' and st('light.hall_entrada') == 'on'
    sim.dead.clear(); await asyncio.sleep(2.8)
    assert st('light.suite_cabeceira') == 'off', st('light.suite_cabeceira')
    print('TODOS OS TESTES PASSARAM')
    await hass.async_stop()
asyncio.run(main())
