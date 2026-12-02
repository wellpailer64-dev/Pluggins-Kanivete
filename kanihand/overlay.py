"""Sobreposição da KaniHand: borda verde pulsante em todos os monitores, ponteiro da Kani
no alvo e selo "Kani no controle". Clique atravessa. ESC = para tudo (grava a trava)."""
import ctypes, json, os, time, tkinter as tk
from ctypes import wintypes

DADOS = r"D:\Kanivete\Plugins\kanihand\dados"
TRAVA = os.path.join(DADOS, "parado.flag")
ALVO = os.path.join(DADOS, "alvo.json")
PIDF = os.path.join(DADOS, "overlay.pid")
u32 = ctypes.WinDLL("user32", use_last_error=True)
try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
except Exception:
    pass

VERDE = "#22E07A"; CHAVE = "#010203"
x0 = u32.GetSystemMetrics(76); y0 = u32.GetSystemMetrics(77)
W = u32.GetSystemMetrics(78); H = u32.GetSystemMetrics(79)

r = tk.Tk(); r.title("KaniHand overlay"); r.overrideredirect(True); r.attributes("-topmost", True)
r.geometry(f"{W}x{H}+{x0}+{y0}"); r.config(bg=CHAVE); r.attributes("-transparentcolor", CHAVE)
cv = tk.Canvas(r, bg=CHAVE, highlightthickness=0, width=W, height=H); cv.pack()
r.update()
hwnd = u32.GetParent(r.winfo_id()) or r.winfo_id()
GWL = -20
u32.SetWindowLongW(hwnd, GWL, u32.GetWindowLongW(hwnd, GWL) | 0x80000 | 0x20 | 0x80 | 0x08000000)

# borda por monitor
mons = []
CB = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
u32.EnumDisplayMonitors(None, None, CB(lambda h, d, rc, l: mons.append(
    (rc.contents.left - x0, rc.contents.top - y0, rc.contents.right - x0, rc.contents.bottom - y0)) or 1), 0)
bordas = [cv.create_rectangle(a + 3, b + 3, c - 3, d - 3, outline=VERDE, width=6) for a, b, c, d in mons]
a, b, c, d = mons[0] if mons else (0, 0, W, H)
selo = cv.create_text((a + c) // 2, b + 22, text="🖐 Kani no controle · ESC para parar",
                      fill=VERDE, font=("Segoe UI", 12, "bold"))
pont = [cv.create_oval(0, 0, 0, 0, outline=VERDE, width=3), cv.create_oval(0, 0, 0, 0, fill=VERDE, outline="")]
onda = cv.create_oval(0, 0, 0, 0, outline=VERDE, width=3); ult_clique = [0.0, 0, 0]
t0 = time.time()


LOG = os.path.join(DADOS, "acoes.log")
ESC_PROPRIO = os.path.join(DADOS, "esc_proprio")
OCIOSO = 90  # s sem ação da Kani: overlay some sozinho (não fica vivo enquanto o Pailer usa o PC/jogo)


def _idade(f):
    try: return time.time() - os.path.getmtime(f)
    except Exception: return 1e9


def passo():
    if _idade(LOG) > OCIOSO and time.time() - t0 > OCIOSO:
        try: os.remove(PIDF)
        except Exception: pass
        r.destroy(); return
    if u32.GetAsyncKeyState(0x1B) & 0x8000 and _idade(ESC_PROPRIO) > 2:
        open(TRAVA, "w").write(time.strftime("%Y-%m-%d %H:%M:%S"))
        try: os.remove(PIDF)
        except Exception: pass
        r.destroy(); return
    f = (time.time() - t0) * 3
    w = 4 + int(3 * (1 + __import__("math").sin(f)))
    for i in bordas:
        cv.itemconfig(i, width=w)
    p = wintypes.POINT(); u32.GetCursorPos(ctypes.byref(p)); px, py = p.x - x0, p.y - y0
    cv.coords(pont[0], px - 16, py - 16, px + 16, py + 16); cv.coords(pont[1], px - 4, py - 4, px + 4, py + 4)
    try:  # onda verde no ponto do clique (350 ms)
        al = json.load(open(ALVO))
        if al.get("clique") and al["t"] > ult_clique[0]:
            ult_clique[:] = [al["t"], al["x"] - x0, al["y"] - y0]
    except Exception:
        pass
    k = (time.time() - ult_clique[0]) / 0.35
    if 0 <= k < 1:
        rr = 8 + 30 * k; cx, cy = ult_clique[1], ult_clique[2]
        cv.coords(onda, cx - rr, cy - rr, cx + rr, cy + rr); cv.itemconfig(onda, width=max(1, int(4 * (1 - k))))
    else:
        cv.coords(onda, 0, 0, 0, 0)
    ativo = _idade(ALVO) < 2
    r.after(16 if ativo else 40, passo)  # 60 fps enquanto a Kani mexe


passo(); r.mainloop()
