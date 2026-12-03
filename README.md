<h1 align="center">WriteWise</h1>
<p align="center">A minimalist AI writing coach that works in every app on Windows and macOS.<br>
Select text, fix it, and learn why. Or fix it yourself with hints.</p>

<p align="center">
  <a href="../../releases/latest"><b>Download for Windows</b></a> ·
  <a href="../../releases/latest"><b>Download for macOS</b></a>
</p>

<p align="center"><img src="docs/hero.png" alt="WriteWise toolbar, result card and practice mode"></p>

WriteWise sits quietly in your system tray (or menu bar) and works in any app where you can select text: browsers, Word, Outlook, Slack, WhatsApp, Notion, VS Code. Unlike a plain grammar fixer, it teaches. Every change comes with the rule behind it, and **practice mode** shows you *where* the mistakes are with hints, so you write the fix yourself.

<p align="center">
  <img src="docs/screenshots/midnight-result.png" width="400" alt="Result card with explanations">
  <img src="docs/screenshots/snow-practice.png" width="410" alt="Practice mode with hints">
</p>

## Features

- **Works everywhere**: select text in any app, then use a shortcut, a modifier + right-click, or the small ✎ button that appears after you select text.
- **One-click actions**: Fix, Improve, Polite, Reply, Friendly tone, Shorter, Explain, Read aloud, or type your own instruction (for example "translate to Hindi").
- **Your own buttons**: save any instruction as a toolbar button, with its own shortcut.
- **Fast**: hover a button to preview the result before you click, and see the answer stream in as it's written.
- **Undo**: after *Replace*, one click puts your original text back.
- **Replies with options**: select a message or a whole email thread and pick from three replies (for example accept, decline, or ask a question).
- **Sounds like you**: learns your writing style from the texts you accept and keeps rewrites in your voice. It also adapts the tone to the app (formal in Outlook, casual in Slack and WhatsApp; you can edit the list).
- **Learn while you write**: each fix shows the rule, an explanation, and a score for your original text.
- **Practice mode**: mistakes are underlined with hints instead of answers. You edit, press *Check*, and get feedback.
- **Spaced-repetition review**: past mistakes and words you save from *Explain this* come back as quick quizzes after 1, 3, 7, 14 and 30 days.
- **Weekly report**: what improved, what to focus on next, and how this week compares with last week.
- **Works offline**: without an API key or internet, *Fix* runs a built-in check (spelling, capitals, a/an, repeated words, spacing).
- **Autocorrect while typing**: runs offline, works system-wide, and has a *coach* mode that only hints so you fix typos yourself. It also learns your personal typos.
- **Progress dashboard**: streaks, mistakes by type, rules to focus on, a score trend, your saved words and mini-lessons for your weakest area.
- **Cost control**: Settings shows this month's estimated API cost, and you can set a monthly cap.
- **Auto-update**: checks GitHub once a day; the Windows installer updates itself in one click.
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
| macOS (Apple Silicon) | `WriteWise-x.y.z-mac-arm64.dmg` | Drag to Applications. Unless the release is notarized, right-click the app and choose **Open** the first time. ([How to enable signing](docs/MAC_SIGNING.md)) |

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

- Only the text you select and send to an action goes to the Claude API. Hover previews send it too; turn them off in Settings if you prefer.
- Autocorrect and the offline check run entirely on your device.
- WriteWise ignores typing in password boxes (Windows and macOS apps; browsers don't report password fields, so pause autocorrect on web logins) and never runs in apps you exclude. Password managers are excluded by default.
- Your style profile is built from texts you accept and stored locally. *Forget my style* in Settings deletes it.
- Settings and progress are stored locally: `%APPDATA%\WriteWise` on Windows, `~/Library/Application Support/WriteWise` on macOS.
- To read a selection, WriteWise briefly uses the clipboard and then restores your previous clipboard text.

## Tech

Python · Qt (PySide6) · pynput for global hotkeys and hooks · Anthropic Claude API with structured outputs · PyInstaller · Inno Setup · GitHub Actions.

## License

MIT for the code. The bundled Ubuntu font is licensed under the [Ubuntu Font Licence](writewise/assets/fonts/UFL.txt).
