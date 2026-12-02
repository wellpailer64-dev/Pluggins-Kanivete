"""KaniHand: mãos da Kani no Windows (qualquer agente).

Ordem de preferência: elemento por nome (UI Automation) > coordenada por print.
Sobreposição verde avisa "agente no controle"; ESC para tudo (trava em arquivo).

Uso: py -3.13 kanihand.py <comando> [...]   (saída JSON)
  janelas                         lista janelas visíveis
  focar --janela T                traz janela (título contém T) para frente
  janela --janela T --acao min|max|restaurar|fechar
  arvore --janela T [--prof 4]    elementos (nome, tipo, retângulo)
  achar --janela T --nome N [--tipo Button]
  clicar --janela T --nome N | clicar --x X --y Y [--duplo] [--direito]
  digitar --texto "..." [--janela T --nome N]
  tecla ctrl+s | enter | alt+f4 ...
  rolar --qtd -3 [--x X --y Y]
  mover --x X --y Y
  print [--saida P] [--janela T] [--largura 1280]
  abrir "programa ou caminho"
  ligar | desligar                sobreposição verde (borda + ponteiro)
  liberar                         limpa a trava do ESC
"""
import argparse, ctypes, json, os, subprocess, sys, time
from ctypes import wintypes

BASE = os.path.dirname(os.path.abspath(__file__))
DADOS = r"D:\Kanivete\Plugins\kanihand\dados"
os.makedirs(DADOS, exist_ok=True)
TRAVA = os.path.join(DADOS, "parado.flag")
LOG = os.path.join(DADOS, "acoes.log")
PIDF = os.path.join(DADOS, "overlay.pid")
ALVO = os.path.join(DADOS, "alvo.json")

u32 = ctypes.WinDLL("user32", use_last_error=True)  # própria, não ctypes.windll
try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
except Exception:
    pass


def out(d, cod=0):
    print(json.dumps(d, ensure_ascii=False))
    sys.exit(cod)


def registrar(_acao, **k):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "acao": _acao, **k}, ensure_ascii=False) + "\n")


BLOQ = os.path.join(BASE, "bloqueados.json")
BLOQ_PADRAO = ["banco", "itaú", "nubank", "bradesco", "caixa econômica", "santander", "banco inter", "senha",
               "password", "bitwarden", "1password", "keepass", "metamask", "binance"]


def checar_bloqueio(titulo=None):
    """Apps sensíveis (banco, senha, carteira): ação só com ok do Pailer (kanihand.py permitir --janela X)."""
    if titulo is None:
        h = u32.GetForegroundWindow(); b = ctypes.create_unicode_buffer(512)
        u32.GetWindowTextW(h, b, 512); titulo = b.value
    try:
        cfg = json.load(open(BLOQ, encoding="utf-8"))
    except Exception:
        cfg = {"bloqueados": BLOQ_PADRAO, "permitidos": {}}
    tl = (titulo or "").lower()
    perm = {k: v for k, v in cfg.get("permitidos", {}).items() if v > time.time()}
    for b in cfg.get("bloqueados", []):
        import re
        if (" " in b and b in tl) or b in re.findall(r"\w+", tl):
            if not any(k in tl for k in perm):
                out({"ok": False, "erro": f"janela '{titulo}' é sensível ({b}). Peça o ok do Pailer; ele libera com: "
                     f"kanihand.py permitir --janela \"{b}\""}, 4)


def checar_trava():
    # trava vale 10 min: ESC antigo (ex.: Pailer jogando) não bloqueia para sempre
    try:
        if time.time() - os.path.getmtime(TRAVA) > 600:
            os.remove(TRAVA)
    except Exception:
        pass
    if os.path.exists(TRAVA):
        out({"ok": False, "erro": "parado pelo Pailer (ESC). Peça permissão e rode: kanihand.py liberar"}, 3)


def mostrar_alvo(x, y, clique=False):
    try:
        with open(ALVO, "w") as f:
            json.dump({"x": x, "y": y, "t": time.time(), "clique": clique}, f)
    except Exception:
        pass


# ---------- entrada (SendInput) ----------
class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("pad", ctypes.c_byte * 32)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


