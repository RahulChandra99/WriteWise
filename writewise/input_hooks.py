"""Global keyboard + mouse hooks (pynput, works on Windows and macOS):
hotkeys, autocorrect feed, the selection bubble and modifier + right-click."""
import time

from pynput import keyboard, mouse

from . import platform_io as pio

MOD_NAMES = {
    keyboard.Key.ctrl: "ctrl", keyboard.Key.ctrl_l: "ctrl", keyboard.Key.ctrl_r: "ctrl",
    keyboard.Key.shift: "shift", keyboard.Key.shift_l: "shift", keyboard.Key.shift_r: "shift",
    keyboard.Key.alt: "alt", keyboard.Key.alt_l: "alt", keyboard.Key.alt_r: "alt",
    keyboard.Key.cmd: "cmd", keyboard.Key.cmd_l: "cmd", keyboard.Key.cmd_r: "cmd",
}
if hasattr(keyboard.Key, "alt_gr"):
    MOD_NAMES[keyboard.Key.alt_gr] = "alt"
MOD_KEYS = {"ctrl": keyboard.Key.ctrl, "shift": keyboard.Key.shift, "alt": keyboard.Key.alt, "cmd": keyboard.Key.cmd}
ALIASES = {"control": "ctrl", "option": "alt", "opt": "alt", "win": "cmd", "windows": "cmd", "super": "cmd",
           "command": "cmd", "meta": "cmd", "return": "enter", "esc": "esc", "spacebar": "space"}
RESET_KEYS = {"enter", "tab", "esc", "left", "right", "up", "down", "home", "end", "page_up", "page_down",
              "delete", "insert"}

# Windows mouse messages / macOS Quartz event types for the right button
WM_RBUTTONDOWN, WM_RBUTTONUP = 0x0204, 0x0205
CG_RIGHT_DOWN, CG_RIGHT_UP = 3, 4


def parse_hotkey(text: str):
    """'ctrl+shift+space' -> (frozenset({'ctrl','shift'}), 'space')"""
    parts = [ALIASES.get(p.strip().lower(), p.strip().lower()) for p in (text or "").split("+") if p.strip()]
    if not parts:
        return None
    mods = frozenset(p for p in parts[:-1] if p in MOD_KEYS)
    return mods, parts[-1]


def key_name(listener, key):
    if key in MOD_NAMES:
        return MOD_NAMES[key]
    if isinstance(key, keyboard.Key):
        return key.name
    k = listener.canonical(key) if listener else key
    ch = getattr(k, "char", None) or getattr(key, "char", None)
    if ch and ord(ch[0]) < 32 and getattr(key, "vk", None) and pio.IS_WIN:
        ch = chr(key.vk)  # Ctrl+letter arrives as a control character on Windows
    if ch == " ":
        return "space"
    return (ch or "").lower()


class Hooks:
    def __init__(self, app):
        self.app = app
        self.hotkeys = {}   # (mods, key) -> callback
        self.kl = None
        self.ml = None
        self._press = None
        self._press_text = None
        self._last_release = (0, 0, 0)

    def set_hotkeys(self, mapping):
        """mapping: {'ctrl+shift+space': callback, ...}"""
        self.hotkeys = {}
        for text, cb in mapping.items():
            hk = parse_hotkey(text)
            if hk:
                self.hotkeys[hk] = cb

    # -------------------------------------------------------- keyboard
    def _on_press(self, key, injected=False):
        name = key_name(self.kl, key)
        if name in MOD_KEYS:
            pio.held_modifiers.add(MOD_KEYS[name])
            return
        mods = frozenset(n for n, k in MOD_KEYS.items() if k in pio.held_modifiers)
        cb = self.hotkeys.get((mods, name))
        if cb:
            self.app.autocorrect.reset()
            cb()
            return
        if injected:  # never autocorrect synthetic typing (including our own corrections)
            return
        ac = self.app.autocorrect
        if self.app.private_context():  # password box or an excluded app: don't watch typing
            ac.reset()
            return
        if mods - {"shift"}:
            ac.reset()
            return
        if name == "backspace":
            ac.backspace()
        elif name == "space":
            ac.feed_char(" ")
        elif name in RESET_KEYS:
            ac.reset()
        else:
            ch = getattr(key, "char", None)
            if ch and len(ch) == 1:
                ac.feed_char(ch)

    def _on_release(self, key, injected=False):
        name = MOD_NAMES.get(key)
        if name:
            pio.held_modifiers.discard(MOD_KEYS[name])

    # -------------------------------------------------------- mouse
    def _modifier_click_enabled(self):
        return self.app.cfg["modifier_right_click"]

    def _win_filter(self, msg, data):
        if msg in (WM_RBUTTONDOWN, WM_RBUTTONUP) and self._modifier_click_enabled() \
                and keyboard.Key.ctrl in pio.held_modifiers:
            if msg == WM_RBUTTONDOWN:
                self.app.trigger_menu_threaded()
            self.ml.suppress_event()
        return True

    def _mac_intercept(self, event_type, event):
        # Option + right-click on macOS (Ctrl+click is already a right-click there)
        if event_type in (CG_RIGHT_DOWN, CG_RIGHT_UP) and self._modifier_click_enabled() \
                and keyboard.Key.alt in pio.held_modifiers:
            if event_type == CG_RIGHT_DOWN:
                self.app.trigger_menu_threaded()
            return None
        return event

    def _on_click(self, x, y, button, pressed, injected=False):
        if button != mouse.Button.left:
            return
        if pressed:
            self._press = (x, y)
            self._press_text = pio.cursor_is_text() if self.app.cfg["selection_bubble"] else None
            self.app.autocorrect.reset()
            return
        if not self.app.cfg["selection_bubble"] or not self._press:
            return
        px, py = self._press
        now = time.time()
        lt, lx, ly = self._last_release
        self._last_release = (now, x, y)
        dragged = abs(x - px) + abs(y - py) > 20
        double = now - lt < 0.45 and abs(x - lx) + abs(y - ly) < 6
        if not (dragged or double):
            return
        # Only when the pointer was the text cursor (I-beam): dragging windows, files or scrollbars,
        # or double-clicking icons, no longer brings the bubble up.
        if self._press_text is False and pio.cursor_is_text() is False:
            return
        if pio.is_own_app(pio.foreground()) or self.app.private_context():
            return
        self.app.post(self.app.show_bubble)

    # -------------------------------------------------------- lifecycle
    def start(self):
        self.kl = keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
        self.kl.start()
        kwargs = {"on_click": self._on_click}
        if pio.IS_WIN:
            kwargs["win32_event_filter"] = self._win_filter
        elif pio.IS_MAC:
            kwargs["darwin_intercept"] = self._mac_intercept
        self.ml = mouse.Listener(**kwargs)
        self.ml.start()

    def stop(self):
        for l in (self.kl, self.ml):
            try:
                l.stop()
            except Exception:
                pass
