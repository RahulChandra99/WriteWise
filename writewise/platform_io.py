"""Cross-platform system access: read the selected text from any app, paste back,
remember / restore the app the user was working in. Windows and macOS."""
import sys
import time

import pyperclip
from pynput.keyboard import Controller, Key

IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform.startswith("win")

kb = Controller()
COPY_MOD = Key.cmd if IS_MAC else Key.ctrl

# Modifier state is tracked by the input hooks (pynput listener) and read here.
held_modifiers = set()

if IS_WIN:
    import ctypes
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

if IS_MAC:
    try:
        from AppKit import NSPasteboard, NSWorkspace, NSApplicationActivateIgnoringOtherApps
    except Exception:  # pyobjc missing: degrade gracefully
        NSPasteboard = NSWorkspace = None
        NSApplicationActivateIgnoringOtherApps = 2


# ---------------------------------------------------------------- DPI
def enable_dpi_awareness():
    if IS_WIN:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass


# ---------------------------------------------------------------- focus
def foreground():
    """An opaque handle to the app/window that currently has focus."""
    if IS_WIN:
        return user32.GetForegroundWindow()
    if IS_MAC and NSWorkspace is not None:
        return NSWorkspace.sharedWorkspace().frontmostApplication()
    return None


def is_own_app(handle) -> bool:
    if IS_WIN and handle:
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
        return pid.value == kernel32.GetCurrentProcessId()
    if IS_MAC and handle is not None:
        import os
        return handle.processIdentifier() == os.getpid()
    return False


def focus(handle):
    if not handle:
        return
    if IS_MAC:
        try:
            handle.activateWithOptions_(NSApplicationActivateIgnoringOtherApps)
        except Exception:
            pass
        return
    if IS_WIN:
        try:
            if user32.IsIconic(handle):
                user32.ShowWindow(handle, 9)
            if user32.SetForegroundWindow(handle) and user32.GetForegroundWindow() == handle:
                return
            fg = user32.GetForegroundWindow()
            cur = kernel32.GetCurrentThreadId()
            other = user32.GetWindowThreadProcessId(fg, None)
            attached = other and other != cur and user32.AttachThreadInput(cur, other, True)
            # Tap an unused key (F24) so Windows lets us switch focus.
            user32.keybd_event(0x87, 0, 0, 0)
            user32.keybd_event(0x87, 0, 2, 0)
            user32.SetForegroundWindow(handle)
            user32.BringWindowToTop(handle)
            if attached:
                user32.AttachThreadInput(cur, other, False)
        except Exception:
            pass


# ---------------------------------------------------------------- clipboard
def _clip_seq():
    if IS_WIN:
        return user32.GetClipboardSequenceNumber()
    if IS_MAC and NSPasteboard is not None:
        return NSPasteboard.generalPasteboard().changeCount()
    try:
        return hash(pyperclip.paste())
    except Exception:
        return 0


def wait_modifiers_released(timeout=1.5):
    end = time.time() + timeout
    while held_modifiers and time.time() < end:
        time.sleep(0.02)
    # Make sure nothing we care about is stuck down before we send our own shortcut.
    for k in (Key.shift, Key.alt, Key.ctrl, Key.cmd):
        if k in held_modifiers:
            try:
                kb.release(k)
            except Exception:
                pass


def _shortcut(letter):
    with kb.pressed(COPY_MOD):
        kb.press(letter)
        kb.release(letter)


def copy_selection(timeout=0.9) -> str:
    """Send Copy to the focused app and return the selected text ('' if none).
    The user's previous clipboard text is restored afterwards."""
    wait_modifiers_released()
    try:
        old = pyperclip.paste()
    except Exception:
        old = None
    before = _clip_seq()
    _shortcut("c")
    end = time.time() + timeout
    text = ""
    while time.time() < end:
        time.sleep(0.03)
        if _clip_seq() != before:
            time.sleep(0.05)
            try:
                text = pyperclip.paste()
            except Exception:
                text = ""
            break
    if old is not None and _clip_seq() != before:
        try:
            pyperclip.copy(old)
        except Exception:
            pass
    return text or ""


def paste_text(handle, text: str):
    """Replace the (still selected) text in the original app with `text`."""
    try:
        old = pyperclip.paste()
    except Exception:
        old = None
    pyperclip.copy(text)
    focus(handle)
    time.sleep(0.2)
    wait_modifiers_released()
    _shortcut("v")
    time.sleep(0.4)
    if old is not None:
        try:
            pyperclip.copy(old)
        except Exception:
            pass


def type_text(backspaces: int, text: str):
    for _ in range(backspaces):
        kb.press(Key.backspace)
        kb.release(Key.backspace)
    kb.type(text)