def _send(*ins):
    arr = (INPUT * len(ins))(*ins)
    enviados = u32.SendInput(len(ins), arr, ctypes.sizeof(INPUT))
    if enviados != len(ins):
        raise OSError(ctypes.get_last_error(), f"SendInput enviou {enviados}/{len(ins)} eventos")


def _m(flags, data=0):
    i = INPUT(type=0); i.u.mi = MOUSEINPUT(0, 0, data, flags, 0, 0); return i


def _k(vk=0, scan=0, flags=0):
    i = INPUT(type=1); i.u.ki = KEYBDINPUT(vk, scan, flags, 0, 0); return i


def mover(x, y, suave=True):
    """Ponteiro vai rápido e natural: duração pela distância (90-260 ms), sai acelerando e freia no alvo,
    com leve curva (não anda em linha de robô). Passos de ~8 ms."""
    checar_trava()
    mostrar_alvo(x, y)
    p = wintypes.POINT(); u32.GetCursorPos(ctypes.byref(p))
    dx, dy = x - p.x, y - p.y; dist = (dx * dx + dy * dy) ** 0.5
    if suave and dist > 4:
        import math
        dur = min(0.26, 0.09 + dist / 9000)
        n = max(6, int(dur / 0.008))
        curva = min(60, dist * 0.08) * (1 if (int(x) + int(y)) % 2 else -1)  # arco perpendicular
        nx, ny = -dy / dist, dx / dist
        ctypes.WinDLL("winmm").timeBeginPeriod(1)
        try:
            t0 = time.perf_counter()
            for i in range(1, n):
                f = i / n; e = 1 - (1 - f) ** 3  # ease-out cúbico
                arco = math.sin(math.pi * f) * curva
                u32.SetCursorPos(int(p.x + dx * e + nx * arco), int(p.y + dy * e + ny * arco))
                alvo_t = t0 + dur * f
                while time.perf_counter() < alvo_t - 0.001:
                    time.sleep(0.001)
        finally:
            ctypes.WinDLL("winmm").timeEndPeriod(1)
    u32.SetCursorPos(int(x), int(y))


def clicar_xy(x, y, duplo=False, direito=False):
    mover(x, y)
    mostrar_alvo(x, y, clique=True)  # overlay desenha a onda do clique
    d, u = (0x0008, 0x0010) if direito else (0x0002, 0x0004)
    for _ in range(2 if duplo else 1):
        _send(_m(d)); time.sleep(0.05)
        _send(_m(u)); time.sleep(0.05)


def rolar(qtd, x=None, y=None):
    if x is not None:
        mover(x, y)
    _send(_m(0x0800, ctypes.c_uint32(int(qtd) * 120).value))


VK = {"ctrl": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B, "enter": 0x0D, "esc": 0x1B, "tab": 0x09,
      "backspace": 0x08, "delete": 0x2E, "space": 0x20, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
      "home": 0x24, "end": 0x23, "pgup": 0x21, "pgdn": 0x22, **{f"f{i}": 0x6F + i for i in range(1, 13)}}


def tecla(combo, fisica=False):
    checar_trava()
    if "esc" in combo.lower().split("+"):  # ESC da própria Kani não aciona a trava
        open(os.path.join(DADOS, "esc_proprio"), "w").write(str(time.time()))
    ks = []
    for p in combo.lower().split("+"):
        ks.append(VK[p] if p in VK else u32.VkKeyScanW(ord(p)) & 0xFF)
    def entrada(k, soltar=False):
        if not fisica:
            return _k(k, flags=2 if soltar else 0)
        scan = u32.MapVirtualKeyW(k, 4)
        if not scan:
            raise ValueError(f"Tecla sem codigo fisico: {k}")
        flags = 8 | (1 if scan & 0xFF00 else 0) | (2 if soltar else 0)
        return _k(scan=scan & 0xFF, flags=flags)
    pressionar = [entrada(k) for k in ks]
    soltar = [entrada(k, True) for k in reversed(ks)]
    _send(*pressionar); time.sleep(0.08 if fisica else 0.03)
    _send(*soltar)


def _clip_ler():
    import win32clipboard as wc
    wc.OpenClipboard()
    try:
        return wc.GetClipboardData(wc.CF_UNICODETEXT) if wc.IsClipboardFormatAvailable(wc.CF_UNICODETEXT) else None
    finally:
        wc.CloseClipboard()


