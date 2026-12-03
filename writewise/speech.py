"""Read text aloud with the system voice (Windows SAPI via PowerShell, macOS `say`). No extra packages."""
import subprocess
import sys

_proc = None

_PS = ("[Console]::InputEncoding = [Text.Encoding]::UTF8; Add-Type -AssemblyName System.Speech; "
       "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
       "$s.Speak([Console]::In.ReadToEnd())")


def speaking() -> bool:
    return _proc is not None and _proc.poll() is None


def stop():
    global _proc
    if speaking():
        try:
            _proc.kill()
        except Exception:
            pass
    _proc = None


def speak(text: str):
    """Start reading `text` aloud (stops anything already playing). Returns immediately."""
    global _proc
    stop()
    text = (text or "").strip()
    if not text:
        return
    if sys.platform == "darwin":
        _proc = subprocess.Popen(["say", "-f", "-"], stdin=subprocess.PIPE)
    elif sys.platform.startswith("win"):
        _proc = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS],
                                 stdin=subprocess.PIPE, creationflags=0x08000000)  # CREATE_NO_WINDOW
    else:
        _proc = subprocess.Popen(["spd-say", "-e"], stdin=subprocess.PIPE)
    # Text goes in on stdin, never on the command line.
    _proc.stdin.write(text.encode("utf-8"))
    _proc.stdin.close()


def toggle(text: str) -> bool:
    """Speak, or stop if already speaking. Returns True if it started speaking."""
    if speaking():
        stop()
        return False
    speak(text)
    return True
