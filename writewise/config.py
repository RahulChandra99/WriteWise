"""Settings, stored as JSON in the user's app-data folder (Windows: %APPDATA%\\WriteWise,
macOS: ~/Library/Application Support/WriteWise)."""
import json
import os
import sys
import threading

APP_NAME = "WriteWise"
IS_MAC = sys.platform == "darwin"

if IS_MAC:
    DATA_DIR = os.path.expanduser(f"~/Library/Application Support/{APP_NAME}")
elif os.name == "nt":
    DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
else:
    DATA_DIR = os.path.expanduser(f"~/.config/{APP_NAME.lower()}")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
os.makedirs(DATA_DIR, exist_ok=True)

_P = "cmd" if IS_MAC else "ctrl"

DEFAULTS = {
    "api_key": "",
    "model": "claude-opus-5-5",
    "effort": "low",                               # low = fastest; medium/high = more careful
    "theme": "system",                             # system | midnight | snow | nord | sepia | forest
    "hotkey_menu": f"{_P}+shift+space",
    "hotkey_fix": f"{_P}+shift+f" if not IS_MAC else "cmd+shift+e",
    "hotkey_dashboard": "ctrl+alt+w",
    "hotkey_toggle_autocorrect": "ctrl+alt+a",
    "modifier_right_click": True,                  # Ctrl (Windows) / Option (macOS) + right-click
    "selection_bubble": True,
    "autocorrect_mode": "fix_notify",              # off | fix | fix_notify | coach
    "learn_personal_typos": True,
    "practice_first": False,
    "show_why": False,
    "explain_language": "English",
    "level": "intermediate",
    "start_with_windows": False,                   # "start at login" on every platform
    # 2.1
    "preview_on_hover": True,                      # hover a toolbar button to preview its result
    "use_my_voice": True,                          # rewrites keep the user's learned writing style
    "app_tones": {"outlook": "formal", "winword": "formal", "word": "formal", "mail": "formal",
                  "teams": "friendly, professional", "slack": "casual", "discord": "casual",
                  "whatsapp": "casual", "telegram": "casual", "messages": "casual"},
    "custom_buttons": [],                          # [{"name", "instruction", "hotkey"}]
    "excluded_apps": ["1password", "bitwarden", "keepass", "lastpass", "dashlane", "enpass",
                      "keychain access", "proton pass"],
    "protect_password_fields": True,
    "monthly_budget_usd": 0,                       # 0 = no cap
    "check_updates": True,
    "review_reminders": True,
}

_lock = threading.Lock()


class Config:
    def __init__(self):
        self.data = dict(DEFAULTS)
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                if "ctrl_right_click" in saved:  # setting renamed in 2.0
                    saved.setdefault("modifier_right_click", saved.pop("ctrl_right_click"))
                self.data.update(saved)
            except Exception:
                pass

    def save(self):
        with _lock:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2)

    def __getitem__(self, k):
        return self.data.get(k, DEFAULTS.get(k))

    def __setitem__(self, k, v):
        self.data[k] = v

    def has_credentials(self):
        return bool(self.data.get("api_key") or os.environ.get("ANTHROPIC_API_KEY")
                    or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


def launch_command():
    """argv that starts the app (used for 'Start at login')."""
    if getattr(sys, "frozen", False):
        exe = sys.executable
        if IS_MAC and ".app/Contents/MacOS/" in exe:
            return ["/usr/bin/open", "-a", exe.split(".app/")[0] + ".app"]
        return [exe]
    py = sys.executable
    if os.name == "nt":
        pyw = os.path.join(os.path.dirname(py), "pythonw.exe")
        py = pyw if os.path.exists(pyw) else py
    main = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "WriteWise.pyw"))
    return [py, main]


def set_start_at_login(enabled: bool):
    if os.name == "nt":
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                             winreg.KEY_SET_VALUE)
        try:
            if enabled:
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, " ".join(f'"{a}"' for a in launch_command()))
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
        finally:
            winreg.CloseKey(key)
    elif IS_MAC:
        import plistlib
        path = os.path.expanduser("~/Library/LaunchAgents/com.writewise.app.plist")
        if enabled:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                plistlib.dump({"Label": "com.writewise.app", "ProgramArguments": launch_command(),
                               "RunAtLoad": True}, f)
        elif os.path.exists(path):
            os.remove(path)
