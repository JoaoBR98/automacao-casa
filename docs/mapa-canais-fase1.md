# Fase 1 da instalação: mapa de canais e pulsadores (02/12/2026)

Guia completo (teste de bancada, ligação, Home Assistant): https://claude.ai/artifact/SCht45yCcicpGHiD6j8Kcb
Origem: pranchas IA-LUM-FL01 a FL06 (Projeto Luminotécnico R00, set/2026).

## Situação
- Instalação com 2 placas: controladora 1 = E16v3 (16 canais) e controladora 4 = E8v3 (8 canais). K2 e K3 (E16v3) atrasadas no correio, entram depois.
- Notação: controladora.canal (1.3 = canal 3 da controladora 1).
- Prioridade do cliente: sala, cozinha e suíte principal. Escritórios e seus banhos (circuitos 7, 8, 9 e 10) ficam para a K2.
- ID Modbus previsto: 10 + número da controladora (11 e 14). A confirmar no teste de bancada com kincony_teste.py.
- 5d (armários da suíte, acende ao abrir a porta): no contato NC do 1.15, fora do Home Assistant.
- Contator geral KG no canal 1.16 enquanto a K3 não chega (decisão de 02/12/2026; substitui a ponte provisória citada em quadro-automacao-decisoes.md): no relé 16 da K1 saem os fios do F16 e do borne de saída, entram os dois fios da bobina (COM e NC).
- Pulsadores: o cliente quer que cada toque chegue ao Home Assistant, que decide o que acionar. O Modbus nativo do HA lê em segundos inteiros, então isso exige um programa de leitura rápida no mini PC (ponte Modbus-MQTT) e que a placa entregue as entradas por Modbus (não documentado, a testar). Alternativa: a placa alterna o relé sozinha, tecla fixa por canal.

## Canais

| Canal | Circuito | Ambiente | O que acende | Nome no Home Assistant | Contato |
| --- | --- | --- | --- | --- | --- |
| 1.1 | 1a | Hall de entrada | 2 dicróicas + spot do nicho + fitas do móvel | Hall - Entrada | NO |
| 1.2 | 1b | Sala de estar | Perfil pendente sobre o sofá (300 cm) | Sala - Pendente sofá | NO |
| 1.3 | 1c | Sala de estar | 2 dicróicas + arandela + fitas do painel da TV | Sala - Painel TV | NO |
| 1.4 | 1d | Sala de jantar | Pendente linear sobre a mesa | Jantar - Pendente | NO |
| 1.5 | 1e | Sala de jantar | 8 dicróicas do teto | Jantar - Dicróicas | NO |
| 1.6 | 1f | Sala de jantar | Fitas do móvel/buffet + spot do nicho | Jantar - Móvel | NO |
| 1.7 | 1g | Cozinha | Perfil de LED no teto (300 cm) | Cozinha - Perfil teto | NO |
| 1.8 | 1h | Cozinha | Fitas do móvel da ilha | Cozinha - Ilha | NO |
| 1.9 | 1i | Cozinha | Fita sob o armário da bancada | Cozinha - Bancada | NO |
| 1.10 | 1j | Sala de estar | Perfil de canto na janela (470 + 106 cm) | Sala - Perfil janela | NO |
| 1.11 | 4a | Sacada | Perfil de canto da sacada (516,5 cm) | Sacada - Perfil | NO |
| 1.12 | 2a | Lavabo | 2 dicróicas + fita do espelho | Lavabo | NO |
| 1.13 | 3a | Lavanderia | Perfil de LED no teto (200 cm) | Lavanderia - Teto | NO |
| 1.14 | 3b | Lavanderia | Fita do móvel da bancada | Lavanderia - Bancada | NO |
| 1.15 | 5d | Suíte principal | Luz interna dos armários (acende ao abrir a porta) | fora do Home Assistant | NC |
| 1.16 | KG | Quadro | Contator geral: bobina pelo COM e NC (relé desligado = casa ligada). Sem tecla. | chave Desliga geral | COM/NC |
| 4.1 | 5a | Suíte principal | Perfil de LED no teto (200 cm) + fitas do móvel | Suíte - Perfil teto | NO |
| 4.2 | 5b | Suíte principal | Perfil de canto na janela (264,5 cm) | Suíte - Cortineiro | NO |
| 4.3 | 5c | Suíte principal | Fita da cabeceira + fitas do móvel | Suíte - Cabeceira | NO |
| 4.4 | 5e | Suíte principal | Arandela da cabeceira, lado da janela | Suíte - Arandela janela | NO |
| 4.5 | 5f | Suíte principal | Arandela da cabeceira, lado dos armários | Suíte - Arandela armários | NO |
| 4.6 | 6a | Banho suíte | Perfil de LED no teto (120 cm) | Banho suíte - Teto | NO |
| 4.7 | 6b | Banho suíte | Dicróica do box + fita do nicho | Banho suíte - Box | NO |
| 4.8 | 6c | Banho suíte | Fitas do espelho/bancada | Banho suíte - Espelho | NO |

