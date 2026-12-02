"""MCP da KaniHand (stdio JSON-RPC, sem dependências). Qualquer agente: Claude, Codex, Kani.
Cada ferramenta chama kanihand.py (mesma CLI), então trava do ESC, log e borda verde valem igual."""
import base64, json, os, subprocess, sys

BASE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable.replace("pythonw.exe", "python.exe")

S = lambda **p: {"type": "object", "properties": {k: {"type": t, "description": d} for k, (t, d) in p.items()}}
FERR = [
    ("janelas", "Lista janelas visíveis (título, retângulo, pid). Comece por aqui.", S()),
    ("arvore", "Elementos da janela (nome, tipo, retângulo) via UI Automation. Prefira clicar por nome.",
     S(janela=("string", "parte do título"), prof=("integer", "profundidade, padrão 4"))),
    ("print", "Print da tela ou janela (imagem). Coordenada real = origem + pixel/escala.",
     S(janela=("string", "opcional"), largura=("integer", "padrão 1280"))),
    ("ler", "OCR: textos visíveis com x,y reais de tela. Para apps sem nomes na arvore (jogos, Electron, imagem). Use janela (mais rápido).",
     S(janela=("string", "parte do título"), motor=("string", "windows (padrão, ~0,2 s) ou rapido (RapidOCR, mais lento; use se o windows não achou)"))),
    ("esperar", "Espera janela (e opcional elemento por nome) aparecer.",
     S(janela=("string", ""), nome=("string", ""), timeout=("number", "segundos, padrão 10"))),
    ("clicar", "Clica por nome do elemento (janela+nome), texto visto na tela via OCR (janela+texto) ou coordenada (x,y). Apps sensíveis (banco/senha) recusam: peça o ok do Pailer.",
     S(janela=("string", ""), nome=("string", ""), texto=("string", "texto visível (OCR)"), tipo=("string", "ex. Button"), x=("integer", ""),
       y=("integer", ""), duplo=("boolean", ""), direito=("boolean", ""))),
    ("digitar", "Digita texto (acentos ok). Texto longo vai colado (rápido, devolve o clipboard) e é conferido no campo: conferido=false = não entrou igual. Com janela/nome foca o campo antes.",
     S(texto=("string", ""), janela=("string", ""), nome=("string", ""), lento=("boolean", "letra a letra (app que bloqueia colar, senha, jogo)"))),
    ("tecla", "Atalho: ctrl+s, enter, alt+tab, f5...", S(combo=("string", ""), janela=("string", "foca antes"), fisica=("boolean", "Scan codes para jogos"))),
    ("rolar", "Rola a roda (negativo = para baixo).", S(qtd=("integer", ""), x=("integer", ""), y=("integer", ""))),
    ("abrir", "Abre programa/arquivo/URL; devolve a janela nova.", S(alvo=("string", ""))),
    ("janela", "Ação na janela: min, max, restaurar, fechar.", S(janela=("string", ""), acao=("string", ""))),
    ("focar", "Traz janela para frente.", S(janela=("string", ""))),
    ("desligar", "Tira a borda verde ao terminar o trabalho.", S()),
]


_KH = None


def em_processo(nome, a):
    """ler e clicar por texto rodam aqui dentro: o OCR fica carregado entre chamadas (sem 3-4 s de carga)."""
    global _KH
    import io, contextlib
    if _KH is None:
        sys.path.insert(0, BASE); import kanihand as _KH
    argv = ["kanihand.py", nome]
    for k, v in a.items():
        if v not in (None, "", False):
            argv += [f"--{k}"] if v is True else [f"--{k}", str(v)]
    buf, cod, velho = io.StringIO(), 0, sys.argv
    sys.argv = argv
    try:
        with contextlib.redirect_stdout(buf):
            _KH.main()
    except SystemExit as e:
        cod = e.code or 0
    finally:
        sys.argv = velho
    return {"content": [{"type": "text", "text": buf.getvalue().strip()}], "isError": cod != 0}


def rodar(nome, a):
    if nome == "ler" or (nome == "clicar" and a.get("texto")):
        return em_processo(nome, a)
    cmd = [PY, os.path.join(BASE, "kanihand.py"), nome]
    if nome == "tecla":
        cmd.append(a.get("combo", ""))
    elif nome == "abrir":
        cmd.append(a.get("alvo", ""))
    if nome == "print":
        a.setdefault("largura", 1280)
    for k, v in a.items():
        if k in ("combo", "alvo") or v in (None, "", False):
            continue
        cmd += [f"--{k}"] if v is True else [f"--{k}", str(v)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=60,
                       creationflags=0x08000000)
    txt = (r.stdout or r.stderr or "").strip()
    cont = [{"type": "text", "text": txt}]
    if nome == "print" and r.returncode == 0:
        p = json.loads(txt)["arquivo"]
        cont.append({"type": "image", "mimeType": "image/png",
                     "data": base64.b64encode(open(p, "rb").read()).decode()})
    return {"content": cont, "isError": r.returncode != 0}


def resp(id_, result):
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": id_, "result": result}, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    sys.stdin.reconfigure(encoding="utf-8"); sys.stdout.reconfigure(encoding="utf-8")
    for linha in sys.stdin:
        try:
            m = json.loads(linha)
        except ValueError:
            continue
        met, id_ = m.get("method"), m.get("id")
        if met == "initialize":
            resp(id_, {"protocolVersion": (m.get("params") or {}).get("protocolVersion", "2025-06-18"),
                       "capabilities": {"tools": {}}, "serverInfo": {"name": "kanihand", "version": "1"}})
        elif met == "tools/list":
            resp(id_, {"tools": [{"name": f"kanihand_{n}", "description": d, "inputSchema": s} for n, d, s in FERR]})
        elif met == "tools/call":
            p = m.get("params") or {}
            try:
                resp(id_, rodar(p.get("name", "").replace("kanihand_", ""), dict(p.get("arguments") or {})))
            except Exception as e:
                resp(id_, {"content": [{"type": "text", "text": f"falhou: {e}"}], "isError": True})
        elif id_ is not None and met:
            resp(id_, {})


if __name__ == "__main__":
    main()