def _clip_por(t):
    import win32clipboard as wc
    for _ in range(10):  # outro app pode estar com o clipboard aberto
        try:
            wc.OpenClipboard(); break
        except Exception:
            time.sleep(0.03)
    try:
        wc.EmptyClipboard()
        if t is not None:
            wc.SetClipboardText(t, wc.CF_UNICODETEXT)
    finally:
        wc.CloseClipboard()


def digitar(texto, lento=False):
    """Texto longo vai colado (rápido e sem letra trocada), guardando e devolvendo o clipboard do Pailer.
    lento=True (jogo, campo de senha, app que bloqueia colar): letra a letra a ~30 ms."""
    checar_trava()
    if not lento and len(texto) > 6:
        try:
            antes = _clip_ler()
            _clip_por(texto); tecla("ctrl+v"); time.sleep(0.25)
            _clip_por(antes); return "colado"
        except Exception:
            pass
    for ch in texto:  # unicode direto: acentos ok
        if ch == "\n":
            tecla("enter"); continue
        _send(_k(0, ord(ch), 4)); time.sleep(0.012); _send(_k(0, ord(ch), 4 | 2)); time.sleep(0.02)
    return "letra"


def conferir_digitado(texto):
    """Lê o campo com foco (UIA Value/Text) e diz se o texto entrou. None = campo não deixa ler."""
    try:
        from pywinauto.uia_defines import IUIA
        e = IUIA().iuia.GetFocusedElement()
        val = None
        try:
            import comtypes.gen.UIAutomationClient as U
            vp = e.GetCurrentPattern(10002)  # Value
            if vp:
                val = vp.QueryInterface(U.IUIAutomationValuePattern).CurrentValue
            if not val:
                tp = e.GetCurrentPattern(10014)  # Text
                if tp:
                    val = tp.QueryInterface(U.IUIAutomationTextPattern).DocumentRange.GetText(200000)
        except Exception:
            pass
        if not val:
            return None
        norm = lambda t: " ".join(t.replace(chr(13), "").split())
        return norm(texto)[-60:] in norm(val)
    except Exception:
        return None


# ---------- janelas e UI Automation ----------
def desktop():
    from pywinauto import Desktop
    return Desktop(backend="uia")


ULTIMA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dados", "ultima_janela.json")


def achar_janela(t):
    """Acha pelo título; se o título mudou (ex.: app pôs o texto digitado no título), cai na última
    janela usada com esse título (mesmo processo)."""
    tl = t.lower()
    wins = desktop().windows()
    for w in wins:
        try:
            if w.is_visible() and tl in (w.window_text() or "").lower():
                try:
                    with open(ULTIMA, "w", encoding="utf-8") as f:
                        json.dump({"busca": tl, "pid": w.process_id(), "hwnd": w.handle}, f)
                except Exception:
                    pass
                return w
        except Exception:
            pass
    try:
        u = json.load(open(ULTIMA, encoding="utf-8"))
        if u.get("busca") == tl:
            for w in wins:
                if w.handle == u.get("hwnd") and w.is_visible():
                    return w
            for w in wins:
                if w.process_id() == u.get("pid") and w.is_visible() and (w.window_text() or "").strip():
                    return w
    except Exception:
        pass
    out({"ok": False, "erro": f"janela '{t}' não encontrada"}, 2)


def ret(e):
    r = e.rectangle(); return [r.left, r.top, r.right, r.bottom]


def info(e):
    ei = e.element_info
    return {"nome": ei.name, "tipo": ei.control_type, "id": ei.automation_id, "ret": ret(e)}


def achar_elem(w, nome, tipo=None):
    nl = nome.lower(); melhor = None
    for e in w.descendants():
        try:
            n = (e.element_info.name or "")
            if tipo and e.element_info.control_type != tipo:
                continue
            if n.lower() == nl:
                return e
            if melhor is None and nl in n.lower():
                melhor = e
        except Exception:
            pass
    if melhor is None:
        out({"ok": False, "erro": f"elemento '{nome}' não achado; use arvore ou print"}, 2)
    return melhor


