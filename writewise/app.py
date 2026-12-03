"""WriteWise: wires the global hooks, AI coach, tray / menu-bar icon and windows together."""
import os
import sys
import threading
import time

from PySide6.QtCore import QLockFile, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QCursor, QDesktopServices
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from . import offline, updater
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
        self.coach.voice_profile = self.progress.data.get("voice_profile", "")
        self._voice_busy = False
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
    def toast(self, text, role=None, ms=3000, action=None):
        W.Toast(self, text, role, ms, action)

    def error(self, text):
        W.Toast(self, text, "bad", 6000)

    def show_bubble(self):
        if self.bubble:
            try:
                self.bubble.close()
            except RuntimeError:
                pass
        self.bubble = W.Bubble(self, QCursor.pos())

    # ------------------------------------------------------------ privacy
    def excluded_app(self, name):
        name = (name or "").lower()
        return next((a for a in (self.cfg["excluded_apps"] or []) if a and a.lower() in name), None) if name else None

    def private_context(self) -> bool:
        """True while typing in a password box or an excluded app (checked on every key press)."""
        if self.cfg["protect_password_fields"] and pio.secure_field_focused():
            return True
        return bool(self.cfg["excluded_apps"]) and bool(self.excluded_app(pio.app_name()))

    # ------------------------------------------------------------ triggers
    def _grab(self, then):
        if self.busy:
            return
        self.busy = True

        def work():
            try:
                handle = pio.foreground()
                name = pio.app_name(handle)
                if self.excluded_app(name):
                    self.post(self.toast, f"WriteWise is off in {name} (Settings → Privacy).")
                    return
                if self.cfg["protect_password_fields"] and pio.secure_field_focused():
                    self.post(self.toast, "That's a password box, so WriteWise won't read it.")
                    return
                text = pio.copy_selection()
            finally:
                self.busy = False
            if not text.strip():
                self.post(self.toast, "Select some text first.")
            elif len(text) > 12000:
                self.post(self.error, "That's a lot of text. Try a smaller piece (under ~12,000 characters).")
            else:
                self.post(lambda: then(text, handle, QCursor.pos(), name))
        threading.Thread(target=work, daemon=True).start()

    def trigger_menu_threaded(self):
        self._grab(lambda t, h, p, a: W.Pill(self, t, h, p, a))

    def trigger_fix_threaded(self):
        action = "practice" if self.cfg["practice_first"] else "fix"
        self._grab(lambda t, h, p, a: self.run_action(action, t, h, pt=p, app_name=a))

    def trigger_custom_threaded(self, instruction):
        self._grab(lambda t, h, p, a: self.run_action("custom", t, h, instruction, pt=p, app_name=a))

    def ai_ready(self):
        return self.cfg.has_credentials()

    def _show_result(self, action, text, r, handle, pt):
        ai_action = "fix" if action == "practice" else action
        self.progress.record_result(ai_action, r)
        if ai_action == "fix" and self.cfg["learn_personal_typos"] and not r.get("offline"):
            self.progress.learn_typos(r.get("changes", []))
        if action == "practice":
            W.PracticeCard(self, text, r, handle, pt)
        else:
            W.ResultCard(self, action, text, r, handle, pt)

    def offline_result(self, text):
        return offline.check(text, self.progress.data["typos"] if self.cfg["learn_personal_typos"] else {})

    def run_action(self, action, text, handle, extra="", pt=None, pill=None, app_name=""):
        pt = pt or QCursor.pos()
        if not self.ai_ready():
            if pill:
                pill.close()
            if action in ("fix", "practice"):
                self._show_result(action, text, self.offline_result(text), handle, pt)
                self.toast("Offline check. Add an API key in Settings for full grammar help.", ms=4000)
            else:
                self.open_settings("Add your Anthropic API key to use the AI features. Fix and autocorrect "
                                   "work without it.")
            return
        msg = {"explain": "Reading", "reply": "Writing replies", "practice": "Finding mistakes"}.get(action, "Thinking")
        loader = pill or W.Loading(self, pt, msg)
        loader.loading(msg)

        def stop():
            try:
                loader.close()
            except RuntimeError:
                pass

        def err(e):
            stop()
            kind = getattr(e, "kind", "")
            if action in ("fix", "practice") and kind in ("network", "budget"):
                self._show_result(action, text, self.offline_result(text), handle, pt)
                self.toast(("No connection" if kind == "network" else "AI budget reached")
                           + ", so this is the offline check.", "warn", 5000)
            else:
                self.error(str(e))

        if action == "explain":
            def done(r):
                stop()
                self.progress.record_result("explain", {"score": 0, "changes": []})
                W.ExplainCard(self, r, pt)
            self.run_async(lambda: self.coach.explain(text), done, err)
            return

        ai_action = "fix" if action == "practice" else action
        last = [0.0]

        def on_partial(s):
            # Called from the worker thread for every streamed chunk; throttle UI updates.
            now = time.time()
            if action != "practice" and now - last[0] > 0.06:
                last[0] = now
                self.post(loader.partial, s)

        def done(r):
            stop()
            self._show_result(action, text, r, handle, pt)
        self.run_async(lambda: self.coach.rewrite(ai_action, text, extra, app_name, on_partial), done, err)

    def paste(self, handle, text):
        def work():
            pio.paste_text(handle, text)
            self.post(self.toast, "Replaced", None, 7000, ("Undo", lambda: self.undo(handle)))
        threading.Thread(target=work, daemon=True).start()

    def undo(self, handle):
        threading.Thread(target=pio.undo, args=(handle,), daemon=True).start()

    # ------------------------------------------------------------ your voice
    def accepted_text(self, text):
        """The user used this text (Replace, Copy reply, Use mine): learn their style from it."""
        self.progress.add_voice_sample(text)
        if (self.cfg["use_my_voice"] and self.ai_ready() and not self._voice_busy
                and self.progress.voice_needs_update()):
            self._voice_busy = True
            samples = list(self.progress.data["voice_samples"])

            def done(profile):
                self._voice_busy = False
                self.progress.set_voice_profile(profile)
                self.coach.voice_profile = profile

            def failed(e):
                self._voice_busy = False
            self.run_async(lambda: self.coach.learn_voice(samples), done, failed)

    # ------------------------------------------------------------ review + weekly report
    def open_review(self):
        W.ReviewWindow(self)

    def _reminders(self):
        if not self.cfg["review_reminders"]:
            return
        today = time.strftime("%Y-%m-%d")
        due = len(self.progress.due_cards())
        if due and self.progress.meta("review_reminded") != today:
            self.progress.set_meta("review_reminded", today)
            self.toast(f"{due} card{'s' if due != 1 else ''} to review. Takes about a minute.", None, 12000,
                       ("Review", self.open_review))
            return
        last = self.progress.meta("weekly_shown", "")
        week = time.strftime("%G-W%V")
        if time.localtime().tm_wday == 0 and last != week and self.progress.data["sessions"]:
            self.progress.set_meta("weekly_shown", week)
            self.toast("Your weekly writing report is ready.", None, 12000, ("Open", self.open_dashboard))

    # ------------------------------------------------------------ updates
    def check_updates(self, manual=False):
        if not manual:
            if not self.cfg["check_updates"]:
                return
            last = float(self.progress.meta("update_checked", 0) or 0)
            if time.time() - last < 20 * 3600:
                return
        self.progress.set_meta("update_checked", time.time())
        if manual:
            self.toast("Checking for updates…")

        def done(info):
            if info:
                self.toast(f"WriteWise {info['version']} is available.", None, 20000,
                           ("Update", lambda: self.install_update(info)))
            elif manual:
                self.toast("You have the latest version.")

        def failed(e):
            if manual:
                self.error(f"Couldn't check for updates: {e}")
        self.run_async(updater.latest, done, failed)

    def install_update(self, info):
        if updater.can_self_install() and info.get("setup"):
            self.toast("Downloading the update…", None, 60000)

            def done(_):
                self.quit()

            self.run_async(lambda: updater.download_and_run(info["setup"]), done,
                           lambda e: self.error(f"Update failed: {e}"))
        else:
            QDesktopServices.openUrl(QUrl(info["url"]))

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
        keys = {
            self.cfg["hotkey_menu"]: self.trigger_menu_threaded,
            self.cfg["hotkey_fix"]: self.trigger_fix_threaded,
            self.cfg["hotkey_dashboard"]: lambda: self.post(self.open_dashboard),
            self.cfg["hotkey_toggle_autocorrect"]: self.toggle_autocorrect,
        }
        for c in self.cfg["custom_buttons"] or []:
            if c.get("hotkey") and c.get("instruction") and c["hotkey"] not in keys:
                keys[c["hotkey"]] = lambda i=c["instruction"]: self.trigger_custom_threaded(i)
        self.hooks.set_hotkeys(keys)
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
        self.review_action = m.addAction("Review", self.open_review)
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
        m.addAction("Check for updates", lambda: self.check_updates(manual=True))
        m.addAction("Quit WriteWise", self.quit)
        m.aboutToShow.connect(self._refresh_tray)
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
        due = len(self.progress.due_cards())
        self.review_action.setText(f"Review ({due} due)" if due else "Review")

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
        # Review reminders / weekly report shortly after start and every 3 hours; daily update check.
        self._timers = [QTimer(interval=3 * 3600 * 1000, timeout=self._reminders),
                        QTimer(interval=6 * 3600 * 1000, timeout=self.check_updates)]
        for tm in self._timers:
            tm.start()
        QTimer.singleShot(25_000, self._reminders)
        QTimer.singleShot(40_000, self.check_updates)
        if not self.cfg.has_credentials():
            self.open_settings("Welcome. Add your Anthropic API key to turn on the AI features. "
                               "Autocorrect and the offline check already work without it.")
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