## Pulsadores (9 pontos, 32 teclas)

Teclas do mesmo circuito vão em paralelo no borne de comando do canal. Ordem das teclas como escrita na prancha.

| Ponto | Local | Teclas (circuito → canal) |
| --- | --- | --- |
| P1 | Hall de entrada: ao lado da porta de entrada | 1a → 1.1, 1b → 1.2, 1d → 1.4, 1g → 1.7 |
| P2 | Sala de estar: junto à porta da sacada | 1a → 1.1, 1b → 1.2, 1c → 1.3, 1d → 1.4, 1e → 1.5, 1f → 1.6, 1g → 1.7, 1h → 1.8, 1j → 1.10, 4a → 1.11 |
| P3 | Cozinha: na bancada da pia | 1i → 1.9 |
| P4 | Lavabo: ao lado da porta | 2a → 1.12 |
| P5 | Lavanderia: ao lado da porta | 3a → 1.13, 3b → 1.14 |
| P6 | Suíte principal: na porta de entrada da suíte | 5a → 4.1, 5b → 4.2, 5c → 4.3 |
| P7 | Suíte principal: cabeceira, lado da janela | 5c → 4.3, 5e → 4.4, 5a → 4.1, 5b → 4.2 |
| P8 | Suíte principal: cabeceira, lado dos armários | 5a → 4.1, 5b → 4.2, 5c → 4.3, 5f → 4.5 |
| P9 | Banho suíte: ao lado da porta | 6a → 4.6, 6b → 4.7, 6c → 4.8 |

## Depois (K2 e K3)

| Canal | Circuito | Ambiente | O que acende |
| --- | --- | --- | --- |
| 2.1 | 7a | Escritório Ira | 2 perfis de LED no teto (120 cm cada) |
| 2.2 | 7b | Escritório Ira | 3 dicróicas |
| 2.3 | 7c | Escritório Ira | Perfil de canto na janela (235 cm) + fita das prateleiras |
| 2.4 | 7d | Escritório Ira | Fita do móvel |
| 2.5 | 7e | Escritório Ira | Arandela articulada |
| 2.6 | 8a | Banho Escritório Ira | Perfil de LED no teto (120 cm) |
| 2.7 | 8b | Banho Escritório Ira | Dicróica do box |
| 2.8 | 8c | Banho Escritório Ira | Fitas do espelho/bancada |
| 2.9 | 9a | Escritório Ale | 5 dicróicas |
| 2.10 | 9b | Escritório Ale | Perfil de LED no teto (120 cm) |
| 2.11 | 9c | Escritório Ale | Perfil de canto na janela (200,5 cm) + fita do móvel |
| 2.12 | 9d | Escritório Ale | Fita do móvel lateral |
| 2.13 | 10a | Banho Escritório Ale | Perfil de LED no teto (120 cm) |
| 2.14 | 10b | Banho Escritório Ale | Dicróica do box |
| 2.15 | 10c | Banho Escritório Ale | Fita do espelho |
| 2.16 | reserva | | |

K3: reserva. O contator geral pode continuar no 1.16 ou voltar ao 3.16 do projeto original.

## Em aberto
- Resultado do teste de bancada: IDs reais, em qual borne o toque do pulsador alterna o relé (entrada IN com +24 V ou borne de extensão dos botões com GND), estado dos relés após queda de energia.
- Em quais fusíveis e bornes de saída a montadora ligou a controladora 4.
- Arquivos do Home Assistant entregues no chat em 02/12/2026: modbus.yaml, packages/iluminacao.yaml, configuration_adicionar.yaml; script de bancada kincony_teste.py.
