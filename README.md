# automacao-casa

Automação de iluminação com placas KinCony E16v3 / E8v3 (Modbus RTU por USB-RS485) e Home Assistant OS num mini PC.

Guia da instalação (fase 1, 24 canais): https://claude.ai/artifact/SCht45yCcicpGHiD6j8Kcb

## Pastas

| Pasta | O que tem |
| --- | --- |
| `1_no_macbook/` | `kincony_teste.py`: teste das placas pelo adaptador USB-RS485 (scan de IDs, teste guiado das entradas, liga/desliga/pisca) |
| `2_no_home_assistant/` | Conteúdo para a pasta `config` do Home Assistant: a integração `custom_components/kincony_bridge`, `kincony.yaml`, `packages/` e o `modbus.yaml` de Plano B |
| `gerador/` | `mapa.py` é a fonte única do mapa circuito → canal; os dois scripts `gera_*.py` reescrevem os YAML a partir dele |
| `testes/` | Placas simuladas em pty (`simlib.py`) e os testes do laço serial, do teste guiado e da integração dentro de um Home Assistant real |
| `docs/` | Mapa de canais e pulsadores da fase 1 |

## Como a integração funciona

`kincony_bridge` é dona da porta serial. Uma thread lê as entradas e os relés de todas as placas dezenas de vezes por segundo e entrega ao Home Assistant:

- uma luz por canal (`light.*`) e a chave do contator geral (`switch.desliga_geral`);
- uma entidade por tecla (`event.tecla_1_3`) e o evento `kincony_button` com `id`, `type` (`press`, `long`, `double`, `release`);
- o evento `kincony_relay` quando um relé muda sem ordem do Home Assistant.

O que cada tecla faz fica em `2_no_home_assistant/packages/pulsadores.yaml`.

## Estado

- Versão 0.1.0, testada só em simulação (Home Assistant 2026.2.3, Python 3.13). Ainda não rodou nas placas reais.
- Pendente no dia da instalação: `python3 kincony_teste.py entradas 11`, que descobre como a placa entrega as entradas e imprime o bloco `inputs:` do `kincony.yaml`.

## Rodar os testes

```
pip install pyserial python-slugify pyyaml homeassistant==2026.2.3 home-assistant-frontend==20260128.6
python testes/test_hub.py
python testes/test_entradas.py
python testes/test_ha.py
```
