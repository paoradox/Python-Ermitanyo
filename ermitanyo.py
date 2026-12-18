import ctypes
import sys

# ---------------- SINGLE-INSTANCE GUARD (definition only — called later) ----------------
MUTEX_NAME = "Global\\Ermitanyo_SingleInstance_7f3a9d2c"


def _single_instance_guard():
    """Exit if another Ermitanyo instance is already running.
    Must only be called from the true parent process (after mp.freeze_support)."""
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
        # 183 = ERROR_ALREADY_EXISTS
        if kernel32.GetLastError() == 183:
            sys.exit(0)
        _single_instance_guard._handle = handle
    except Exception:
        pass


# ---------------- IMPORTS ----------------
import os
import re
import json
import time
import threading
import multiprocessing as mp
import requests
import pyperclip
import keyboard
import tkinter as tk
from tkinter import font as tkfont, ttk, filedialog
from pynput import mouse

try:
    import pystray
    from PIL import Image, ImageDraw, ImageEnhance
    _TRAY_OK = True
except Exception:
    _TRAY_OK = False

# ---------------- CONFIG ----------------
SELECTION_DELAY   = 0.6
OVERLAY_DURATION  = 4
DOUBLE_KEY_WINDOW = 0.5
DDG_URL           = "https://api.duckduckgo.com/"
WIKI_URL          = "https://en.wikipedia.org/w/api.php"
USER_AGENT        = "Ermitanyo/3.12 (personal review tool)"

APP_NAME          = "Ermitanyo"
APP_NAME_UPPER    = "ERMITANYO"

current_icon_path = None
exit_key          = None
overlay_opacity   = 55
overlay_position  = "bottom-right"

POSITIONS = [
    ("TOP-LEFT",      "top-left"),
    ("TOP-CENTER",    "top-center"),
    ("TOP-RIGHT",     "top-right"),
    ("BOTTOM-LEFT",   "bottom-left"),
    ("BOTTOM-CENTER", "bottom-center"),
    ("BOTTOM-RIGHT",  "bottom-right"),
    ("CENTER",        "center"),
]

OPACITY_OPTIONS = ["0", "55", "100"]

# ---------------- COLORS ----------------
BG_DARK       = "#1e1e2e"
BG_ENTRY      = "#2a2a40"
FG_TEXT       = "#e0e0ff"
FG_MUTED      = "#a0a0c0"
FG_LABEL      = "#c0c0e0"
FG_STATUS_OK  = "#80b080"
FG_STATUS_WRN = "#ffb070"
FG_STATUS_ERR = "#ff8080"

BTN_BLUE        = "#3b82f6"
BTN_BLUE_HOVER  = "#2563eb"
BTN_GREEN       = "#10b981"
BTN_GREEN_HOVER = "#059669"
BTN_RED         = "#dc2626"
BTN_RED_HOVER   = "#b91c1c"
BTN_GRAY        = "#4b5563"
BTN_GRAY_HOVER  = "#6b7280"

# ---------------- STATE -----------------
running = True
enabled = True
last_exit_press = 0.0
last_clipboard = ""
overlay = None
_services_started = False
_log_lock = threading.Lock()
log_folder = None
_exit_watcher_gen = 0

_refs = {
    "app": None,
    "root": None,
    "tray": None,
    "tray_running": False,
}


# ---------------- PATHS ----------------
def _app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


CFG_PATH = os.path.join(_app_dir(), "ermitanyo.cfg")


