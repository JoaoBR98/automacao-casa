#!/usr/bin/env python3
"""
kincony_teste.py - teste de bancada das KinCony E8v3 / E16v3 por USB-RS485.

So precisa do pyserial:   pip3 install pyserial
Roda no seu computador (Mac, Windows ou Linux) com o adaptador USB-RS485 plugado nele.

Comandos:
  python3 kincony_teste.py portas                 lista as portas seriais
  python3 kincony_teste.py scan                   procura as placas (IDs 1 a 40, em 38400 e 9600)
  python3 kincony_teste.py ler 11                 mostra reles e tenta ler as entradas da placa 11
  python3 kincony_teste.py liga 11 3              liga o rele 3 da placa 11
  python3 kincony_teste.py desliga 11 3           desliga o rele 3 da placa 11
  python3 kincony_teste.py pisca 11 3             liga/desliga o rele 3 tres vezes (acha a lampada)
  python3 kincony_teste.py sequencia 11           liga cada rele por 1,5 s, em ordem
  python3 kincony_teste.py apaga 11               desliga todos os reles da placa 11
  python3 kincony_teste.py monitor 11 14          mostra ao vivo o que muda (aperte os botoes)
  python3 kincony_teste.py entradas 11            TESTE GUIADO: descobre como a placa entrega as entradas
                                                  e diz qual caminho seguir no Home Assistant

Opcoes (sempre ANTES do comando):  --porta /dev/cu.usbserial-XXXX   --baud 38400
  ex.: python3 kincony_teste.py --porta /dev/cu.usbserial-1420 scan
"""
import argparse
import sys
import time

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    sys.exit("Falta o pyserial. Rode:  pip3 install pyserial")

PAUSA = 0.04  # silencio entre quadros; as E16v3 pedem uma folga no barramento


def crc16(dados: bytes) -> bytes:
    crc = 0xFFFF
    for b in dados:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return bytes([crc & 0xFF, crc >> 8])