def arvore(e, prof, nivel=0, acc=None):
    acc = [] if acc is None else acc
    if nivel > prof:
        return acc
    for c in e.children():
        try:
            d = info(c); d["nivel"] = nivel
            if d["nome"] or d["tipo"] in ("Edit", "Button", "MenuItem", "ListItem", "TabItem"):
                acc.append(d)
            arvore(c, prof, nivel + 1, acc)
        except Exception:
            pass
    return acc


def focar(w):
    try:
        if w.is_minimized():
            w.restore()
        w.set_focus()
    except Exception:
        pass


# ---------- OCR (texto na tela, para apps sem nomes) ----------
def captura(box=None):
    """Print de qualquer monitor (janela no 2º monitor também): pega a área virtual e recorta."""
    from PIL import ImageGrab
    img = ImageGrab.grab(all_screens=True)
    if box:
        vx, vy = u32.GetSystemMetrics(76), u32.GetSystemMetrics(77)
        img = img.crop((box[0] - vx, box[1] - vy, box[2] - vx, box[3] - vy))
    return img


_MOTOR = None
_CACHE = {}
OCR_MAX = int(os.environ.get("KANIHAND_OCR_MAX", "2600"))


def ocr_windows(img, x0, y0):
    """OCR nativo do Windows (Windows.Media.Ocr): ~0,2 s numa janela inteira, acentos ok."""
    import asyncio
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat, BitmapAlphaMode
    from winrt.windows.storage.streams import DataWriter
    from winrt.windows.globalization import Language
    img = img.convert("RGBA")
    if max(img.size) > OcrEngine.max_image_dimension:
        return None

    async def rodar():
        eng = OcrEngine.try_create_from_language(Language("pt-BR")) or OcrEngine.try_create_from_user_profile_languages()
        dw = DataWriter(); dw.write_bytes(img.tobytes("raw", "BGRA"))
        sb = SoftwareBitmap.create_copy_from_buffer(dw.detach_buffer(), BitmapPixelFormat.BGRA8, img.width, img.height,
                                                    BitmapAlphaMode.PREMULTIPLIED)
        return await eng.recognize_async(sb)
    itens = []
    for ln in asyncio.run(rodar()).lines:
        rs = [w.bounding_rect for w in ln.words]
        if not rs:
            continue
        l = min(r.x for r in rs); t = min(r.y for r in rs)
        r_ = max(r.x + r.width for r in rs); b = max(r.y + r.height for r in rs)
        itens.append({"texto": ln.text, "x": int(x0 + (l + r_) / 2), "y": int(y0 + (t + b) / 2),
                      "ret": [int(x0 + l), int(y0 + t), int(x0 + r_), int(y0 + b)], "via": "windows"})
    return itens


def ocr(janela=None, motor=None):
    from PIL import ImageGrab
    from rapidocr_onnxruntime import RapidOCR
    box = None
    if janela:
        w = achar_janela(janela); focar(w); time.sleep(0.2); box = tuple(ret(w))
    img = captura(box)
    # janela grande: reduz até 1600 px de largura (OCR ~ área); coordenadas voltam na escala real
    esc = min(1.0, OCR_MAX / max(img.width, 1))
    if esc < 1.0:
        img = img.resize((int(img.width * esc), int(img.height * esc)))
    import hashlib
    chave = hashlib.md5(img.tobytes()).hexdigest()
    if chave in _CACHE:  # tela igual à última leitura: devolve sem reler
        return _CACHE[chave]
    x0, y0 = (box[0], box[1]) if box else (u32.GetSystemMetrics(76), u32.GetSystemMetrics(77))
    if (motor or os.environ.get("KANIHAND_OCR", "windows")) == "windows" and esc == 1.0:
        try:
            itens = ocr_windows(img, x0, y0)
            if itens is not None:
                _CACHE.clear(); _CACHE[chave] = itens
                return itens
        except Exception:
            pass  # sem winrt: cai no RapidOCR
    import numpy as np
    global _MOTOR
    if _MOTOR is None:
        _MOTOR = RapidOCR()  # fica carregado quando o MCP chama em processo
    r, _ = _MOTOR(np.array(img.convert("RGB"))[:, :, ::-1].copy(), use_cls=False)
    itens = []
    for pts, txt, conf in r or []:
        xs = [q[0] / esc for q in pts]; ys = [q[1] / esc for q in pts]
        itens.append({"texto": txt, "x": int(x0 + sum(xs) / 4), "y": int(y0 + sum(ys) / 4),
                      "ret": [int(x0 + min(xs)), int(y0 + min(ys)), int(x0 + max(xs)), int(y0 + max(ys))],
                      "conf": round(float(conf), 2)})
    _CACHE.clear(); _CACHE[chave] = itens
    return itens