def _load_cfg():
    try:
        with open(CFG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_cfg(cfg):
    try:
        tmp = CFG_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
            f.flush()
            try:
                os.fsync(f.fileno())
            except Exception:
                pass
        os.replace(tmp, CFG_PATH)
    except Exception:
        try:
            with open(CFG_PATH, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2)
        except Exception:
            pass


# ---------------- LOGGING ----------------
def write_log(prefix, highlight, short_answer, full_answer=None):
    global log_folder
    if not log_folder:
        return
    try:
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        lines = [
            f"[{ts}] {prefix}",
            f"  Highlight: {highlight}",
            f"  Answer: {short_answer}",
        ]
        if full_answer and full_answer != short_answer:
            lines.append(f"  Full: {full_answer}")
        lines.append("")
        block = "\n".join(lines) + "\n"
        path = os.path.join(log_folder, "ermitanyo.log")
        with _log_lock:
            with open(path, "a", encoding="utf-8") as f:
                f.write(block)
    except Exception:
        pass


# ---------------- ICON ----------------
def _make_default_icon(size=64, disabled=False):
    img = Image.new("RGBA", (size, size), (30, 30, 46, 255))
    d = ImageDraw.Draw(img)
    base = (110, 110, 130, 255) if disabled else (60, 60, 90, 255)
    txt  = (150, 150, 160, 255) if disabled else (230, 230, 255, 255)
    d.rounded_rectangle([2, 2, size - 3, size - 3], radius=12, fill=base)
    d.text((size // 2 - 10, size // 2 - 10), "ER", fill=txt)
    if disabled:
        d.line([(8, size - 8), (size - 8, 8)], fill=(255, 90, 90, 255), width=3)
    return img


def _dim_for_disabled(img):
    img = ImageEnhance.Brightness(img).enhance(0.5)
    d = ImageDraw.Draw(img)
    w, h = img.size
    d.line([(0, h), (w, 0)], fill=(255, 80, 80, 255), width=3)
    return img


def _load_icon(disabled=False):
    if not _TRAY_OK:
        return None
    path = current_icon_path
    if path and os.path.exists(path):
        try:
            img = Image.open(path).convert("RGBA")
            img = img.resize((64, 64), Image.LANCZOS)
            if disabled:
                img = _dim_for_disabled(img)
            return img
        except Exception:
            pass
    return _make_default_icon(disabled=disabled)


def _icon_png_for_tk(path=None):
    if not _TRAY_OK:
        return None
    try:
        if path and os.path.exists(path):
            img = Image.open(path).convert("RGBA").resize((64, 64), Image.LANCZOS)
        else:
            img = _load_icon()
        if img is None:
            return None
        import io
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return None


# ---------------- HELPERS ----------------
def has_internet(timeout=2):
    try:
        requests.get(DDG_URL, timeout=timeout,
                     headers={"User-Agent": USER_AGENT})
        return True
    except Exception:
        return False


SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def one_sentence(text, max_len=200):
    if not text:
        return ""
    t = text.strip().replace("\n", " ")
    t = re.sub(r"^[\s•\-*]+", "", t)
    parts = SENTENCE_END.split(t, maxsplit=1)
    first = parts[0].strip()
    if first and first[-1] not in ".!?":
        first += "."
    if len(first) > max_len:
        first = first[:max_len - 1].rsplit(" ", 1)[0] + "…"
    return first


# ---------------- MATH NORMALIZATION ----------------
_SUP = {"⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4",
        "⁵": "5", "⁶": "6", "⁷": "7", "⁸": "8", "⁹": "9", "⁻": "-"}


def _replace_superscripts(s):
    def repl(m):
        return "**" + "".join(_SUP[c] for c in m.group(0))
    return re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+", repl, s)


_MATH_TRANS = str.maketrans(
    "𝑎𝑏𝑐𝑑𝑒𝑓𝑔ℎ𝑖𝑗𝑘𝑙𝑚𝑛𝑜𝑝𝑞𝑟𝑠𝑡𝑢𝑣𝑤𝑥𝑦𝑧"
    "𝐴𝐵𝐶𝐷𝐸𝐹𝐺𝐻𝐼𝐽𝐾𝐿𝑀𝑁𝑂𝑃𝑄𝑅𝑆𝑇𝑈𝑉𝑊𝑋𝑌𝑍",
    "abcdefghijklmnopqrstuvwxyz"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
)


def _replace_unicode_letters(s):
    s = s.translate(_MATH_TRANS)
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    for start in (0x1D400, 0x1D5A0, 0x1D670):
        for i in range(52):
            ch = chr(start + i)
            if ch in s:
                s = s.replace(ch, alphabet[i])
    return s


def normalize_math(text):
    s = text.strip()
    s = _replace_unicode_letters(s)
    s = _replace_superscripts(s)
    s = s.replace("×", "*").replace("·", "*").replace("⋅", "*").replace("∗", "*")
    s = s.replace("÷", "/").replace("∶", ":")
    s = s.replace("−", "-").replace("–", "-").replace("—", "-")
    s = s.replace("π", "pi").replace("∞", "oo")
    s = re.sub(r"√\s*\(([^)]+)\)", lambda m: f"sqrt({m.group(1)})", s)
    s = re.sub(r"√\s*([0-9]+\.?[0-9]*|[a-zA-Z])",
               lambda m: f"sqrt({m.group(1).strip()})", s)
    s = re.sub(r"(?<=\d)\s*[xX]\s*(?=\d)", "*", s)
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)
    s = re.sub(r"(?<=\d)\s*:\s*(?=\d)", "/", s)
    return s


# ---------------- MATH (SymPy) ----------------
try:
    import sympy as sp
    _SYMPY_OK = True
except Exception:
    _SYMPY_OK = False

MATH_CHARS = re.compile(r"[0-9]")
MATH_OPS   = re.compile(r"[+\-*/^()=×÷·⋅√π∞:]|sqrt|sin|cos|tan|log|ln|exp|pi|e\b")

_FUNCS = ("sqrt", "sin", "cos", "tan", "log", "ln", "exp",
          "abs", "pi", "oo", "asin", "acos", "atan")


def _try_sympify(expr_str):
    try:
        if len(expr_str) > 120:
            return None, "too long"
        expr = sp.sympify(expr_str, evaluate=True)
        return expr, None
    except Exception as e:
        return None, str(e)


def _format_solutions(solutions, var="x"):
    if not solutions:
        return None
    if isinstance(solutions, dict):
        return ", ".join(f"{k} = {v}" for k, v in solutions.items())
    if isinstance(solutions, list):
        return f"{var} = " + ", ".join(str(s) for s in solutions)
    return f"{var} = {solutions}"


def _safe_implicit_mult(expr_s):
    masked = expr_s
    placeholders = {}
    for i, fn in enumerate(_FUNCS):
        token = f"__FN{i}__"
        if fn in masked:
            masked = masked.replace(fn, token)
            placeholders[token] = fn
    masked = re.sub(r"(\d)\s*\(", r"\1*(", masked)
    masked = re.sub(r"(?<=\d)\s*(?=[a-zA-Z(])", "*", masked)
    masked = re.sub(r"(?<=[)])\s*(?=[a-zA-Z(])", "*", masked)
    for token, fn in placeholders.items():
        masked = masked.replace(token, fn)
    return masked


def solve_math(text):
    if not _SYMPY_OK:
        return None
    raw = text.strip()
    if not raw:
        return None
    t = normalize_math(raw)
    if not MATH_CHARS.search(t) and not MATH_OPS.search(t):
        return None

    cleaned = re.sub(
        r"^(what\s+is|what's|how\s+much\s+is|calculate|compute|"
        r"evaluate|find|simplify|solve|expand|factor)\s+",
        "", t, flags=re.I,
    ).strip(" ?.")

    m = re.match(r"solve\s+(.+)", cleaned, re.I)
    if m:
        eq = m.group(1).strip().replace("^", "**")
        try:
            if "=" in eq:
                lhs_s, rhs_s = eq.split("=", 1)
                lhs, _ = _try_sympify(lhs_s.strip())
                rhs, _ = _try_sympify(rhs_s.strip())
                if lhs is not None and rhs is not None:
                    syms = sorted(lhs.free_symbols | rhs.free_symbols,
                                  key=lambda s: s.name)
                    if syms:
                        sols = sp.solve(sp.Eq(lhs, rhs), syms[0])
                        out = _format_solutions(sols, syms[0].name)
                        if out:
                            return out
            else:
                expr, _ = _try_sympify(eq)
                if expr is not None:
                    syms = sorted(expr.free_symbols, key=lambda s: s.name)
                    if syms:
                        sols = sp.solve(expr, syms[0])
                        out = _format_solutions(sols, syms[0].name)
                        if out:
                            return out
        except Exception:
            pass

    m = re.match(r"(?:derivative\s+of|differentiate|d/dx\s+of)\s+(.+)",
                 cleaned, re.I)
    if m:
        try:
            expr, _ = _try_sympify(m.group(1).strip().replace("^", "**"))
            if expr is not None:
                syms = sorted(expr.free_symbols, key=lambda s: s.name)
                x = syms[0] if syms else sp.Symbol("x")
                return f"d/d{x.name} = {sp.diff(expr, x)}"
        except Exception:
            pass

    m = re.match(r"(?:integrate|integral\s+of)\s+(.+)", cleaned, re.I)
    if m:
        try:
            expr, _ = _try_sympify(m.group(1).strip().replace("^", "**"))
            if expr is not None:
                syms = sorted(expr.free_symbols, key=lambda s: s.name)
                x = syms[0] if syms else sp.Symbol("x")
                return f"∫ = {sp.integrate(expr, x)} + C"
        except Exception:
            pass

    m = re.match(r"limit\s+of\s+(.+?)\s+as\s+([a-z])\s*->\s*(\S+)",
                 cleaned, re.I)
    if m:
        try:
            var = sp.Symbol(m.group(2))
            pt_raw = m.group(3).strip()
            pt = sp.oo if pt_raw.lower() in ("inf", "infinity", "∞", "oo") else sp.sympify(pt_raw)
            expr, _ = _try_sympify(m.group(1).strip().replace("^", "**"))
            if expr is not None:
                return f"limit = {sp.limit(expr, var, pt)}"
        except Exception:
            pass

    m = re.match(r"(expand|factor|simplify)\s+(.+)", cleaned, re.I)
    if m:
        try:
            op = m.group(1).lower()
            expr, _ = _try_sympify(m.group(2).strip().replace("^", "**"))
            if expr is not None:
                if op == "expand":
                    return f"= {sp.expand(expr)}"
                if op == "factor":
                    return f"= {sp.factor(expr)}"
                return f"= {sp.simplify(expr)}"
        except Exception:
            pass

    m = re.match(r"([0-9.]+)\s*%\s*of\s*([0-9.]+)", cleaned, re.I)
    if m:
        try:
            pct, val = float(m.group(1)), float(m.group(2))
            result = pct / 100.0 * val
            result_s = str(int(result)) if result.is_integer() else str(result)
            return f"= {result_s}"
        except Exception:
            pass

    expr_s = cleaned.replace("^", "**")
    expr_s = _safe_implicit_mult(expr_s)
    expr_s = expr_s.rstrip("=").strip()

    if "=" in expr_s and MATH_OPS.search(expr_s):
        try:
            lhs_s, rhs_s = expr_s.split("=", 1)
            lhs, _ = _try_sympify(lhs_s.strip())
            rhs, _ = _try_sympify(rhs_s.strip())
            if lhs is not None and rhs is not None:
                syms = sorted(lhs.free_symbols | rhs.free_symbols,
                              key=lambda s: s.name)
                if syms:
                    sols = sp.solve(sp.Eq(lhs, rhs), syms[0])
                    out = _format_solutions(sols, syms[0].name)
                    if out:
                        return out
        except Exception:
            pass
        return None

    if expr_s and MATH_OPS.search(expr_s):
        expr, _ = _try_sympify(expr_s)
        if expr is not None:
            try:
                simplified = sp.simplify(expr)
                if expr.free_symbols and str(simplified) == str(expr):
                    return None
                return f"= {simplified}"
            except Exception:
                pass

    return None


# ---------------- ANSWER LOOKUP ----------------
def _clean_for_search(query):
    q = query.strip().rstrip("?.!").strip()
    q = re.sub(
        r"^(who\s+is|who's|what\s+is|what's|what\s+are|where\s+is|"
        r"when\s+is|when\s+was|why\s+is|how\s+is|who\s+was|what\s+was|"
        r"define|definition\s+of|meaning\s+of)\s+",
        "", q, flags=re.I,
    ).strip()
    return q


def _wikipedia_lookup(query):
    try:
        r = requests.get(
            WIKI_URL,
            params={
                "action": "query", "format": "json",
                "prop": "extracts", "exintro": 1, "explaintext": 1,
                "redirects": 1, "titles": query,
            },
            headers={"User-Agent": USER_AGENT},
            timeout=6,
        )
        pages = r.json().get("query", {}).get("pages", {})
        for page in pages.values():
            if "missing" in page:
                continue
            extract = (page.get("extract") or "").strip()
            if extract:
                return one_sentence(extract), extract
        return None, None
    except Exception:
        return None, None


def _wikipedia_search(query):
    try:
        r = requests.get(
            WIKI_URL,
            params={
                "action": "query", "format": "json",
                "list": "search", "srsearch": query, "srlimit": 1,
            },
            headers={"User-Agent": USER_AGENT},
            timeout=6,
        )
        hits = r.json().get("query", {}).get("search", [])
        if not hits:
            return None, None
        return _wikipedia_lookup(hits[0]["title"])
    except Exception:
        return None, None


def _ddg_abstract(query):
    try:
        r = requests.get(
            DDG_URL,
            params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
            headers={"User-Agent": USER_AGENT},
            timeout=6,
        )
        data = r.json()
        for key in ("AbstractText", "Answer", "Definition"):
            val = (data.get(key) or "").strip()
            if val:
                return one_sentence(val), val
        return None, None
    except Exception:
        return None, None


def get_short_answer(query):
    if not query or not query.strip():
        return None, None
    if not has_internet():
        return "[No internet connection]", None

    cleaned = _clean_for_search(query)

    short, full = _wikipedia_lookup(cleaned)
    if short:
        return short, full
    short, full = _wikipedia_search(cleaned)
    if short:
        return short, full
    short, full = _ddg_abstract(query)
    if short:
        return short, full
    return None, None


# ---------------- CLIPBOARD ----------------
def capture_selection():
    global last_clipboard
    try:
        try:
            old_clip = pyperclip.paste()
        except Exception:
            old_clip = ""
        try:
            pyperclip.copy("")
        except Exception:
            pass
        keyboard.send("ctrl+c")
        time.sleep(0.12)
        try:
            text = pyperclip.paste()
        except Exception:
            text = ""
        try:
            pyperclip.copy(old_clip)
        except Exception:
            pass
        if text and text != last_clipboard:
            last_clipboard = text
            return text
        return ""
    except Exception:
        return ""


# ---------------- OVERLAY (child process) ----------------
def _compute_geometry(pos, sw, sh, w, h):
    margin = 30
    pos = (pos or "bottom-right").lower().strip()
    if pos == "top-left":
        return margin, margin
    if pos == "top-center":
        return (sw - w) // 2, margin
    if pos == "top-right":
        return sw - w - margin, margin
    if pos == "bottom-left":
        return margin, sh - h - 60
    if pos == "bottom-center":
        return (sw - w) // 2, sh - h - 60
    if pos == "bottom-right":
        return sw - w - margin, sh - h - 60
    if pos == "center":
        return (sw - w) // 2, (sh - h) // 2
    return sw - w - margin, sh - h - 60


def overlay_process_main(q, initial_position="bottom-right",
                         initial_icon=None, initial_opacity=0.55):
    root = tk.Tk()
    root.withdraw()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.attributes("-alpha", float(initial_opacity))
    root.configure(bg=BG_DARK)

    label = tk.Label(
        root, text="", bg=BG_DARK, fg="#d0d0d0",
        font=tkfont.Font(family="Segoe UI", size=10),
        justify="left", wraplength=400, padx=10, pady=6,
    )
    label.pack()

    state = {
        "position": initial_position,
        "hide_id": None,
        "icon": initial_icon,
        "opacity": float(initial_opacity),
    }
    icon_ref = {"photo": None}

    def apply_window_icon(path):
        png = _icon_png_for_tk(path)
        if png:
            try:
                icon_ref["photo"] = tk.PhotoImage(data=png)
                root.iconphoto(True, icon_ref["photo"])
            except Exception:
                pass

    if initial_icon:
        apply_window_icon(initial_icon)

    def hide():
        try:
            root.withdraw()
        except Exception:
            pass

    def show(text):
        try:
            sw = root.winfo_screenwidth()
            sh = root.winfo_screenheight()
            label.config(text=text)
            root.update_idletasks()
            w = label.winfo_reqwidth()
            h = label.winfo_reqheight()
            x, y = _compute_geometry(state["position"], sw, sh, w, h)
            root.geometry(f"+{x}+{y}")
            root.deiconify()
            if state["hide_id"]:
                root.after_cancel(state["hide_id"])
            state["hide_id"] = root.after(int(OVERLAY_DURATION * 1000), hide)
        except Exception:
            pass

    def set_opacity(value):
        try:
            v = max(0, min(100, int(value)))
            state["opacity"] = v / 100.0
            root.attributes("-alpha", state["opacity"])
        except Exception:
            pass

    def poll_queue():
        try:
            while True:
                msg = q.get_nowait()
                if msg is None:
                    root.quit()
                    return
                if isinstance(msg, tuple) and len(msg) == 2:
                    if msg[0] == "pos":
                        state["position"] = msg[1]
                    elif msg[0] == "icon":
                        state["icon"] = msg[1]
                        apply_window_icon(msg[1])
                    elif msg[0] == "opacity":
                        set_opacity(msg[1])
                else:
                    show(msg)
        except Exception:
            pass
        root.after(100, poll_queue)

    root.after(100, poll_queue)
    try:
        root.mainloop()
    except Exception:
        pass


class OverlayHandle:
    def __init__(self, q, proc):
        self.q = q
        self.proc = proc

    def show(self, text):
        try:
            self.q.put(text)
        except Exception:
            pass

    def set_position(self, pos):
        try:
            self.q.put(("pos", pos))
        except Exception:
            pass

    def set_icon(self, path):
        try:
            self.q.put(("icon", path))
        except Exception:
            pass

    def set_opacity(self, value):
        try:
            self.q.put(("opacity", int(value)))
        except Exception:
            pass

    def stop(self):
        try:
            self.q.put(None)
        except Exception:
            pass
        try:
            self.proc.join(timeout=2)
            if self.proc.is_alive():
                self.proc.terminate()
        except Exception:
            pass


def start_overlay_process(position="bottom-right", icon_path=None, opacity=0.55):
    q = mp.Queue()
    proc = mp.Process(target=overlay_process_main,
                      args=(q, position, icon_path, opacity), daemon=True)
    proc.start()
    return OverlayHandle(q, proc)


# ---------------- WORKER ----------------
def handle_selection():
    global running, enabled
    if not running or not enabled:
        return

    text = capture_selection()
    if not text or not text.strip():
        return

    query = text.strip().replace("\n", " ")
    if len(query) > 300:
        query = query[:300]

    math_ans = solve_math(query)
    if math_ans:
        write_log("[🧮 Math]", query, math_ans)
        if overlay is not None:
            overlay.show(f"🧮 {query[:120]}\n\n{math_ans}")
        return

    short, full = get_short_answer(query)
    if not short:
        return
    write_log("[📝 Text]", query, short, full)
    if overlay is not None:
        overlay.show(f"❓ {query[:120]}\n\n💡 {short}")


def on_mouse_release(_event):
    if not running or not enabled:
        return
    threading.Timer(SELECTION_DELAY, handle_selection).start()


# ---------------- DOUBLE-KEY EXIT ----------------
def _exit_key_name():
    global exit_key
    if not exit_key:
        return "alt"
    k = exit_key.lower()
    if k in ("alt", "ctrl", "shift", "esc", "escape"):
        return k
    return k


def restart_exit_watcher():
    global _exit_watcher_gen
    _exit_watcher_gen += 1
    gen = _exit_watcher_gen

    def _watch():
        global last_exit_press, running
        key = _exit_key_name()
        if not key:
            return
        try:
            keyboard.is_pressed(key)
        except Exception:
            return
        while running and gen == _exit_watcher_gen:
            try:
                if keyboard.is_pressed(key):
                    now = time.time()
                    if now - last_exit_press < DOUBLE_KEY_WINDOW:
                        running = False
                        _request_full_quit()
                        break
                    last_exit_press = now
                    while keyboard.is_pressed(key) and running and gen == _exit_watcher_gen:
                        time.sleep(0.05)
                time.sleep(0.03)
            except Exception:
                break

    threading.Thread(target=_watch, daemon=True).start()


def _request_full_quit():
    root = _refs.get("root")
    if root is not None:
        try:
            root.after(0, _do_full_quit)
            return
        except Exception:
            pass
    _do_full_quit()


def _do_full_quit():
    stop_services()
    try:
        if _refs.get("tray") is not None:
            _refs["tray"].stop()
    except Exception:
        pass
    try:
        root = _refs.get("root")
        if root is not None:
            root.quit()
            root.destroy()
    except Exception:
        pass
    os._exit(0)


# ---------------- SERVICES ----------------
def start_services():
    global overlay, _services_started
    if _services_started:
        return
    _services_started = True

    overlay = start_overlay_process(
        overlay_position,
        current_icon_path,
        overlay_opacity / 100.0,
    )
    time.sleep(0.5)

    def _on_click(x, y, button, pressed):
        if not pressed:
            on_mouse_release(None)

    listener = mouse.Listener(on_click=_on_click)
    listener.start()

    restart_exit_watcher()


def stop_services():
    global running, overlay
    running = False
    try:
        if overlay is not None:
            overlay.stop()
    except Exception:
        pass


# ---------------- TOGGLE (thread-safe) ----------------
def _apply_enabled(flag):
    global enabled
    enabled = bool(flag)

    app = _refs.get("app")
    if app is not None:
        try:
            app.refresh_toggle_button()
        except Exception:
            pass

    tray = _refs.get("tray")
    if tray is not None:
        try:
            tray.icon = _load_icon(disabled=not enabled)
            tray.title = f"{APP_NAME_UPPER} (DISABLED)" if not enabled else APP_NAME_UPPER
            try:
                tray.update_menu()
            except Exception:
                pass
        except Exception:
            pass


def request_toggle():
    root = _refs.get("root")
    if root is not None:
        try:
            root.after(0, lambda: _apply_enabled(not enabled))
            return
        except Exception:
            pass
    _apply_enabled(not enabled)


def request_set_enabled(flag):
    root = _refs.get("root")
    if root is not None:
        try:
            root.after(0, lambda: _apply_enabled(flag))
            return
        except Exception:
            pass
    _apply_enabled(flag)


# ---------------- ICON CHANGE ----------------
def apply_new_icon(path):
    global current_icon_path
    current_icon_path = path

    app = _refs.get("app")
    if app is not None:
        try:
            app.refresh_window_icon()
        except Exception:
            pass

    tray = _refs.get("tray")
    if tray is not None:
        try:
            tray.icon = _load_icon(disabled=not enabled)
            try:
                tray.update_menu()
            except Exception:
                pass
        except Exception:
            pass

    if overlay is not None:
        try:
            overlay.set_icon(path)
        except Exception:
            pass


def request_apply_icon(path):
    root = _refs.get("root")
    if root is not None:
        try:
            root.after(0, lambda: apply_new_icon(path))
            return
        except Exception:
            pass
    apply_new_icon(path)


# ---------------- EXIT KEY CHANGE ----------------
def apply_exit_key(key):
    global exit_key
    if key is None:
        exit_key = None
    else:
        key = key.strip()
        exit_key = key[0] if key else None
    restart_exit_watcher()


def request_apply_exit_key(key):
    root = _refs.get("root")
    if root is not None:
        try:
            root.after(0, lambda: apply_exit_key(key))
            return
        except Exception:
            pass
    apply_exit_key(key)


# ---------------- OPACITY CHANGE ----------------
def apply_opacity(value):
    global overlay_opacity
    try:
        v = max(0, min(100, int(value)))
    except Exception:
        v = 55
    overlay_opacity = v
    if overlay is not None:
        try:
            overlay.set_opacity(v)
        except Exception:
            pass
    cfg = _load_cfg()
    cfg["opacity"] = v
    _save_cfg(cfg)


def request_apply_opacity(value):
    root = _refs.get("root")
    if root is not None:
        try:
            root.after(0, lambda: apply_opacity(value))
            return
        except Exception:
            pass
    apply_opacity(value)


# ---------------- POSITION CHANGE ----------------
def apply_position(pos):
    global overlay_position
    pos = (pos or "bottom-right").lower().strip()
    overlay_position = pos
    if overlay is not None:
        try:
            overlay.set_position(pos)
        except Exception:
            pass
    cfg = _load_cfg()
    cfg["position"] = pos
    _save_cfg(cfg)


def request_apply_position(pos):
    root = _refs.get("root")
    if root is not None:
        try:
            root.after(0, lambda: apply_position(pos))
            return
        except Exception:
            pass
    apply_position(pos)


# ---------------- GUI + TRAY ----------------
class LauncherApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.configure(bg=BG_DARK)
        self.root.geometry("380x720")
        self.root.resizable(False, False)

        self._icon_photo_ref = None
        self.refresh_window_icon()

        tk.Label(
            self.root, text=APP_NAME,
            bg=BG_DARK, fg=FG_TEXT,
            font=tkfont.Font(family="Segoe UI", size=14, weight="bold"),
        ).pack(pady=(14, 4))

        tk.Label(
            self.root, text="HIGHLIGHT TEXT TO GET A SHORT ANSWER",
            bg=BG_DARK, fg=FG_MUTED,
            font=tkfont.Font(family="Segoe UI", size=9),
        ).pack(pady=(0, 16))

        # --- Position ---
        tk.Label(
            self.root, text="OVERLAY POSITION",
            bg=BG_DARK, fg=FG_LABEL,
            font=tkfont.Font(family="Segoe UI", size=10),
        ).pack()

        self.pos_var = tk.StringVar(value="BOTTOM-RIGHT")
        self.pos_combo = ttk.Combobox(
            self.root,
            textvariable=self.pos_var,
            values=[name for name, _ in POSITIONS],
            state="readonly",
            width=22,
            justify="center",
        )
        self.pos_combo.pack(pady=(6, 18))
        self.pos_combo.bind("<<ComboboxSelected>>", self._position_changed)

        # --- Opacity ---
        tk.Label(
            self.root, text="OVERLAY OPACITY",
            bg=BG_DARK, fg=FG_LABEL,
            font=tkfont.Font(family="Segoe UI", size=10),
        ).pack()

        self.opacity_var = tk.StringVar(value="55")
        self.opacity_combo = ttk.Combobox(
            self.root,
            textvariable=self.opacity_var,
            values=OPACITY_OPTIONS,
            state="readonly",
            width=10,
            justify="center",
        )
        self.opacity_combo.pack(pady=(6, 18))
        self.opacity_combo.bind("<<ComboboxSelected>>", self._opacity_changed)

        # --- Log results ---
        tk.Label(
            self.root, text="LOG RESULTS (Optional)",
            bg=BG_DARK, fg=FG_LABEL,
            font=tkfont.Font(family="Segoe UI", size=10),
        ).pack()

        log_frame = tk.Frame(self.root, bg=BG_DARK)
        log_frame.pack(pady=(6, 4))

        self.log_var = tk.StringVar(value="")
        tk.Entry(
            log_frame, textvariable=self.log_var,
            width=26, justify="center",
            bg=BG_ENTRY, fg="#d0d0d0",
            insertbackground="#d0d0d0",
            relief="flat", font=tkfont.Font(family="Segoe UI", size=9),
        ).pack(side="left", padx=(0, 6), ipady=3)

        self._make_button(
            log_frame, "BROWSE", width=8,
            bg=BTN_BLUE, hover=BTN_BLUE_HOVER,
            command=self.browse_log_clicked,
        ).pack(side="left")

        self._make_button(
            self.root, "CLEAR LOG PATH (No Logs)", width=24,
            bg=BTN_RED, hover=BTN_RED_HOVER,
            command=self.clear_log_clicked,
        ).pack(pady=(0, 18))

        # --- Custom icon ---
        tk.Label(
            self.root, text="CUSTOM ICON (Optional)",
            bg=BG_DARK, fg=FG_LABEL,
            font=tkfont.Font(family="Segoe UI", size=10),
        ).pack()

        icon_frame = tk.Frame(self.root, bg=BG_DARK)
        icon_frame.pack(pady=(6, 4))

        self.icon_var = tk.StringVar(value="")
        tk.Entry(
            icon_frame, textvariable=self.icon_var,
            width=26, justify="center",
            bg=BG_ENTRY, fg="#d0d0d0",
            insertbackground="#d0d0d0",
            relief="flat", font=tkfont.Font(family="Segoe UI", size=9),
        ).pack(side="left", padx=(0, 6), ipady=3)

        self._make_button(
            icon_frame, "BROWSE", width=8,
            bg=BTN_BLUE, hover=BTN_BLUE_HOVER,
            command=self.browse_icon_clicked,
        ).pack(side="left")

        self._make_button(
            self.root, "CLEAR ICON (Default)", width=24,
            bg=BTN_RED, hover=BTN_RED_HOVER,
            command=self.clear_icon_clicked,
        ).pack(pady=(0, 18))

        # --- Exit key ---
        tk.Label(
            self.root, text="EXIT KEY (PRESS TWICE)  ·  BLANK = ALT",
            bg=BG_DARK, fg=FG_LABEL,
            font=tkfont.Font(family="Segoe UI", size=10),
        ).pack()

        self.exit_key_var = tk.StringVar(value="")
        self.exit_key_entry = tk.Entry(
            self.root, textvariable=self.exit_key_var,
            width=6, justify="center",
            bg=BG_ENTRY, fg="#d0d0d0",
            insertbackground="#d0d0d0",
            relief="flat", font=tkfont.Font(family="Consolas", size=11),
        )
        self.exit_key_entry.pack(pady=(6, 8), ipady=4)

        self._make_button(
            self.root, "APPLY EXIT KEY", width=20,
            bg=BTN_BLUE, hover=BTN_BLUE_HOVER,
            command=self.apply_exit_key_clicked,
        ).pack(pady=(0, 18))

        # --- Toggle ---
        self.toggle_btn = self._make_button(
            self.root, "", width=26,
            bg=BTN_GREEN, hover=BTN_GREEN_HOVER,
            command=self.toggle_clicked,
        )
        self.toggle_btn.pack(pady=(0, 18))

        # --- Start / Quit ---
        btn_frame = tk.Frame(self.root, bg=BG_DARK)
        btn_frame.pack()

        self._make_button(
            btn_frame, "START", width=12,
            bg=BTN_GREEN, hover=BTN_GREEN_HOVER,
            command=self.start_clicked,
        ).pack(side="left", padx=6)

        self._make_button(
            btn_frame, "QUIT", width=12,
            bg=BTN_GRAY, hover=BTN_GRAY_HOVER,
            command=self.quit_clicked,
        ).pack(side="left", padx=6)

        # --- Status ---
        self.status = tk.Label(
            self.root, text="",
            bg=BG_DARK, fg=FG_STATUS_OK,
            font=tkfont.Font(family="Segoe UI", size=7),
            anchor="center",
            width=60,
        )
        self.status.pack(pady=(16, 0), padx=10, fill="x")

        self.tray_icon = None

        self.root.protocol("WM_DELETE_WINDOW", self.hide_to_tray)
        self.root.bind("<Unmap>", self._on_unmap)

        _refs["app"] = self
        _refs["root"] = self.root

        if _TRAY_OK:
            self._setup_tray()

        self.refresh_toggle_button()
        self._load_saved_cfg()

        try:
            restart_exit_watcher()
        except Exception:
            pass

    # ---- handlers ----
    def _position_changed(self, _event=None):
        pos = self._position_value()
        request_apply_position(pos)
        self._update_status()

    def _opacity_changed(self, _event=None):
        global overlay_opacity
        raw = self.opacity_var.get().strip()
        try:
            v = int(raw)
        except Exception:
            v = 55
        overlay_opacity = v
        request_apply_opacity(v)
        self._update_status()

    @staticmethod
    def _make_button(parent, text, width, bg, hover, command):
        btn = tk.Button(
            parent, text=text, width=width,
            bg=bg, fg="white",
            activebackground=hover, activeforeground="white",
            relief="flat", cursor="hand2",
            command=command,
        )
        btn.bind("<Enter>", lambda e, b=btn, h=hover: b.config(bg=h))
        btn.bind("<Leave>", lambda e, b=btn, c=bg: b.config(bg=c))
        return btn

    def refresh_window_icon(self):
        png = _icon_png_for_tk(current_icon_path)
        if not png:
            return
        try:
            self._icon_photo_ref = tk.PhotoImage(data=png)
            self.root.iconphoto(True, self._icon_photo_ref)
        except Exception:
            pass

    def _load_saved_cfg(self):
        global log_folder, current_icon_path, exit_key, overlay_opacity, overlay_position
        cfg = _load_cfg()

        saved_pos = cfg.get("position")
        if saved_pos:
            for name, value in POSITIONS:
                if value == saved_pos:
                    self.pos_var.set(name)
                    overlay_position = value
                    break

        saved_log = cfg.get("log_folder")
        if saved_log and os.path.isdir(saved_log):
            log_folder = saved_log
            self.log_var.set(saved_log)
        else:
            log_folder = None
            self.log_var.set("")

        saved_icon = cfg.get("icon_path")
        if saved_icon and os.path.exists(saved_icon):
            current_icon_path = saved_icon
            self.icon_var.set(saved_icon)
            try:
                self.refresh_window_icon()
                if self.tray_icon is not None:
                    self.tray_icon.icon = _load_icon(disabled=not enabled)
            except Exception:
                pass
        else:
            current_icon_path = None
            self.icon_var.set("")

        saved_key = cfg.get("exit_key")
        if saved_key:
            exit_key = saved_key
            self.exit_key_var.set(saved_key)
        else:
            exit_key = None
            self.exit_key_var.set("")

        saved_opacity = cfg.get("opacity")
        if isinstance(saved_opacity, (int, float)):
            v = max(0, min(100, int(saved_opacity)))
            if v not in (0, 55, 100):
                if v <= 27:
                    v = 0
                elif v <= 77:
                    v = 55
                else:
                    v = 100
            overlay_opacity = v
            try:
                self.opacity_var.set(str(v))
            except Exception:
                pass

        self._update_status()

    def _position_value(self):
        name = self.pos_var.get()
        for n, v in POSITIONS:
            if n == name:
                return v
        return "bottom-right"

    def _update_status(self):
        try:
            if enabled:
                state = "RUNNING" if _services_started else "READY"
                log_state = "LOGGING ON" if log_folder else "NO LOG"
                key = exit_key if exit_key else "ALT"
                self.status.config(
                    text=f"{state} → {self._position_value().upper()} "
                         f"({log_state}) · EXIT: {key.upper()}×2 · "
                         f"OPACITY: {overlay_opacity}",
                    fg=FG_STATUS_OK,
                )
            else:
                self.status.config(
                    text="DISABLED — HIGHLIGHTS IGNORED",
                    fg=FG_STATUS_WRN,
                )
        except Exception:
            pass

    def refresh_toggle_button(self):
        try:
            if enabled:
                self.toggle_btn.config(
                    text="● ENABLED  (CLICK TO DISABLE)",
                    bg=BTN_GREEN,
                    activebackground=BTN_GREEN_HOVER,
                )
                self.toggle_btn.bind(
                    "<Enter>", lambda e: self.toggle_btn.config(bg=BTN_GREEN_HOVER))
                self.toggle_btn.bind(
                    "<Leave>", lambda e: self.toggle_btn.config(bg=BTN_GREEN))
            else:
                self.toggle_btn.config(
                    text="○ DISABLED  (CLICK TO ENABLE)",
                    bg=BTN_RED,
                    activebackground=BTN_RED_HOVER,
                )
                self.toggle_btn.bind(
                    "<Enter>", lambda e: self.toggle_btn.config(bg=BTN_RED_HOVER))
                self.toggle_btn.bind(
                    "<Leave>", lambda e: self.toggle_btn.config(bg=BTN_RED))
            self._update_status()
        except Exception:
            pass

    # ---- log folder ----
    def browse_log_clicked(self):
        global log_folder
        initial = log_folder or _app_dir()
        folder = filedialog.askdirectory(
            title="CHOOSE LOG FOLDER",
            initialdir=initial,
            mustexist=True,
        )
        if folder:
            log_folder = folder
            self.log_var.set(folder)
            cfg = _load_cfg()
            cfg["log_folder"] = folder
            _save_cfg(cfg)
            self._update_status()

    def clear_log_clicked(self):
        global log_folder
        log_folder = None
        self.log_var.set("")
        cfg = _load_cfg()
        if "log_folder" in cfg:
            del cfg["log_folder"]
            _save_cfg(cfg)
        self._update_status()

    # ---- icon ----
    def browse_icon_clicked(self):
        global current_icon_path
        initial = os.path.dirname(current_icon_path) if current_icon_path else _app_dir()
        path = filedialog.askopenfilename(
            title="CHOOSE ICON (.ICO)",
            initialdir=initial,
            filetypes=[("Icon files", "*.ico"), ("All files", "*.*")],
        )
        if not path:
            return
        self.icon_var.set(path)
        cfg = _load_cfg()
        cfg["icon_path"] = path
        _save_cfg(cfg)
        request_apply_icon(path)

    def clear_icon_clicked(self):
        global current_icon_path
        current_icon_path = None
        self.icon_var.set("")
        cfg = _load_cfg()
        if "icon_path" in cfg:
            del cfg["icon_path"]
            _save_cfg(cfg)
        request_apply_icon(None)

    # ---- exit key ----
    def apply_exit_key_clicked(self):
        global exit_key
        raw = self.exit_key_var.get().strip()
        key = raw[0] if raw else None
        exit_key = key
        cfg = _load_cfg()
        if key:
            cfg["exit_key"] = key
        else:
            if "exit_key" in cfg:
                del cfg["exit_key"]
        _save_cfg(cfg)
        request_apply_exit_key(key)
        self._update_status()

    # ---- tray ----
    def _setup_tray(self):
        icon_img = _load_icon(disabled=not enabled)
        if icon_img is None:
            return

        def on_show(icon, item):
            try:
                self.root.after(0, self.show_window)
            except Exception:
                pass

        def on_toggle(icon, item):
            request_toggle()

        def on_quit(icon, item):
            try:
                self.root.after(0, self.quit_clicked)
            except Exception:
                pass

        menu = pystray.Menu(
            pystray.MenuItem("SHOW", on_show, default=True),
            pystray.MenuItem(
                lambda item: "DISABLE" if enabled else "ENABLE",
                on_toggle,
            ),
            pystray.MenuItem("QUIT", on_quit),
        )
        self.tray_icon = pystray.Icon(
            "ermitanyo", icon_img, APP_NAME_UPPER, menu
        )
        _refs["tray"] = self.tray_icon

    def _ensure_tray_running(self):
        if self.tray_icon is None:
            return
        if _refs.get("tray_running"):
            return
        _refs["tray_running"] = True

        def _run():
            try:
                self.tray_icon.run()
            except Exception:
                _refs["tray_running"] = False

        threading.Thread(target=_run, daemon=True).start()

    def _on_unmap(self, event):
        if event.widget == self.root:
            try:
                if self.root.state() == "iconic":
                    self.hide_to_tray()
            except Exception:
                pass

    def hide_to_tray(self):
        try:
            self.root.withdraw()
        except Exception:
            pass
        self._ensure_tray_running()

    def show_window(self):
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
            self._update_status()
        except Exception:
            pass

    # ---- buttons ----
    def toggle_clicked(self):
        request_toggle()

    def start_clicked(self):
        global overlay_position, overlay
        overlay_position = self._position_value()
        self.status.config(text="STARTING...", fg=FG_STATUS_OK)
        self.root.update_idletasks()
        try:
            start_services()
            if overlay is not None:
                overlay.set_position(overlay_position)
                overlay.set_icon(current_icon_path)
                overlay.set_opacity(overlay_opacity)
        except Exception as e:
            self.status.config(text=f"ERROR: {e}", fg=FG_STATUS_ERR)
            return

        request_set_enabled(True)
        self._update_status()
        self.root.after(400, self.hide_to_tray)

    def quit_clicked(self):
        stop_services()
        try:
            if self.tray_icon is not None:
                self.tray_icon.stop()
        except Exception:
            pass
        try:
            self.root.quit()
            self.root.destroy()
        except Exception:
            pass
        sys.exit(0)

    def run(self):
        self.root.mainloop()


# ---------------- MAIN ----------------
def main():
    app = LauncherApp()
    app.run()


if __name__ == "__main__":
    mp.freeze_support()
    # Mutex guard now runs ONLY for the true parent process —
    # multiprocessing children exit inside freeze_support() before reaching this.
    _single_instance_guard()
    try:
        main()
    except Exception as e:
        try:
            with open(os.path.join(_app_dir(), "ermitanyo_error.log"),
                      "a", encoding="utf-8") as f:
                f.write(f"[Fatal] {type(e).__name__}: {e}\n")
        except Exception:
            pass
        sys.exit(1)