if IS_WIN:
    class _CURSORINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_ulong), ("flags", ctypes.c_ulong), ("hCursor", ctypes.c_void_p),
                    ("x", ctypes.c_long), ("y", ctypes.c_long)]
    user32.LoadCursorW.restype = ctypes.c_void_p
    _IBEAM = user32.LoadCursorW(None, ctypes.c_void_p(32513))  # IDC_IBEAM


def cursor_is_text():
    """True if the mouse pointer is the text (I-beam) cursor, False if not, None if unknown.
    Used so the selection bubble only appears when the user is selecting text."""
    if IS_WIN:
        try:
            ci = _CURSORINFO(cbSize=ctypes.sizeof(_CURSORINFO))
            if user32.GetCursorInfo(ctypes.byref(ci)):
                return bool(ci.hCursor) and ci.hCursor == _IBEAM
        except Exception:
            return None
    if IS_MAC:
        try:
            from AppKit import NSCursor
            cur, ibeam = NSCursor.currentSystemCursor(), NSCursor.IBeamCursor()
            if cur is None:
                return None
            return tuple(cur.hotSpot()) == tuple(ibeam.hotSpot()) and \
                tuple(cur.image().size()) == tuple(ibeam.image().size())
        except Exception:
            return None
    return None


def undo(handle):
    """Send Undo (Ctrl/Cmd+Z) to the app we pasted into."""
    focus(handle)
    time.sleep(0.2)
    wait_modifiers_released()
    _shortcut("z")


# ---------------------------------------------------------------- app awareness
_name_cache = {}


def app_name(handle=None) -> str:
    """Lower-case name of the app owning `handle` (or the focused app): 'outlook', 'slack', 'chrome'..."""
    handle = handle if handle is not None else foreground()
    if IS_WIN and handle:
        try:
            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
            if pid.value in _name_cache:
                return _name_cache[pid.value]
            h = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
            name = ""
            if h:
                buf = ctypes.create_unicode_buffer(520)
                size = ctypes.c_ulong(len(buf))
                if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                    name = buf.value.replace("\\", "/").rsplit("/", 1)[-1].lower()
                    if name.endswith(".exe"):
                        name = name[:-4]
                kernel32.CloseHandle(h)
            if len(_name_cache) > 200:
                _name_cache.clear()
            _name_cache[pid.value] = name
            return name
        except Exception:
            return ""
    if IS_MAC and handle is not None:
        try:
            return str(handle.localizedName() or "").lower()
        except Exception:
            return ""
    return ""


if IS_WIN:
    class _GUITHREADINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_ulong), ("flags", ctypes.c_ulong), ("hwndActive", ctypes.c_void_p),
                    ("hwndFocus", ctypes.c_void_p), ("hwndCapture", ctypes.c_void_p),
                    ("hwndMenuOwner", ctypes.c_void_p), ("hwndMoveSize", ctypes.c_void_p),
                    ("hwndCaret", ctypes.c_void_p), ("rcCaret", ctypes.c_long * 4)]

_secure_cache = [0.0, False]


def secure_field_focused() -> bool:
    """True when the keyboard focus is in a password box (classic Windows edit boxes, any macOS
    secure text field). Browsers don't expose this, so web password boxes can't be detected."""
    now = time.time()
    if now - _secure_cache[0] < 0.25:
        return _secure_cache[1]
    result = False
    try:
        if IS_WIN:
            info = _GUITHREADINFO(cbSize=ctypes.sizeof(_GUITHREADINFO))
            tid = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
            if user32.GetGUIThreadInfo(tid, ctypes.byref(info)) and info.hwndFocus:
                cls = ctypes.create_unicode_buffer(64)
                user32.GetClassNameW(ctypes.c_void_p(info.hwndFocus), cls, 64)
                if "edit" in cls.value.lower():
                    style = user32.GetWindowLongW(ctypes.c_void_p(info.hwndFocus), -16)
                    result = bool(style & 0x20)  # ES_PASSWORD
        elif IS_MAC:
            from ApplicationServices import (AXUIElementCopyAttributeValue, AXUIElementCreateSystemWide,
                                             kAXFocusedUIElementAttribute, kAXSubroleAttribute)
            err, el = AXUIElementCopyAttributeValue(AXUIElementCreateSystemWide(), kAXFocusedUIElementAttribute, None)
            if not err and el is not None:
                err, sub = AXUIElementCopyAttributeValue(el, kAXSubroleAttribute, None)
                result = not err and sub == "AXSecureTextField"
    except Exception:
        result = False
    _secure_cache[:] = [now, result]
    return result


def accessibility_ok() -> bool:
    """macOS needs Accessibility + Input Monitoring permission for global hotkeys."""
    if not IS_MAC:
        return True
    try:
        from ApplicationServices import AXIsProcessTrusted
        return bool(AXIsProcessTrusted())
    except Exception:
        return True