def achar_texto(janela, alvo, motor=None):
    al = alvo.lower(); itens = ocr(janela, motor)
    exato = [i for i in itens if i["texto"].lower().strip() == al]
    parte = [i for i in itens if al in i["texto"].lower()]
    if not (exato or parte):
        out({"ok": False, "erro": f"texto '{alvo}' não visto na tela", "vistos": [i["texto"] for i in itens][:40]}, 2)
    return (exato or parte)[0]


def esperar(janela, nome, timeout):
    fim = time.time() + timeout
    while time.time() < fim:
        try:
            for w in desktop().windows():
                if w.is_visible() and janela.lower() in (w.window_text() or "").lower():
                    if not nome:
                        return info(w)
                    for e in w.descendants():
                        if nome.lower() in (e.element_info.name or "").lower():
                            return info(e)
        except Exception:
            pass
        time.sleep(0.5)
    return None


# ---------- sobreposição ----------
def overlay_vivo():
    try:
        pid = int(open(PIDF).read())
        h = ctypes.WinDLL("kernel32").OpenProcess(0x1000, False, pid)
        return pid if h else None
    except Exception:
        return None


def ligar():
    if overlay_vivo():
        return
    pyw = sys.executable.replace("python.exe", "pythonw.exe")
    p = subprocess.Popen([pyw if os.path.exists(pyw) else sys.executable, os.path.join(BASE, "overlay.py")],
                         creationflags=0x08000000)
    open(PIDF, "w").write(str(p.pid))