class Barramento:
    def __init__(self, porta, baud):
        self.s = serial.Serial(porta, baud, bytesize=8, parity="N", stopbits=1, timeout=0.25)
        time.sleep(0.2)

    def troca(self, unidade, funcao, corpo: bytes, n_resp: int):
        """Envia um quadro e devolve o corpo da resposta, None (sem resposta) ou ('erro', codigo)."""
        quadro = bytes([unidade, funcao]) + corpo
        quadro += crc16(quadro)
        self.s.reset_input_buffer()
        self.s.write(quadro)
        self.s.flush()
        resp = self.s.read(5)  # menor resposta possivel (excecao) tem 5 bytes
        if len(resp) < 5:
            time.sleep(PAUSA)
            return None
        if resp[1] & 0x80:
            time.sleep(PAUSA)
            return ("erro", resp[2])
        falta = n_resp - len(resp)
        if falta > 0:
            resp += self.s.read(falta)
        time.sleep(PAUSA)
        if len(resp) != n_resp or resp[0] != unidade or crc16(resp[:-2]) != resp[-2:]:
            return None
        return resp[2:-2]

    def ler_bits(self, unidade, funcao, inicio, qtd):
        nbytes = (qtd + 7) // 8
        corpo = bytes([inicio >> 8, inicio & 0xFF, qtd >> 8, qtd & 0xFF])
        r = self.troca(unidade, funcao, corpo, 5 + nbytes)
        if r is None or isinstance(r, tuple):
            return r
        dados = r[1:]
        return [(dados[i // 8] >> (i % 8)) & 1 for i in range(qtd)]

    def ler_palavras(self, unidade, funcao, inicio, qtd):
        corpo = bytes([inicio >> 8, inicio & 0xFF, qtd >> 8, qtd & 0xFF])
        r = self.troca(unidade, funcao, corpo, 5 + 2 * qtd)
        if r is None or isinstance(r, tuple):
            return r
        dados = r[1:]
        return [dados[2 * i] << 8 | dados[2 * i + 1] for i in range(qtd)]

    def escreve_rele(self, unidade, canal, ligado):
        end = canal - 1
        corpo = bytes([end >> 8, end & 0xFF, 0xFF if ligado else 0x00, 0x00])
        r = self.troca(unidade, 5, corpo, 8)
        return r is not None and not isinstance(r, tuple)

    def canais(self, unidade):
        """Descobre quantos reles a placa tem (24, 16 ou 8)."""
        for n in (24, 16, 8):
            r = self.ler_bits(unidade, 1, 0, n)
            if isinstance(r, list):
                return n
        return 0


def escolhe_porta(arg):
    if arg:
        return arg
    achadas = [p.device for p in list_ports.comports()
               if any(t in (p.device + " " + (p.description or "")).lower()
                      for t in ("usb", "ch340", "ftdi", "cp210", "wch", "acm"))]
    if len(achadas) == 1:
        return achadas[0]
    if not achadas:
        sys.exit("Nao achei adaptador USB-serial. Plugue o adaptador ou use --porta.")
    sys.exit("Achei mais de uma porta, escolha com --porta:\n  " + "\n  ".join(achadas))


def barra(bits):
    return " ".join("#" if b else "." for b in bits)


def cabecalho(n):
    return " ".join(str(i % 10) for i in range(1, n + 1))


def cmd_portas(_):
    for p in list_ports.comports():
        print(f"{p.device:32} {p.description}")


def cmd_scan(a):
    porta = escolhe_porta(a.porta)
    bauds = [a.baud] if a.baud else [38400, 9600]
    total = 0
    for baud in bauds:
        print(f"\nProcurando em {porta} a {baud} bps (IDs 1 a 40)...")
        b = Barramento(porta, baud)
        for u in range(1, 41):
            r = b.ler_bits(u, 1, 0, 8)
            if r is None:
                continue
            n = b.canais(u)
            total += 1
            print(f"  -> placa no ID {u}: {n} reles" if n else f"  -> algo respondeu no ID {u}")
        b.s.close()
    if not total:
        print("\nNenhuma placa respondeu. Confira: A e B (tente inverter), alimentacao 24 V,"
              "\nDIP 4 (teste na outra posicao e religue a placa) e se o adaptador e o certo (--porta).")
    else:
        print("\nAnote o ID de cada placa: e o numero que vai no campo 'slave' do kincony.yaml.")


def cmd_ler(a):
    b = Barramento(escolhe_porta(a.porta), a.baud or 38400)
    u = a.id
    n = b.canais(u)
    if not n:
        sys.exit(f"A placa {u} nao respondeu. Rode o scan.")
    print(f"Placa {u}: {n} canais")
    print("            " + cabecalho(n))
    print("reles    :  " + barra(b.ler_bits(u, 1, 0, n)))
    r = b.ler_bits(u, 2, 0, n)
    if isinstance(r, list):
        print("entradas :  " + barra(r) + "   (lidas pela funcao 02)")
    elif isinstance(r, tuple):
        print(f"entradas :  a placa recusou a funcao 02 (erro {r[1]}): este firmware nao entrega as entradas por ela")
    else:
        print("entradas :  sem resposta para a funcao 02")
    for f, nome in ((3, "registradores 03"), (4, "registradores 04")):
        r = b.ler_palavras(u, f, 0, 4)
        if isinstance(r, list):
            print(f"{nome}: " + " ".join(f"{v:04X}" for v in r))


def cmd_liga(a, estado=True):
    b = Barramento(escolhe_porta(a.porta), a.baud or 38400)
    ok = b.escreve_rele(a.id, a.canal, estado)
    print(("ligado" if estado else "desligado") if ok else "a placa nao confirmou o comando")


def cmd_desliga(a):
    cmd_liga(a, False)


def cmd_pisca(a):
    b = Barramento(escolhe_porta(a.porta), a.baud or 38400)
    for _ in range(3):
        b.escreve_rele(a.id, a.canal, True)
        time.sleep(0.8)
        b.escreve_rele(a.id, a.canal, False)
        time.sleep(0.6)
    print("pronto")


def cmd_sequencia(a):
    b = Barramento(escolhe_porta(a.porta), a.baud or 38400)
    n = b.canais(a.id)
    if not n:
        sys.exit(f"A placa {a.id} nao respondeu. Rode o scan.")
    for c in range(1, n + 1):
        print(f"canal {c}")
        b.escreve_rele(a.id, c, True)
        time.sleep(1.5)
        b.escreve_rele(a.id, c, False)
        time.sleep(0.3)


def cmd_apaga(a):
    b = Barramento(escolhe_porta(a.porta), a.baud or 38400)
    n = b.canais(a.id)
    for c in range(1, n + 1):
        b.escreve_rele(a.id, c, False)
    print(f"{n} reles desligados")


def cmd_monitor(a):
    b = Barramento(escolhe_porta(a.porta), a.baud or 38400)
    placas = {}
    for u in a.ids:
        n = b.canais(u)
        if not n:
            print(f"placa {u}: nao respondeu, ignorada")
            continue
        tem_entradas = isinstance(b.ler_bits(u, 2, 0, n), list)
        placas[u] = (n, tem_entradas)
        print(f"placa {u}: {n} canais; leitura das entradas pela funcao 02: {'SIM' if tem_entradas else 'NAO'}")
    if not placas:
        sys.exit("Nenhuma placa respondeu.")
    print("\nAperte botoes da placa e pulsadores. Cada mudanca aparece aqui. Ctrl+C para sair.\n")
    antes = {}
    t0 = time.time()
    try:
        while True:
            for u, (n, tem) in placas.items():
                for nome, f in (("rele", 1), ("entrada", 2)):
                    if f == 2 and not tem:
                        continue
                    bits = b.ler_bits(u, f, 0, n)
                    if not isinstance(bits, list):
                        continue
                    velho = antes.get((u, f))
                    if velho is not None:
                        for i, (x, y) in enumerate(zip(velho, bits)):
                            if x != y:
                                print(f"{time.time() - t0:7.2f}s  placa {u}  {nome} {i + 1:>2}  "
                                      f"{'LIGOU' if y else 'desligou'}")
                    antes[(u, f)] = bits
    except KeyboardInterrupt:
        print("\nfim")


# ---------------------------------------------------------------------------
# Teste guiado das entradas
# ---------------------------------------------------------------------------
BASES_BITS = (0, 8, 16, 24, 32, 48, 64, 100, 128, 256, 1000)
ENDS_PALAVRAS = tuple(range(0, 32)) + (64, 100, 128, 256, 500, 501, 1000)


def _candidatos(b, u):
    """Monta a lista de leituras que a placa aceita (as que respondem com dados)."""
    cands = []
    for f in (2, 1):
        for base in BASES_BITS:
            for qtd in (16, 8):
                if isinstance(b.ler_bits(u, f, base, qtd), list):
                    cands.append(("bits", f, base, qtd))
                    break
    for f in (3, 4):
        vazias = 0
        for end in ENDS_PALAVRAS:
            r = b.ler_palavras(u, f, end, 1)
            if isinstance(r, list):
                cands.append(("pal", f, end, 1))
            elif r is None:
                vazias += 1
                if vazias >= 2 and not any(c[0] == "pal" and c[1] == f for c in cands):
                    break  # a placa nem responde a essa funcao: nao insiste
    return cands


def _foto(b, u, cands):
    foto = {}
    for c in cands:
        tipo, f, base, qtd = c
        r = b.ler_bits(u, f, base, qtd) if tipo == "bits" else b.ler_palavras(u, f, base, qtd)
        foto[c] = tuple(r) if isinstance(r, list) else None
    return foto


def _mudancas(antes, depois, n_reles):
    """Lista (candidato, posicao, valor novo) do que mudou, separando reles de entradas."""
    reles, outras = [], []
    for c, v0 in antes.items():
        v1 = depois.get(c)
        if v0 is None or v1 is None or v0 == v1:
            continue
        tipo, f, base, _ = c
        if tipo == "bits":
            for i, (x, y) in enumerate(zip(v0, v1)):
                if x != y:
                    if f == 1 and base + i < n_reles:
                        reles.append((base + i + 1, y))
                    else:
                        outras.append((c, base + i, y))
        else:
            dif = v0[0] ^ v1[0]
            bits = [k for k in range(16) if dif >> k & 1]
            outras.append((c, tuple(bits), v1[0]))
    return sorted(set(reles)), outras


def _espera(b, u, cands, base, n, mudou, limite):
    """Fica lendo ate algo mudar (mudou=True) ou voltar ao normal (mudou=False)."""
    fim = time.time() + limite
    while time.time() < fim:
        foto = _foto(b, u, cands)
        reles, outras = _mudancas(base, foto, n)
        if bool(reles or outras) == mudou:
            if mudou:  # confirma com uma segunda leitura, para pegar tudo que mudou
                foto = _foto(b, u, cands)
            return foto
    return None


def cmd_entradas(a):
    b = Barramento(escolhe_porta(a.porta), a.baud or 38400)
    u = a.id
    n = b.canais(u)
    if not n:
        sys.exit(f"A placa {u} nao respondeu. Rode o scan.")
    print(f"Placa {u}: {n} canais. Mapeando o que ela aceita ler (uns 20 segundos)...")
    cands = _candidatos(b, u)
    print(f"  {len(cands)} leituras possiveis: "
          + ", ".join(sorted({f'funcao 0{c[1]}' for c in cands})))
    print("\nNAO encoste em nada por enquanto.")
    time.sleep(1.0)
    base = _foto(b, u, cands)

    resultado = {}
    for entrada in (1, 2):
        print(f"\n>>> Agora aperte e SEGURE por uns 4 segundos o pulsador (ou o fio) na ENTRADA {entrada}...")
        seg = _espera(b, u, cands, base, n, True, 40)
        if seg is None:
            print("    Nada mudou em 40 segundos.")
            resultado[entrada] = None
            if entrada == 1:
                break
            continue
        print("    Peguei! Pode SOLTAR.")
        solto = _espera(b, u, cands, base, n, False, 6)
        if solto is None:
            solto = _foto(b, u, cands)
        r1, o1 = _mudancas(base, seg, n)
        r2, _ = _mudancas(base, solto, n)
        resultado[entrada] = (r1, o1, r2)
        base = solto  # o estado depois de soltar vira a nova referencia

    print("\n" + "=" * 72)
    print("O QUE A PLACA MOSTROU (copie tudo daqui para baixo e me mande)")
    print("=" * 72)
    for entrada, res in resultado.items():
        if res is None:
            print(f"entrada {entrada}: nada mudou")
            continue
        r1, o1, r2 = res
        print(f"entrada {entrada}:")
        print(f"  reles que mudaram enquanto segurava: {r1 or 'nenhum'}")
        print(f"  reles diferentes depois de soltar:   {r2 or 'nenhum'}")
        for c, pos, val in o1:
            nome = f"funcao 0{c[1]}"
            if c[0] == "bits":
                print(f"  {nome} endereco {pos} virou {val}")
            else:
                print(f"  {nome} registrador {c[2]} virou 0x{val:04X} (bits {list(pos)})")
        if not o1:
            print("  nenhuma leitura de entrada mudou")

    print("\n" + "=" * 72)
    print("VEREDITO")
    print("=" * 72)
    res1 = resultado.get(1)
    if res1 is None:
        print("CAMINHO C por enquanto: o toque nao chegou na placa por este borne.\n"
              "  1) Confira se o comum das entradas esta no 0 V e se o pulsador manda +24 V.\n"
              "  2) Repita o teste encostando um fio entre o borne de extensao do botao 1 e o GND.\n"
              "  Se nada mudar nos dois, as teclas nao passam por esta placa: me avise.")
        return
    r1, o1, r2 = res1
    local = "alterna" if r2 else ("segue" if r1 else None)
    cfg = _config_entradas(resultado)
    if cfg and not local:
        print("CAMINHO A: a placa entrega as entradas e nao mexe no rele sozinha.\n"
              "E exatamente o que queremos. Cole este bloco no kincony.yaml, no lugar do 'inputs:' que esta la:\n")
        print(cfg)
    elif cfg and local == "segue":
        print("A placa entrega as entradas, MAS tambem liga o rele sozinha enquanto a tecla esta apertada.\n"
              "  Desligue a placa, inverta o DIP 4, religue e rode este teste de novo.\n"
              "  Se continuar igual, me mande o bloco acima antes de ligar as teclas. O bloco das entradas seria:\n")
        print(cfg)
    elif cfg and local:
        print(f"A placa entrega as entradas, MAS tambem {local} o rele sozinha quando a entrada e acionada.\n"
              "  1) Desligue a placa, inverta o DIP 4, religue e rode este teste de novo.\n"
              "  2) Se continuar igual: no kincony.yaml use o bloco abaixo e, no Home Assistant,\n"
              "     desative a automacao 'Pulsadores: toque alterna a luz' (a placa ja faz isso).\n")
        print(cfg)
    elif local == "alterna":
        print("CAMINHO B: a placa nao entrega as entradas, mas alterna o rele sozinha a cada toque.\n"
              "  As teclas funcionam direto pela placa. No kincony.yaml troque para:\n\n"
              "inputs:\n  enabled: false\n\n"
              "  e desative a automacao 'Pulsadores: toque alterna a luz'. O Home Assistant continua\n"
              "  vendo e comandando as luzes, e dispara o evento 'kincony_relay' a cada toque na parede.")
    elif local == "segue":
        print("Este borne so mantem o rele ligado ENQUANTO a tecla esta apertada, e a placa nao entrega\n"
              "as entradas. Ele nao serve para pulsador.\n"
              "  1) Desligue a placa, inverta o DIP 4, religue e rode este teste de novo.\n"
              "  2) Repita tambem com um fio entre o borne de extensao do botao 1 e o GND.")
    else:
        print("Algo mudou, mas nao reconheci o formato. Me mande o bloco acima que eu ajusto o programa.")


def _config_entradas(resultado):
    """Deduz o bloco 'inputs:' a partir do que mudou nas entradas 1 e 2."""
    res1, res2 = resultado.get(1), resultado.get(2)
    if not res1 or not res1[1]:
        return None
    ordem = {2: 0, 1: 1, 3: 2, 4: 3}
    o1 = sorted(res1[1], key=lambda x: (ordem[x[0][1]], x[1] if isinstance(x[1], int) else x[0][2]))
    c, pos, val = o1[0]
    seg = None
    if res2 and res2[1]:
        mesmos = [x for x in res2[1] if x[0][0] == c[0] and x[0][1] == c[1]]
        seg = mesmos[0] if mesmos else None
    f = c[1]
    if c[0] == "bits":
        if seg is not None and seg[1] != pos + 1:
            return None
        return (f"inputs:\n  enabled: true\n  function: {f}\n  address: {pos}\n"
                f"  layout: bits\n  invert: {'false' if val else 'true'}")
    bits = pos
    if len(bits) == 1:
        bit = bits[0]
        ativo = val >> bit & 1
        if bit == 0 and (seg is None or (seg[0][2] == c[2] and seg[1] == (1,))):
            layout = "word"
        elif bit == 15 and (seg is None or (seg[0][2] == c[2] and seg[1] == (14,))):
            layout = "word_msb"
        elif seg is not None and seg[0][2] == c[2] + 1:
            layout, ativo = "registers", 1 if val else 0
        else:
            return None
        return (f"inputs:\n  enabled: true\n  function: {f}\n  address: {c[2]}\n"
                f"  layout: {layout}\n  invert: {'false' if ativo else 'true'}")
    if seg is not None and seg[0][2] == c[2] + 1:
        return (f"inputs:\n  enabled: true\n  function: {f}\n  address: {c[2]}\n"
                f"  layout: registers\n  invert: {'false' if val else 'true'}")
    return None


def main():
    p = argparse.ArgumentParser(description="Teste de bancada das KinCony ExxV3 (Modbus RTU)")
    p.add_argument("--porta", help="porta serial do adaptador (padrao: detecta sozinho)")
    p.add_argument("--baud", type=int, help="velocidade (padrao 38400)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("portas").set_defaults(f=cmd_portas)
    sub.add_parser("scan").set_defaults(f=cmd_scan)
    for nome, f in (("ler", cmd_ler), ("sequencia", cmd_sequencia), ("apaga", cmd_apaga), ("entradas", cmd_entradas)):
        s = sub.add_parser(nome)
        s.add_argument("id", type=int)
        s.set_defaults(f=f)
    for nome, f in (("liga", cmd_liga), ("desliga", cmd_desliga), ("pisca", cmd_pisca)):
        s = sub.add_parser(nome)
        s.add_argument("id", type=int)
        s.add_argument("canal", type=int)
        s.set_defaults(f=f)
    s = sub.add_parser("monitor")
    s.add_argument("ids", type=int, nargs="+")
    s.set_defaults(f=cmd_monitor)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
