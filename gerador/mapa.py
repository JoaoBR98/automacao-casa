# Fonte única do mapa circuito -> canal. Tudo (YAML, tabelas) sai daqui.
# ctrl = número da controladora (1 = E16v3, 4 = E8v3); slave Modbus = 10 + ctrl (a confirmar no scan)

SLAVE = {1: 11, 4: 14}

# (ctrl, canal, circuito, ambiente, nome_HA, o que acende, contato)
CANAIS = [
    (1, 1,  "1a", "Hall de entrada", "Hall - Entrada",            "2 dicróicas + spot do nicho + fitas do móvel", "NO"),
    (1, 2,  "1b", "Sala de estar",   "Sala - Pendente sofá",      "Perfil pendente sobre o sofá (300 cm)", "NO"),
    (1, 3,  "1c", "Sala de estar",   "Sala - Painel TV",          "2 dicróicas + arandela + fitas do painel da TV", "NO"),
    (1, 4,  "1d", "Sala de jantar",  "Jantar - Pendente",         "Pendente linear sobre a mesa", "NO"),
    (1, 5,  "1e", "Sala de jantar",  "Jantar - Dicróicas",        "8 dicróicas do teto", "NO"),
    (1, 6,  "1f", "Sala de jantar",  "Jantar - Móvel",            "Fitas do móvel/buffet + spot do nicho", "NO"),
    (1, 7,  "1g", "Cozinha",         "Cozinha - Perfil teto",     "Perfil de LED no teto (300 cm)", "NO"),
    (1, 8,  "1h", "Cozinha",         "Cozinha - Ilha",            "Fitas do móvel da ilha", "NO"),
    (1, 9,  "1i", "Cozinha",         "Cozinha - Bancada",         "Fita sob o armário da bancada", "NO"),
    (1, 10, "1j", "Sala de estar",   "Sala - Perfil janela",      "Perfil de canto na janela (470 + 106 cm)", "NO"),
    (1, 11, "4a", "Sacada",          "Sacada - Perfil",           "Perfil de canto da sacada (516,5 cm)", "NO"),
    (1, 12, "2a", "Lavabo",          "Lavabo",                    "2 dicróicas + fita do espelho", "NO"),
    (1, 13, "3a", "Lavanderia",      "Lavanderia - Teto",         "Perfil de LED no teto (200 cm)", "NO"),
    (1, 14, "3b", "Lavanderia",      "Lavanderia - Bancada",      "Fita do móvel da bancada", "NO"),
    (1, 15, "5d", "Suíte principal", "Suíte - Armários",          "Luz interna dos armários (acende ao abrir a porta)", "NC"),
    (1, 16, "KG", "Quadro",          None,                        "Contator geral: bobina pelo COM e NC (relé desligado = casa ligada)", "KG"),
    (4, 1,  "5a", "Suíte principal", "Suíte - Perfil teto",       "Perfil de LED no teto (200 cm) + fitas do móvel", "NO"),
    (4, 2,  "5b", "Suíte principal", "Suíte - Cortineiro",        "Perfil de canto na janela (264,5 cm)", "NO"),
    (4, 3,  "5c", "Suíte principal", "Suíte - Cabeceira",         "Fita da cabeceira + fitas do móvel", "NO"),
    (4, 4,  "5e", "Suíte principal", "Suíte - Arandela janela",   "Arandela da cabeceira, lado da janela", "NO"),
    (4, 5,  "5f", "Suíte principal", "Suíte - Arandela armários", "Arandela da cabeceira, lado dos armários", "NO"),
    (4, 6,  "6a", "Banho suíte",     "Banho suíte - Teto",        "Perfil de LED no teto (120 cm)", "NO"),
    (4, 7,  "6b", "Banho suíte",     "Banho suíte - Box",         "Dicróica do box + fita do nicho", "NO"),
    (4, 8,  "6c", "Banho suíte",     "Banho suíte - Espelho",     "Fitas do espelho/bancada", "NO"),
]

# Pontos de pulsadores: (id, ambiente, local, [circuitos na ordem em que aparecem na prancha])
PONTOS = [
    ("P1", "Hall de entrada", "Ao lado da porta de entrada",            ["1a", "1b", "1d", "1g"]),
    ("P2", "Sala de estar",   "Junto à porta da sacada",                ["1a", "1b", "1c", "1d", "1e", "1f", "1g", "1h", "1j", "4a"]),
    ("P3", "Cozinha",         "Na bancada da pia",                      ["1i"]),
    ("P4", "Lavabo",          "Ao lado da porta",                       ["2a"]),
    ("P5", "Lavanderia",      "Ao lado da porta",                       ["3a", "3b"]),
    ("P6", "Suíte principal", "Na porta de entrada da suíte",           ["5a", "5b", "5c"]),
    ("P7", "Suíte principal", "Cabeceira, lado da janela",              ["5c", "5e", "5a", "5b"]),
    ("P8", "Suíte principal", "Cabeceira, lado dos armários",           ["5a", "5b", "5c", "5f"]),
    ("P9", "Banho suíte",     "Ao lado da porta",                       ["6a", "6b", "6c"]),
]

# Circuitos que ficam para quando chegarem K2 e K3 (sugestão de destino)
DEPOIS = [
    ("7a", "Escritório Ira", "2 perfis de LED no teto (120 cm cada)"),
    ("7b", "Escritório Ira", "3 dicróicas"),
    ("7c", "Escritório Ira", "Perfil de canto na janela (235 cm) + fita das prateleiras"),
    ("7d", "Escritório Ira", "Fita do móvel"),
    ("7e", "Escritório Ira", "Arandela articulada"),
    ("8a", "Banho Escritório Ira", "Perfil de LED no teto (120 cm)"),
    ("8b", "Banho Escritório Ira", "Dicróica do box"),
    ("8c", "Banho Escritório Ira", "Fitas do espelho/bancada"),
    ("9a", "Escritório Ale", "5 dicróicas"),
    ("9b", "Escritório Ale", "Perfil de LED no teto (120 cm)"),
    ("9c", "Escritório Ale", "Perfil de canto na janela (200,5 cm) + fita do móvel"),
    ("9d", "Escritório Ale", "Fita do móvel lateral"),
    ("10a", "Banho Escritório Ale", "Perfil de LED no teto (120 cm)"),
    ("10b", "Banho Escritório Ale", "Dicróica do box"),
    ("10c", "Banho Escritório Ale", "Fita do espelho"),
]