def desligar():
    pid = overlay_vivo()
    if pid:
        subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
    for f in (PIDF, ALVO):
        try: os.remove(f)
        except Exception: pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd"); ap.add_argument("arg", nargs="?")
    for a in ("--janela", "--nome", "--tipo", "--texto", "--saida", "--acao", "--motor"):
        ap.add_argument(a)
    ap.add_argument("--minutos", type=int, default=30); ap.add_argument("--timeout", type=float, default=10)
    for a in ("--x", "--y", "--qtd", "--prof", "--largura"):
        ap.add_argument(a, type=int)
    ap.add_argument("--duplo", action="store_true"); ap.add_argument("--direito", action="store_true")
    ap.add_argument("--fisica", action="store_true", help="Envia scan codes para jogos")
    ap.add_argument("--lento", action="store_true", help="digitar letra a letra (app que bloqueia colar)")
    a = ap.parse_args(); c = a.cmd

    if c == "liberar":
        try: os.remove(TRAVA)
        except Exception: pass
        out({"ok": True})
    if c == "estado":
        ult = None
        try:
            ult = json.loads(open(LOG, encoding="utf-8").read().strip().splitlines()[-1])
        except Exception:
            pass
        out({"ok": True, "ativa": bool(overlay_vivo()), "parada": os.path.exists(TRAVA), "ultima": ult})
    if c == "permitir":  # só o Pailer manda isto (libera app sensível por --minutos)
        try: cfg = json.load(open(BLOQ, encoding="utf-8"))
        except Exception: cfg = {"bloqueados": BLOQ_PADRAO, "permitidos": {}}
        cfg.setdefault("permitidos", {})[(a.janela or "").lower()] = time.time() + a.minutos * 60
        json.dump(cfg, open(BLOQ, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        registrar("permitir", janela=a.janela, minutos=a.minutos); out({"ok": True})
    if c == "ler":
        out({"ok": True, "itens": ocr(a.janela, a.motor), "dica": "x,y já são coordenadas reais de tela"})
    if c == "esperar":
        e = esperar(a.janela or "", a.nome, a.timeout)
        out({"ok": bool(e), **(e or {"erro": "não apareceu no tempo"})}, 0 if e else 2)
    if c == "parar":
        open(TRAVA, "w").write(time.strftime("%Y-%m-%d %H:%M:%S")); desligar(); registrar("parar"); out({"ok": True})
    if c == "ligar":
        ligar(); out({"ok": True})
    if c == "desligar":
        desligar(); out({"ok": True})
    if c == "janelas":
        r = []
        for w in desktop().windows():
            try:
                if w.is_visible() and w.window_text() and "KaniHand" not in w.window_text():
                    r.append({"titulo": w.window_text(), "ret": ret(w), "pid": w.process_id()})
            except Exception:
                pass
        out({"ok": True, "janelas": r})
    if c == "print":
        from PIL import ImageGrab
        box = None
        if a.janela:
            w = achar_janela(a.janela); focar(w); time.sleep(0.2); box = tuple(ret(w))
        img = captura(box)
        esc = 1.0
        if a.largura and img.width > a.largura:
            esc = a.largura / img.width
            img = img.resize((a.largura, int(img.height * esc)))
        p = a.saida or os.path.join(DADOS, "tela.png"); img.save(p)
        out({"ok": True, "arquivo": p, "origem": list(box[:2]) if box else [0, 0], "escala": round(esc, 4),
             "dica": "coordenada real = origem + pixel/escala"})
    if c == "abrir":
        checar_trava(); ligar(); os.startfile(a.arg, cwd=os.path.dirname(os.path.abspath(a.arg))) if os.path.exists(a.arg or "") else \
            subprocess.Popen(a.arg, shell=True)
        registrar("abrir", alvo=a.arg); out({"ok": True})

    if c in ("focar", "janela", "clicar", "digitar", "tecla", "rolar"):
        checar_trava()
        if a.janela:
            checar_bloqueio(achar_janela(a.janela).window_text())
        checar_bloqueio()
    ligar()  # qualquer ação abaixo mostra a borda verde
    if c == "focar":
        w = achar_janela(a.janela); focar(w); registrar(c, janela=a.janela); out({"ok": True, **info(w)})
    if c == "janela":
        w = achar_janela(a.janela)
        {"min": w.minimize, "max": w.maximize, "restaurar": w.restore, "fechar": w.close}[a.acao]()
        registrar(c, janela=a.janela, acao=a.acao); out({"ok": True})
    if c == "arvore":
        w = achar_janela(a.janela); out({"ok": True, "janela": w.window_text(), "itens": arvore(w, a.prof or 4)})
    if c == "achar":
        w = achar_janela(a.janela); out({"ok": True, **info(achar_elem(w, a.nome, a.tipo))})
    if c == "clicar":
        if a.texto:
            i = achar_texto(a.janela, a.texto, a.motor); x, y = i["x"], i["y"]
        elif a.nome:
            w = achar_janela(a.janela); focar(w); e = achar_elem(w, a.nome, a.tipo); r = ret(e)
            x, y = (r[0] + r[2]) // 2, (r[1] + r[3]) // 2
        else:
            x, y = a.x, a.y
        clicar_xy(x, y, a.duplo, a.direito); registrar(c, x=x, y=y, nome=a.nome); out({"ok": True, "x": x, "y": y})
    if c == "digitar":
        if a.nome:
            w = achar_janela(a.janela); focar(w); e = achar_elem(w, a.nome, a.tipo); r = ret(e)
            clicar_xy((r[0] + r[2]) // 2, (r[1] + r[3]) // 2)
        elif a.janela:
            focar(achar_janela(a.janela)); time.sleep(0.15)
        modo = digitar(a.texto or "", a.fisica or a.lento); registrar(c, n=len(a.texto or ""), modo=modo)
        ok = conferir_digitado(a.texto or "") if a.texto else None
        res = {"ok": ok is not False, "modo": modo, "conferido": ok}
        if ok is False:
            res["erro"] = "texto não apareceu igual no campo; confira com print ou repita com --lento"
        out(res, 0 if ok is not False else 5)
    if c == "tecla":
        if a.janela:
            focar(achar_janela(a.janela)); time.sleep(0.1)
        tecla(a.arg, a.fisica); registrar(c, combo=a.arg, fisica=a.fisica); out({"ok": True})
    if c == "rolar":
        checar_trava(); rolar(a.qtd or -3, a.x, a.y); out({"ok": True})
    if c == "mover":
        mover(a.x, a.y); out({"ok": True})
    out({"ok": False, "erro": f"comando '{c}' desconhecido"}, 1)


if __name__ == "__main__":
    main()
