<p align="center"><img src="docs/screenshots/midnight-pill.png" width="330" alt="WriteWise quick toolbar"></p>

<h1 align="center">WriteWise</h1>
<p align="center">A minimalist AI writing coach that works in every app on Windows and macOS.<br>
Select text, fix it, and learn why. Or fix it yourself with hints.</p>

<p align="center">
  <a href="../../releases/latest"><b>Download for Windows</b></a> ·
  <a href="../../releases/latest"><b>Download for macOS</b></a>
</p>

---

WriteWise sits quietly in your system tray (or menu bar) and works in any app where you can select text: browsers, Word, Outlook, Slack, WhatsApp, Notion, VS Code. Unlike a plain grammar fixer, it teaches. Every change comes with the rule behind it, and **practice mode** shows you *where* the mistakes are with hints, so you write the fix yourself.

<p align="center">
  <img src="docs/screenshots/midnight-result.png" width="400" alt="Result card with explanations">
  <img src="docs/screenshots/snow-practice.png" width="410" alt="Practice mode with hints">
</p>

## Features

- **Works everywhere**: select text in any app, then use a shortcut, a modifier + right-click, or the small ✎ button that appears after you select.
- **One-click actions**: Fix, Improve, Polite, Reply, Friendly tone, Shorter, Explain, or type your own instruction (for example "translate to Hindi").
- **Learn while you write**: each fix shows the rule, an explanation, and a score for your original text.
- **Practice mode**: mistakes are underlined with hints instead of answers. You edit, press *Check*, and get feedback.
- **Autocorrect while typing**: runs offline, works system-wide, and has a *coach* mode that only hints so you fix typos yourself. It also learns your personal typos.
- **Progress dashboard**: streaks, mistakes by type, rules to focus on, a score trend, and mini-lessons with exercises for your weakest area.
- **Six themes**: System, Midnight, Snow, Nord, Sepia and Forest, all set in the Ubuntu typeface.
- **Explanations in your language**: write in English and get the explanations in Hindi, Spanish or any other language.

<p align="center">
  <img src="docs/screenshots/midnight-dashboard.png" width="420" alt="Progress dashboard">
  <img src="docs/screenshots/sepia-result.png" width="400" alt="Sepia theme">
</p>

## Install

| Platform | Download | Notes |
|---|---|---|
| Windows 10/11 | `WriteWise-Setup-x.y.z.exe` | Installs per user (no admin). A portable `.exe` is also attached to each release. |
| macOS (Apple Silicon) | `WriteWise-x.y.z-mac-arm64.dmg` | Drag to Applications. On first open, right-click the app and choose **Open**, because the app isn't notarized. |

On macOS, allow WriteWise under **System Settings → Privacy & Security → Accessibility** and **Input Monitoring** so it can read selections and listen for shortcuts.

The first time you run it, paste an [Anthropic API key](https://console.anthropic.com) in Settings. The key is stored only on your computer. Autocorrect works without a key.

## How to use it

| Action | Windows | macOS |
|---|---|---|
| Quick toolbar for the selected text | `Ctrl+Shift+Space` or **Ctrl + right-click** | `Cmd+Shift+Space` or **Option + right-click** |
| Instant fix | `Ctrl+Shift+F` | `Cmd+Shift+E` |
| Progress and lessons | `Ctrl+Alt+W` | `Ctrl+Option+W` |
| Pause autocorrect (e.g. for passwords) | `Ctrl+Alt+A` | `Ctrl+Option+A` |

In the toolbar, press `1`–`4` to pick an action. In a result card, **Replace** (`Ctrl/Cmd+Enter`) puts the text back where you selected it. You can edit the result first.

## Run from source

```bash
git clone https://github.com/RahulChandra99/WriteWise.git
cd WriteWise
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS: source .venv/bin/activate
pip install -r requirements.txt
python WriteWise.pyw
```

Build locally with `pyinstaller WriteWise.spec` (run `python scripts/make_icons.py` first). On Windows, `build.ps1` does both and also builds the installer if Inno Setup 6 is installed. Tagged releases (`v*`) are built for Windows and macOS by GitHub Actions.

## Privacy

- Only the text you select and send to an action goes to the Claude API.
- Autocorrect runs entirely on your device.
- Settings and progress are stored locally: `%APPDATA%\WriteWise` on Windows, `~/Library/Application Support/WriteWise` on macOS.
- To read a selection, WriteWise briefly uses the clipboard and then restores your previous clipboard text.

## Tech

Python · Qt (PySide6) · pynput for global hotkeys and hooks · Anthropic Claude API with structured outputs · PyInstaller · Inno Setup · GitHub Actions.

## License

MIT for the code. The bundled Ubuntu font is licensed under the [Ubuntu Font Licence](writewise/assets/fonts/UFL.txt).
