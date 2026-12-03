"""Checks GitHub Releases for a newer WriteWise and installs it.

Windows (installed build): downloads the setup .exe from the release and runs it silently; the
installer closes WriteWise, updates it and starts the new version. Elsewhere (macOS, portable exe,
running from source) it opens the release page instead."""
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

from . import __version__

REPO = "RahulChandra99/WriteWise"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
UA = {"User-Agent": "WriteWise-updater", "Accept": "application/vnd.github+json"}


def _ver(s: str):
    return tuple(int(x) for x in re.findall(r"\d+", s)[:3])


def latest():
    """Returns {'version', 'url', 'setup'} for a newer release, or None if up to date."""
    with urllib.request.urlopen(urllib.request.Request(API, headers=UA), timeout=10) as r:
        rel = json.load(r)
    tag = rel.get("tag_name", "")
    if not tag or _ver(tag) <= _ver(__version__):
        return None
    setup = next((a["browser_download_url"] for a in rel.get("assets", [])
                  if a["name"].lower().startswith("writewise-setup") and a["name"].lower().endswith(".exe")), None)
    return {"version": tag.lstrip("v"), "url": rel.get("html_url"), "setup": setup}


def can_self_install() -> bool:
    """True for the installed Windows build (not the portable exe, not source)."""
    if not (sys.platform.startswith("win") and getattr(sys, "frozen", False)):
        return False
    return os.path.normcase(os.path.join("Programs", "WriteWise")) in os.path.normcase(sys.executable)


def download_and_run(setup_url: str):
    """Download the installer and start it silently. The caller should quit the app right after."""
    if not setup_url.startswith(f"https://github.com/{REPO}/releases/download/"):
        raise ValueError("Unexpected download address")
    folder = tempfile.mkdtemp(prefix="writewise-update-")
    path = os.path.join(folder, os.path.basename(setup_url))
    with urllib.request.urlopen(urllib.request.Request(setup_url, headers={"User-Agent": UA["User-Agent"]}),
                                timeout=120) as r, open(path, "wb") as f:
        while chunk := r.read(1 << 16):
            f.write(chunk)
    subprocess.Popen([path, "/SILENT", "/SUPPRESSMSGBOXES", "/CLOSEAPPLICATIONS", "/NORESTART"],
                     close_fds=True, creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
