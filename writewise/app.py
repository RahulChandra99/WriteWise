"""WriteWise: wires the global hooks, AI coach, tray / menu-bar icon and windows together."""
import os
import sys
import threading

from PySide6.QtCore import QLockFile, QObject, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QCursor
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from . import platform_io as pio
from . import widgets as W
from .ai import Coach
from .autocorrect import AutoCorrect
from .config import DATA_DIR, Config, set_start_at_login
from .input_hooks import Hooks
from .progress import Progress
from .theme import app_icon, load_fonts, resolve, stylesheet


class Bridge(QObject):
    call = Signal(object, tuple)


class App:
    def __init__(self, qapp):
        self.qapp = qapp
        self.cfg = Config()
        self.progress = Progress()
        self.coach = Coach(self.cfg)
        self.toasts = []
        self.paused = False
        self.busy = False
        self.bubble = None
        self.bridge = Bridge()
        self.bridge.call.connect(lambda fn, args: self._safe(fn, *args), Qt.QueuedConnection)
        self.font = load_fonts()
        qapp.setFont(self.font)
        self.icon = app_icon()
        qapp.setWindowIcon(self.icon)
        self.theme = resolve(self.cfg["theme"])
        qapp.setStyleSheet(stylesheet(self.theme))
        self.autocorrect = AutoCorrect(lambda: "off" if self.paused else self.cfg["autocorrect_mode"],
                                       lambda: self.progress.data["typos"] if self.cfg["learn_personal_typos"] else {},
                                       self._on_autocorrect)
        self.hooks = Hooks(self)

    # ------------------------------------------------------------ threading
    def post(self, fn, *args):
        self.bridge.call.emit(fn, args)

    def _safe(self, fn, *args):
        try:
            fn(*args)
        except RuntimeError:
            pass  # a window was closed while work was running
        except Exception as e:
            self.error(f"Something went wrong: {e}")

    def run_async(self, work, on_done, on_err=None):
        def runner():
            try:
                r = work()
                self.post(on_done, r)
            except Exception as e:
                if on_err:
                    self.post(on_err, e)
        threading.Thread(target=runner, daemon=True).start()

    # ------------------------------------------------------------ toasts
    def toast(self, text, role=None, ms=3000):
        W.Toast(self, text, role, ms)

    def error(self, text):
        W.Toast(self, text, "bad", 6000)

    def show_bubble(self):
        if self.bubble:
            try:
                self.bubble.close()
            except RuntimeError:
                pass
        self.bubble = W.Bubble(self, QCursor.pos())

    # ------------------------------------------------------------ triggers
    def _grab(self, then):
        if self.busy:
            return
        self.busy = True

        def work():
            try:
                handle = pio.foreground()
                text = pio.copy_selection()
            finally:
                self.busy = False
            if not text.strip():
                self.post(self.toast, "Select some text first.")
            elif len(text) > 12000:
                self.post(self.error, "That's a lot of text. Try a smaller piece (under ~12,000 characters).")
            else:
                self.post(lambda: then(text, handle, QCursor.pos()))
        threading.Thread(target=work, daemon=True).start()

    def trigger_menu_threaded(self):
        self._grab(lambda t, h, p: W.Pill(self, t, h, p))

    def trigger_fix_threaded(self):
        action = "practice" if self.cfg["practice_first"] else "fix"
        self._grab(lambda t, h, p: self.run_action(action, t, h, pt=p))

    def run_action(self, action, text, handle, extra="", pt=None, pill=None):
        if not self.cfg.has_credentials():
            if pill:
                pill.close()
            self.open_settings("Add your Anthropic API key to use the AI features. Autocorrect works without it.")
            return
        pt = pt or QCursor.pos()
        msg = {"explain": "Reading", "reply": "Writing a reply", "practice": "Finding mistakes"}.get(action, "Thinking")
        loader = pill or W.Loading(self, pt, msg)
        loader.loading(msg)

        def stop():
            try:
                loader.close()
            except RuntimeError:
                pass

        def err(e):
            stop()
            self.error(str(e))

        if action == "explain":
            def done(r):
                stop()
                self.progress.record_result("explain", {"score": 0, "changes": []})
                W.ExplainCard(self, r, pt)
            self.run_async(lambda: self.coach.explain(text), done, err)
            return

        ai_action = "fix" if action == "practice" else action

        def done(r):
            stop()
            self.progress.record_result(ai_action, r)
            if ai_action == "fix" and self.cfg["learn_personal_typos"]:
                self.progress.learn_typos(r.get("changes", []))
            if action == "practice":
                W.PracticeCard(self, text, r, handle, pt)
            else:
                W.ResultCard(self, action, text, r, handle, pt)
        self.run_async(lambda: self.coach.rewrite(ai_action, text, extra), done, err)

    def paste(self, handle, text):
        threading.Thread(target=pio.paste_text, args=(handle, text), daemon=True).start()

    # ------------------------------------------------------------ autocorrect
    def _on_autocorrect(self, wrong, right, mode):
        self.progress.log_autocorrect(wrong, right)
        if mode == "fix_notify":
            self.post(self.toast, f"{wrong} → {right}", None, 2000)
        elif mode == "coach":
            self.post(self.toast, f"Check the spelling of “{wrong}”  ·  {right[0]}…{right[-1]}, "
                                  f"{len(right)} letters", "warn", 4500)

    def toggle_autocorrect(self):
        self.paused = not self.paused
        self.post(self.toast, "Autocorrect paused" if self.paused else "Autocorrect on")
        self.post(self._refresh_tray)

    # ------------------------------------------------------------ windows
    def open_dashboard(self):
        W.Dashboard(self)

    def open_settings(self, message=None):
        W.Settings(self, message)

    # ------------------------------------------------------------ settings
    def apply_theme(self):
        self.theme = resolve(self.cfg["theme"])
        self.qapp.setStyleSheet(stylesheet(self.theme))

    def apply_settings(self):
        self.apply_theme()
        self.hooks.set_hotkeys({
            self.cfg["hotkey_menu"]: self.trigger_menu_threaded,
            self.cfg["hotkey_fix"]: self.trigger_fix_threaded,
            self.cfg["hotkey_dashboard"]: lambda: self.post(self.open_dashboard),
            self.cfg["hotkey_toggle_autocorrect"]: self.toggle_autocorrect,
        })
        try:
            set_start_at_login(bool(self.cfg["start_with_windows"]))
        except Exception:
            pass
        self._refresh_tray()

    # ------------------------------------------------------------ tray / menu bar
    def _build_tray(self):
        self.tray = QSystemTrayIcon(self.icon)
        self.tray.setToolTip("WriteWise")
        m = QMenu()
        m.addAction("Progress and lessons", self.open_dashboard)
        m.addAction("Settings", self.open_settings)
        m.addSeparator()
        ac = m.addMenu("Autocorrect while typing")
        grp = QActionGroup(ac)
        self.mode_actions = {}
        for mode, name in (("off", "Off"), ("fix", "Fix silently"), ("fix_notify", "Fix and tell me"),
                           ("coach", "Coach me (I fix it)")):
            a = QAction(name, ac, checkable=True)
            a.triggered.connect(lambda _=False, md=mode: self._set_mode(md))
            grp.addAction(a)
            ac.addAction(a)
            self.mode_actions[mode] = a
        self.pause_action = QAction("Pause autocorrect", m, checkable=True)
        self.pause_action.triggered.connect(lambda: self.toggle_autocorrect())
        m.addAction(self.pause_action)
        m.addSeparator()
        self.hint_action = m.addAction("")
        self.hint_action.setEnabled(False)
        m.addAction("Quit WriteWise", self.quit)
        self.tray.setContextMenu(m)
        self.tray.activated.connect(lambda reason: reason == QSystemTrayIcon.Trigger and not pio.IS_MAC
                                    and self.open_dashboard())
        self.tray.show()

    def _set_mode(self, mode):
        self.cfg["autocorrect_mode"] = mode
        self.cfg.save()

    def _refresh_tray(self):
        if not getattr(self, "tray", None):
            return
        self.tray.setIcon(app_icon(paused=self.paused))
        for mode, a in self.mode_actions.items():
            a.setChecked(self.cfg["autocorrect_mode"] == mode)
        self.pause_action.setChecked(self.paused)
        mod = "Option" if pio.IS_MAC else "Ctrl"
        self.hint_action.setText(f"Menu: {self.cfg['hotkey_menu']} or {mod}+right-click")

    def quit(self):
        self.hooks.stop()
        self.tray.hide()
        self.qapp.quit()

    # ------------------------------------------------------------ run
    def run(self):
        self._build_tray()
        self.hooks.start()
        self.apply_settings()
        try:
            self.qapp.styleHints().colorSchemeChanged.connect(lambda *_: self.apply_theme())
        except Exception:
            pass
        if pio.IS_MAC and not pio.accessibility_ok():
            QMessageBox.information(None, "WriteWise", "WriteWise needs Accessibility and Input Monitoring "
                                    "permission to read selected text and listen for shortcuts.\n\nOpen System "
                                    "Settings → Privacy & Security, enable WriteWise in both lists, then restart it.")
        if not self.cfg.has_credentials():
            self.open_settings("Welcome. Add your Anthropic API key to turn on the AI features. "
                               "Autocorrect already works without it.")
        else:
            mod = "Option" if pio.IS_MAC else "Ctrl"
            self.toast(f"WriteWise is running. Select text, then {self.cfg['hotkey_menu']} or {mod}+right-click.")
        return self.qapp.exec()


def main():
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    qapp = QApplication(sys.argv)
    qapp.setApplicationName("WriteWise")
    qapp.setQuitOnLastWindowClosed(False)
    lock = QLockFile(os.path.join(DATA_DIR, "writewise.lock"))
    if not lock.tryLock(100):
        QMessageBox.information(None, "WriteWise", "WriteWise is already running. Look for its icon in the "
                                + ("menu bar." if pio.IS_MAC else "system tray."))
        return 0
    if pio.IS_MAC:
        try:  # menu-bar app: no Dock icon
            from AppKit import NSApplication, NSApplicationActivationPolicyAccessory
            NSApplication.sharedApplication().setActivationPolicy_(NSApplicationActivationPolicyAccessory)
        except Exception:
            pass
    return App(qapp).run()
